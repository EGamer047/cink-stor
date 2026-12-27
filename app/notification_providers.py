"""Notification delivery adapters. Credentials are never included in errors."""
import re
import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import quote, urlsplit

import requests

PROVIDERS = frozenset(("telegram", "gotify", "discord", "slack", "teams", "ntfy", "pushover", "email"))
PRIVATE_TARGETS = frozenset(("ntfy", "pushover"))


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
