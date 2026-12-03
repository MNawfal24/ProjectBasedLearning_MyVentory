import requests
from flask import current_app


class MlUnavailable(RuntimeError):
    pass


class MlClient:
    def _base_url(self) -> str:
        return current_app.config["ML_API_URL"].rstrip("/")

    def _timeout(self) -> int:
        return int(current_app.config.get("ML_TIMEOUT", 10))

    def get(self, endpoint: str, params: dict | None = None) -> requests.Response:
        try:
            return requests.get(
                f"{self._base_url()}/{endpoint.lstrip('/')}",
                params=params or {},
                headers={"Accept": "application/json"},
                timeout=self._timeout(),
            )
        except requests.RequestException as exc:
            raise MlUnavailable("Layanan prediksi tidak dapat dihubungi.") from exc

    def post(self, endpoint: str, payload: dict) -> requests.Response:
        try:
            return requests.post(
                f"{self._base_url()}/{endpoint.lstrip('/')}",
                json=payload,
                headers={"Accept": "application/json"},
                timeout=self._timeout(),
            )
        except requests.RequestException as exc:
            raise MlUnavailable("Layanan prediksi tidak dapat dihubungi.") from exc
