import json
import logging
import threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import requests
from flask import current_app

logger = logging.getLogger(__name__)

SCOPE = "https://www.googleapis.com/auth/firebase.messaging"

_CREDENTIALS = {}
_CREDENTIALS_LOCK = threading.Lock()


class FcmTokenInvalid(Exception):
    """The device token is no longer registered with FCM."""


def _credential_source(config):
    raw = (config.get("FCM_CREDENTIALS_JSON") or "").strip()
    if raw:
        return ("json", raw)
    path = (config.get("FCM_CREDENTIALS") or "").strip()
    if path and Path(path).is_file():
        return ("path", path)
    return None


def _credentials(config):
    source = _credential_source(config)
    if source is None:
        return None

    kind, value = source
    key = (kind, value)
    with _CREDENTIALS_LOCK:
        credentials = _CREDENTIALS.get(key)
        if credentials is None:
            from google.oauth2 import service_account

            if kind == "json":
                info = json.loads(value)
                credentials = service_account.Credentials.from_service_account_info(
                    info, scopes=[SCOPE]
                )
            else:
                credentials = service_account.Credentials.from_service_account_file(
                    value, scopes=[SCOPE]
                )
            _CREDENTIALS[key] = credentials

        if not credentials.valid:
            from google.auth.transport.requests import Request

            credentials.refresh(Request())
        return credentials


class FcmClient:
    """Minimal Firebase Cloud Messaging HTTP v1 sender.

    Configuration is optional. When it is missing the application keeps
    running and notifications are only persisted, never pushed.
    """

    def __init__(self, config=None):
        self.config = config or current_app.config
        self.project_id = (self.config.get("FCM_PROJECT_ID") or "").strip()
        self.timeout = int(self.config.get("FCM_TIMEOUT") or 10)
        self.max_workers = max(1, int(self.config.get("FCM_MAX_WORKERS") or 8))
        self.enabled = bool(self.config.get("FCM_ENABLED"))

    @property
    def configured(self):
        return bool(self.enabled and self.project_id and _credential_source(self.config))

    def send(self, token, title, body, data=None):
        if not self.configured:
            return False
        try:
            credentials = _credentials(self.config)
            if credentials is None:
                return False
            access_token = credentials.token
            response = requests.post(
                f"https://fcm.googleapis.com/v1/projects/{self.project_id}/messages:send",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                },
                json={
                    "message": {
                        "fid": token,
                        "notification": {"title": title, "body": body},
                        "data": {key: str(value) for key, value in (data or {}).items() if value is not None},
                        "android": {
                            "priority": "high",
                            "notification": {"channel_id": "myventory_notifications"},
                        },
                    }
                },
                timeout=self.timeout,
            )
        except Exception:
            logger.exception("FCM send failed for one device.")
            return False

        if response.status_code == 200:
            return True

        if response.status_code == 404:
            raise FcmTokenInvalid(token)

        if response.status_code == 400:
            try:
                payload = response.json()
            except ValueError:
                payload = {}
            error = payload.get("error") or {}
            message = str(error.get("message") or "").lower()
            status = str(error.get("status") or "").upper()
            if status == "UNREGISTERED" or "registration token" in message or "installation" in message or "not found" in message:
                raise FcmTokenInvalid(token)

        logger.warning(
            "FCM rejected a notification: status=%s body=%s",
            response.status_code,
            response.text[:300],
        )
        return False

    def send_many(self, tokens, title, body, data=None):
        tokens = list(dict.fromkeys(token for token in tokens if token))
        if not tokens:
            return 0, 0, []
        if not self.configured:
            return 0, 0, []

        sent = 0
        failed = 0
        invalid = []
        with ThreadPoolExecutor(max_workers=min(self.max_workers, len(tokens))) as executor:
            futures = {
                executor.submit(self.send, token, title, body, data): token for token in tokens
            }
            for future, token in futures.items():
                try:
                    if future.result():
                        sent += 1
                    else:
                        failed += 1
                except FcmTokenInvalid:
                    invalid.append(token)
                except Exception:
                    logger.exception("FCM worker failed.")
                    failed += 1
        return sent, failed, invalid
