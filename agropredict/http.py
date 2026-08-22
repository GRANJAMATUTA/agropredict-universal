"""Cliente HTTP pequeno e testável, com retry e integração com SQLiteCache."""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

import requests

from .cache import SQLiteCache


class HTTPClient:
    def __init__(self, timeout: int = 15, retries: int = 3, backoff: float = 1.0, user_agent: str = "AgroPredictUniversal/0.1") -> None:
        self.timeout = timeout
        self.retries = max(1, int(retries))
        self.backoff = float(backoff)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Accept": "application/json, application/xml, application/rss+xml, text/xml;q=0.9, */*;q=0.8"})

    def get_any(self, source: str, url: str, params: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None, cache: Optional[SQLiteCache] = None, allow_stale: bool = True) -> Dict[str, Any]:
        """Obtém JSON objeto/lista ou texto, mantendo o contrato de metadados."""
        return self._get(source, url, params=params, headers=headers, cache=cache, allow_stale=allow_stale)

    def get_json(self, source: str, url: str, params: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None, cache: Optional[SQLiteCache] = None, allow_stale: bool = True) -> Dict[str, Any]:
        result = self._get(source, url, params=params, headers=headers, cache=cache, allow_stale=allow_stale)
        payload = result["payload"]
        if not isinstance(payload, dict):
            raise ValueError(f"Resposta JSON inesperada de {source}: {type(payload).__name__}")
        return {"payload": payload, "status_code": result["status_code"], "from_cache": result["from_cache"], "fetched_at": result["fetched_at"], "error": result.get("error")}

    def get_text(self, source: str, url: str, params: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None, cache: Optional[SQLiteCache] = None, allow_stale: bool = True) -> Dict[str, Any]:
        result = self._get(source, url, params=params, headers=headers, cache=cache, allow_stale=allow_stale)
        payload = result["payload"]
        if isinstance(payload, (dict, list)):
            raise ValueError(f"Resposta textual inesperada de {source}")
        return {"payload": str(payload), "status_code": result["status_code"], "from_cache": result["from_cache"], "fetched_at": result["fetched_at"], "error": result.get("error")}

    @staticmethod
    def _safe_params(params: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if params is None:
            return None
        secret_keys = {"appid", "api_key", "apikey", "token", "access_token"}
        return {key: "<redacted>" if key.lower() in secret_keys else value for key, value in params.items()}

    def _get(self, source: str, url: str, params: Optional[Dict[str, Any]], headers: Optional[Dict[str, str]], cache: Optional[SQLiteCache], allow_stale: bool) -> Dict[str, Any]:
        cache_params = self._safe_params(params)
        cached = cache.get(source, url, params=cache_params, allow_stale=False) if cache else None
        if cached is not None:
            return {"payload": cached["payload"], "status_code": cached["status_code"], "from_cache": True, "fetched_at": cached["fetched_at"]}
        last_error: Optional[str] = None
        for attempt in range(self.retries):
            try:
                response = self.session.get(url, params=params, headers=headers, timeout=self.timeout)
                response.raise_for_status()
                content_type = response.headers.get("Content-Type", "").lower()
                if "json" in content_type or response.text.lstrip().startswith(("{", "[")):
                    payload = response.json()
                else:
                    payload = response.text
                if cache:
                    cache.set(source, url, cache_params, payload, status_code=response.status_code)
                return {"payload": payload, "status_code": response.status_code, "from_cache": False, "fetched_at": response.headers.get("Date")}
            except (requests.RequestException, ValueError) as exc:
                last_error = str(exc)
                if attempt < self.retries - 1:
                    time.sleep(self.backoff * (2 ** attempt))
        if cache and allow_stale:
            cached = cache.get(source, url, params=cache_params, allow_stale=True)
            if cached is not None:
                return {"payload": cached["payload"], "status_code": cached["status_code"], "from_cache": True, "fetched_at": cached["fetched_at"], "error": f"Usando cache expirado após falha: {last_error}"}
        raise RuntimeError(f"Falha no conector {source}: {last_error}")
