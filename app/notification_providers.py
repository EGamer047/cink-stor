"""Notification delivery adapters. Credentials are never included in errors."""
import re
import smtplib
import ssl
import hashlib
import hmac
import ipaddress
import json
import socket
import time
from email.message import EmailMessage
from urllib.parse import quote, urlencode, urlsplit

import requests
import urllib3

PROVIDERS = frozenset(("telegram", "gotify", "discord", "slack", "teams", "ntfy", "pushover", "email", "webhook", "sns"))
PRIVATE_TARGETS = frozenset(("ntfy", "pushover", "sns"))


def merge_config(provider, incoming, previous):
    """Never forward a retained credential to a newly configured destination."""
    config = dict(incoming)
    previous = previous or {}
    if provider == "sns" and not config["access_key"]:
        config["access_key"] = previous.get("access_key", "")
    if provider in PRIVATE_TARGETS and not config["target"]:
        config["target"] = previous.get("target", "")
    bound = {
        "gotify": ("url",), "ntfy": ("url", "target"),
        "pushover": ("target",), "email": ("smtp_host", "smtp_port", "smtp_username", "smtp_from", "target"),
        "webhook": ("url",), "sns": ("target", "access_key"),
    }.get(provider, ())
    if previous.get("token") and not config["token"] and any(
            config.get(key) != previous.get(key) for key in bound):
        raise ValueError("Re-enter the credential when changing the integration destination or identity.")
    if not config["token"]:
        config["token"] = previous.get("token", "")
    return config


def sns_topic(value):
    # Restrict requests to AWS SNS topic ARNs, including FIFO topics.
    return re.fullmatch(r"arn:(aws|aws-us-gov|aws-cn):sns:([a-z]{2}(?:-gov)?-[a-z]+-\d):([0-9]{12}):([A-Za-z0-9_-]{1,256}(?:\.fifo)?)", value)


def public_webhook_url(value):
    try:
        url = urlsplit(value)
        return bool(url.scheme == "https" and url.hostname and url.port in (None, 443)
                    and url.username is None and url.password is None and not url.query
                    and not url.fragment and not any(c in value for c in "\r\n\\"))
    except ValueError:
        return False


