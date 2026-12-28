"""Short-lived, session-bound OAuth grants for cloud source configuration."""
import base64
import hashlib
import json
import logging
import os
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode, urlsplit

import requests
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .auth_routes import COOKIE, owner_state

router = APIRouter(prefix="/api/cloud/oauth")


class CallbackLogFilter(logging.Filter):
    def filter(self, record):
        # Uvicorn normally includes the query string in access logs.
        if isinstance(record.args, tuple) and len(record.args) >= 3:
            args = list(record.args)
            if isinstance(args[2], str) and args[2].startswith("/api/cloud/oauth/") and "/callback" in args[2]:
                args[2] = args[2].split("?", 1)[0]
                record.args = tuple(args)
        return True


logging.getLogger("uvicorn.access").addFilter(CallbackLogFilter())
PROVIDERS = {
    "gdrive": ("https://accounts.google.com/o/oauth2/v2/auth",
               "https://oauth2.googleapis.com/token", "https://www.googleapis.com/auth/drive"),
    "onedrive": ("https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
                 "https://login.microsoftonline.com/common/oauth2/v2.0/token",
                 "offline_access https://graph.microsoft.com/Files.ReadWrite.All https://graph.microsoft.com/User.Read"),
}
TTL = 600
BINDING_COOKIE = "cink_oauth_binding"
COOKIE_PATH = "/api/cloud/oauth/"
_lock = threading.Lock()
_pending = {}
_grants = {}


def valid_origin(value):
    """Only accept an HTTPS origin, with HTTP allowed on loopback for development."""
    if not isinstance(value, str) or not value or len(value) > 512 or any(c.isspace() or ord(c) < 32 for c in value):
        return None
    origin = value.rstrip("/")
    try:
        parsed = urlsplit(origin)
        _ = parsed.port  # Validate malformed or out-of-range ports.
        local = parsed.hostname in ("localhost", "127.0.0.1", "::1")
    except ValueError:
        return None
    if (not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment
            or (parsed.scheme != "https" and not (local and parsed.scheme == "http"))):
        return None
    if "\\" in origin or parsed.port == 0:
        return None
    return origin


def env_managed(provider):
    prefix = "CINK_" + provider.upper()
    return bool(os.getenv(prefix + "_CLIENT_ID") or os.getenv(prefix + "_CLIENT_SECRET"))


def stored_configuration(provider):
    # Import lazily because main installs this router before the application lifespan.
    from . import main
    if not hasattr(main, "DB") or not hasattr(main, "CIPHER"):
        return {}
    encrypted = main.preference("cloud_oauth_app:" + provider, "")
    if not encrypted:
        return {}
    try:
        return json.loads(main.CIPHER.decrypt(encrypted.encode()).decode())
    except (ValueError, TypeError, AttributeError, main.InvalidToken):
        return {}


def configuration(provider):
    if provider not in PROVIDERS:
        return None
    stored = {} if env_managed(provider) else stored_configuration(provider)
    origin = valid_origin(os.getenv("CINK_PUBLIC_URL") or stored.get("public_url", ""))
    prefix = "CINK_" + provider.upper()
    client = os.getenv(prefix + "_CLIENT_ID", "") if env_managed(provider) else stored.get("client_id", "")
    secret = os.getenv(prefix + "_CLIENT_SECRET", "") if env_managed(provider) else stored.get("client_secret", "")
    if not origin or not client or not secret:
        return None
    return origin, client, secret


def require_admin(request):
    from . import main
    with main.db() as c:
        state = owner_state(c, request.cookies.get(COOKIE))
    if not state or state[1] != "session" or state[0]["role"] != "admin" or state[0]["must_change"]:
        raise HTTPException(403, "Administrator access required.")


class OAuthAppSetup(BaseModel):
    public_url: str = Field(min_length=1, max_length=512)
    client_id: str = Field(min_length=1, max_length=512)
    client_secret: str = Field(min_length=1, max_length=4096)


@router.get("/setup/{provider}")
def setup_status(provider: str, request: Request):
    require_admin(request)
    if provider not in PROVIDERS:
        raise HTTPException(404, "Unknown cloud provider.")
    config = configuration(provider)
    origin = config[0] if config else valid_origin(os.getenv("CINK_PUBLIC_URL", ""))
    return {"configured": bool(config), "managed_by_env": env_managed(provider),
            "public_url": origin or "", "client_id": config[1] if config else "",
            "redirect_uri": f"{origin}/api/cloud/oauth/{provider}/callback" if origin else ""}


@router.put("/setup/{provider}")
def save_setup(provider: str, data: OAuthAppSetup, request: Request):
    require_admin(request)
    if provider not in PROVIDERS:
        raise HTTPException(404, "Unknown cloud provider.")
    if env_managed(provider):
        raise HTTPException(409, "This OAuth application is managed through the server environment.")
    origin = valid_origin(data.public_url)
    if not origin or (os.getenv("CINK_PUBLIC_URL") and origin != valid_origin(os.getenv("CINK_PUBLIC_URL"))):
        raise HTTPException(400, "Enter a valid HTTPS public origin, or a loopback HTTP origin.")
    if any(not value.strip() or value != value.strip() or any(ord(c) < 32 for c in value)
           for value in (data.client_id, data.client_secret)):
        raise HTTPException(400, "Enter a valid client ID and secret.")
    from . import main
    payload = {"public_url": origin, "client_id": data.client_id, "client_secret": data.client_secret}
    encrypted = main.CIPHER.encrypt(json.dumps(payload).encode()).decode()
    main.save_preference("cloud_oauth_app:" + provider, encrypted)
    return {"configured": True, "managed_by_env": False, "public_url": origin,
            "client_id": data.client_id, "redirect_uri": f"{origin}/api/cloud/oauth/{provider}/callback"}