def public_address(host):
    """Resolve once and pin the connection to a public address for TLS."""
    try:
        addresses = {row[4][0] for row in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
        if not addresses:
            raise ValueError()
        for address in addresses:
            ip = ipaddress.ip_address(address)
            if (not ip.is_global or ip.is_multicast or ip.is_reserved
                    or (ip.version == 6 and ip not in ipaddress.ip_network("2000::/3"))
                    or getattr(ip, "ipv4_mapped", None) or getattr(ip, "sixtofour", None)
                    or getattr(ip, "teredo", None)):
                raise ValueError()
        return sorted(addresses, key=lambda address: (":" in address, address))[0]
    except (OSError, ValueError):
        raise ValueError("Webhook destination must resolve exclusively to public addresses.") from None


def signed_webhook(config, message):
    if not public_webhook_url(config["url"]):
        raise ValueError("Invalid webhook destination.")
    url = urlsplit(config["url"])
    host = url.hostname.encode("idna").decode("ascii")
    address = public_address(host)
    body = json.dumps({"source": "cink-stor", "message": message}, separators=(",", ":"), ensure_ascii=False).encode("utf8")
    stamp = str(int(time.time()))
    signature = hmac.new(config["token"].encode(), stamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    pool = urllib3.HTTPSConnectionPool(address, port=443, server_hostname=host, assert_hostname=host,
        cert_reqs="CERT_REQUIRED", ca_certs=requests.certs.where(), timeout=urllib3.Timeout(connect=5, read=10))
    try:
        response = pool.urlopen("POST", url.path or "/", body=body, retries=False, redirect=False,
            headers={"Host": host, "Content-Type": "application/json", "X-Cink-Signature": f"t={stamp},v1={signature}"},
            preload_content=False)
        try:
            if not 200 <= response.status < 300:
                raise ValueError("Webhook delivery failed.")
        finally:
            response.close()
    except Exception:
        raise ValueError("Webhook delivery failed.") from None
    finally:
        pool.close()


def publish_sns(config, message):
    from botocore.auth import SigV4Auth
    from botocore.awsrequest import AWSRequest
    from botocore.credentials import Credentials

    match = sns_topic(config["target"])
    if not match:
        raise ValueError("Invalid SNS topic ARN.")
    partition, region, _, topic = match.groups()
    suffix = "amazonaws.com.cn" if partition == "aws-cn" else "amazonaws.com"
    endpoint = f"https://sns.{region}.{suffix}/"
    params = {"Action": "Publish", "Version": "2010-03-31", "TopicArn": config["target"], "Message": message}
    if topic.endswith(".fifo"):
        import uuid
        params.update(MessageGroupId="CinkStor", MessageDeduplicationId=uuid.uuid4().hex)
    body = urlencode(params).encode()
    request = AWSRequest(method="POST", url=endpoint, data=body,
                         headers={"Content-Type": "application/x-www-form-urlencoded; charset=utf-8"})
    SigV4Auth(Credentials(config["access_key"], config["token"]), "sns", region).add_auth(request)
    try:
        response = requests.post(endpoint, data=body, headers=dict(request.headers.items()), timeout=10, allow_redirects=False)
        if not 200 <= response.status_code < 300:
            raise ValueError()
    except Exception:
        raise ValueError("SNS delivery failed.") from None


def public_config(provider, config):
    """Return editable settings without credentials or private destination keys."""
    return {"enabled": config.get("enabled", False), "configured": configured(provider, config),
            "target": "" if provider in PRIVATE_TARGETS else config.get("target", ""),
            "url": config.get("url", ""), "smtp_host": config.get("smtp_host", ""),
            "smtp_port": config.get("smtp_port", 587), "smtp_username": config.get("smtp_username", ""),
            "smtp_from": config.get("smtp_from", "")}


def service_url(value, https=False):
    try:
        url = urlsplit(value)
        return (url.scheme in (("https",) if https else ("http", "https")) and bool(url.hostname)
                and url.username is None and url.password is None and not url.fragment
                and not url.query and url.port != 0)
    except ValueError:
        return False


def webhook_url(provider, value):
    try:
        url = urlsplit(value)
        if url.scheme != "https" or not url.hostname or url.username or url.password or url.fragment or url.port not in (None, 443):
            return False
        host = url.hostname.lower()
        if provider == "discord":
            return host in ("discord.com", "discordapp.com") and url.path.startswith("/api/webhooks/")
        if provider == "slack":
            return host == "hooks.slack.com" and url.path.startswith("/services/")
        if provider == "teams":
            return any(host.endswith("." + suffix) for suffix in
                       ("logic.azure.com", "powerplatform.com", "webhook.office.com"))
    except ValueError:
        pass
    return False


def configured(provider, config):
    token, target, url = (config.get(k, "") for k in ("token", "target", "url"))
    if provider == "telegram":
        return bool(token and target)
    if provider == "gotify":
        return bool(token and service_url(url))
    if provider in ("discord", "slack", "teams"):
        return webhook_url(provider, token)
    if provider == "ntfy":
        return bool(re.fullmatch(r"[A-Za-z0-9_-]{1,128}", target) and
                    service_url(url or "https://ntfy.sh", https=False))
    if provider == "pushover":
        return bool(token and target)
    if provider == "email":
        return bool(token and target and config.get("smtp_host") and config.get("smtp_username")
                    and config.get("smtp_from"))
    if provider == "webhook":
        return bool(len(token) >= 16 and public_webhook_url(url))
    if provider == "sns":
        return bool(token and re.fullmatch(r"[A-Z0-9]{16,128}", config.get("access_key", "")) and sns_topic(target))
    return False


def validate(provider, config):
    if provider not in PROVIDERS:
        raise ValueError("Unknown integration.")
    if provider == "gotify" and config.get("url") and not service_url(config["url"]):
        raise ValueError("Enter a server URL without credentials, query or fragment.")
    if provider == "ntfy" and config.get("url") and not service_url(config["url"]):
        raise ValueError("Enter a valid ntfy server URL.")
    if provider in ("discord", "slack", "teams") and config.get("token") and not webhook_url(provider, config["token"]):
        raise ValueError("Enter a valid HTTPS webhook URL for this provider.")
    if provider == "webhook":
        if config.get("url") and not public_webhook_url(config["url"]):
            raise ValueError("Enter a public HTTPS endpoint without credentials, query or fragment.")
        if config.get("token") and len(config["token"]) < 16:
            raise ValueError("Use a signing secret of at least 16 characters.")
    if provider == "sns":
        if config.get("target") and not sns_topic(config["target"]):
            raise ValueError("Enter a valid SNS topic ARN.")
        if config.get("access_key") and not re.fullmatch(r"[A-Z0-9]{16,128}", config["access_key"]):
            raise ValueError("Enter a valid AWS access key ID.")
    if provider == "email":
        host = config.get("smtp_host", "")
        if host and not re.fullmatch(r"[A-Za-z0-9.-]+", host):
            raise ValueError("Enter an SMTP hostname.")
        if any("\r" in str(v) or "\n" in str(v) for v in config.values()):
            raise ValueError("Invalid email settings.")
    if config.get("enabled") and not configured(provider, config):
        raise ValueError("Complete the integration details first.")


def send(provider, config, message):
    if not configured(provider, config):
        raise ValueError("Complete the notification configuration first.")
    token, target = config.get("token", ""), config.get("target", "")
    options = dict(timeout=10, allow_redirects=False)
    if provider == "webhook":
        return signed_webhook(config, message)
    if provider == "sns":
        return publish_sns(config, message)
    if provider == "telegram":
        response = requests.post("https://api.telegram.org/bot" + token + "/sendMessage",
                                 json={"chat_id": target, "text": message}, **options)
    elif provider == "gotify":
        response = requests.post(config["url"].rstrip("/") + "/message", headers={"X-Gotify-Key": token},
                                 json={"title": "Cink Stor", "message": message}, **options)
    elif provider in ("discord", "slack", "teams"):
        if provider == "discord":
            payload = {"content": message[:2000], "allowed_mentions": {"parse": []}}
        elif provider == "teams":
            payload = {"@type": "MessageCard", "@context": "http://schema.org/extensions", "text": message}
        else:
            payload = {"text": message}
        response = requests.post(token, json=payload, **options)
    elif provider == "ntfy":
        headers = {"Title": "Cink Stor"}
        if token:
            headers["Authorization"] = "Bearer " + token
        response = requests.post((config.get("url") or "https://ntfy.sh").rstrip("/") + "/" + quote(target, safe=""),
                                 data=message.encode("utf8"), headers=headers, **options)
    elif provider == "pushover":
        response = requests.post("https://api.pushover.net/1/messages.json",
                                 data={"token": token, "user": target, "title": "Cink Stor", "message": message}, **options)
    elif provider == "email":
        mail = EmailMessage()
        mail["Subject"], mail["From"], mail["To"] = "Cink Stor", config["smtp_from"], target
        mail.set_content(message)
        port = config.get("smtp_port", 587)
        context = ssl.create_default_context()
        client = (smtplib.SMTP_SSL(config["smtp_host"], port, timeout=10, context=context) if port == 465
                  else smtplib.SMTP(config["smtp_host"], port, timeout=10))
        with client:
            if port != 465:
                client.starttls(context=context)
            client.login(config["smtp_username"], token)
            client.send_message(mail)
        return
    else:
        raise ValueError("Unknown integration.")
    if not 200 <= response.status_code < 300:
        raise ValueError("Notification delivery failed.")
    if provider == "telegram" and response.json().get("ok") is False:
        raise ValueError("Telegram rejected the notification.")