def owner(request):
    token = request.cookies.get(COOKIE, "")
    if not token:
        raise HTTPException(401, "Sign in required.")
    return hashlib.sha256(token.encode()).digest()


def prune():
    now = time.monotonic()
    for store in (_pending, _grants):
        for key in list(store):
            if store[key]["until"] <= now:
                del store[key]


@router.get("/providers")
def providers():
    return {p: {"configured": bool(configuration(p))} for p in PROVIDERS}


@router.post("/{provider}/start")
def start(provider: str, request: Request, response: Response):
    config = configuration(provider)
    if not config:
        raise HTTPException(400, "Configure the provider OAuth application on the server first.")
    origin, client, _ = config
    state, handle, verifier, binding = (secrets.token_urlsafe(32) for _ in range(4))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    redirect = f"{origin}/api/cloud/oauth/{provider}/callback"
    params = {"client_id": client, "redirect_uri": redirect, "response_type": "code",
              "scope": PROVIDERS[provider][2], "state": state,
              "code_challenge": challenge, "code_challenge_method": "S256"}
    if provider == "gdrive":
        params.update(access_type="offline", prompt="consent")
    else:
        params.update(response_mode="query")
    record = {"owner": owner(request), "binding": hashlib.sha256(binding.encode()).digest(),
              "provider": provider, "verifier": verifier,
              "redirect": redirect, "handle": handle, "until": time.monotonic() + TTL}
    with _lock:
        prune()
        if len(_pending) + len(_grants) >= 1024:
            raise HTTPException(503, "Too many pending connections. Try again later.")
        _pending[state] = record
        _grants[handle] = {"owner": record["owner"], "provider": provider, "status": "pending",
                           "until": record["until"]}
    response.set_cookie(BINDING_COOKIE, binding, max_age=TTL, httponly=True,
                        secure=origin.startswith("https://"), samesite="lax", path=COOKIE_PATH)
    return {"authorization_url": PROVIDERS[provider][0] + "?" + urlencode(params), "connection_id": handle}


def exchange(provider, record, code):
    config = configuration(provider)
    if not config:
        raise ValueError()
    _, client, secret = config
    with requests.post(PROVIDERS[provider][1], data={
        "grant_type": "authorization_code", "code": code, "client_id": client,
        "client_secret": secret, "redirect_uri": record["redirect"], "code_verifier": record["verifier"]
    }, timeout=20, allow_redirects=False) as response:
        if response.status_code != 200:
            raise ValueError()
        token = response.json()
    if not isinstance(token.get("access_token"), str) or not isinstance(token.get("refresh_token"), str):
        raise ValueError()
    expires = datetime.now(timezone.utc) + timedelta(seconds=int(token.get("expires_in", 3600)))
    token = {"access_token": token["access_token"], "token_type": token.get("token_type", "Bearer"),
             "refresh_token": token["refresh_token"], "expiry": expires.isoformat().replace("+00:00", "Z")}
    values = {"token": json.dumps(token), "client_id": client, "client_secret": secret}
    if provider == "onedrive":
        with requests.get("https://graph.microsoft.com/v1.0/me/drive",
                          headers={"Authorization": "Bearer " + token["access_token"]},
                          timeout=20, allow_redirects=False) as response:
            if response.status_code != 200:
                raise ValueError()
            drive = response.json()
        if not isinstance(drive.get("id"), str) or drive.get("driveType") not in ("personal", "business", "documentLibrary"):
            raise ValueError()
        values.update(drive_id=drive["id"], drive_type=drive["driveType"])
    from .cloud_sources import parse_config
    raw = json.dumps(values)
    parse_config(provider, raw)
    return raw


@router.get("/{provider}/callback", response_class=HTMLResponse)
def callback(provider: str, request: Request, state: str = "", code: str = "", error: str = ""):
    with _lock:
        prune()
        record = _pending.get(state)
        binding = request.cookies.get(BINDING_COOKIE, "")
        if (not record or record["provider"] != provider or not binding or
                not secrets.compare_digest(record["binding"], hashlib.sha256(binding.encode()).digest())):
            raise HTTPException(400, "Invalid or expired authorization request.")
        del _pending[state]
    raw = None
    if code and not error and len(code) <= 8192:
        try:
            raw = exchange(provider, record, code)
        except (ValueError, TypeError, KeyError, OverflowError, requests.RequestException):
            pass
    with _lock:
        grant = _grants.get(record["handle"])
        if grant and grant["until"] > time.monotonic():
            grant["status"] = "connected" if raw else "error"
            if raw:
                grant["config"] = raw
    message = "Account connected. Return to Cink and close this tab." if raw else "Connection failed. Return to Cink and try again."
    response = HTMLResponse(f"<!doctype html><html><title>Cink cloud connection</title><body><p>{message}</p></body></html>",
                            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
    response.delete_cookie(BINDING_COOKIE, path=COOKIE_PATH)
    return response


def get_grant(handle, provider, request):
    identity = owner(request)
    with _lock:
        prune()
        grant = _grants.get(handle)
        if not grant or grant["owner"] != identity or grant["provider"] != provider:
            raise HTTPException(404, "Connection expired or not found. Connect the account again.")
        return dict(grant)


@router.get("/connections/{handle}")
def status(handle: str, request: Request):
    identity = owner(request)
    with _lock:
        prune()
        grant = _grants.get(handle)
        if not grant or grant["owner"] != identity:
            raise HTTPException(404, "Connection expired or not found.")
        return {"status": grant["status"]}


def credential(handle, provider, request):
    grant = get_grant(handle, provider, request)
    if grant["status"] != "connected":
        raise HTTPException(400, "Connect the account first.")
    return grant["config"]
