"""Orquestração do fluxo completo de atualização e relatórios."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .cache import SQLiteCache
from .config import load_config
from .culture import build_opportunity, normalize_culture, normalize_profile
from .http import HTTPClient
from .models import Client, ReportContext
from .reports import write_report
from .sources import fetch_all_sources


class AgroPredictPipeline:
    def __init__(self, config: Dict[str, Any], *, cache_path: str | Path = "data/agropredict_cache.sqlite3") -> None:
        self.config = config
        runtime = config["runtime"]
        self.cache = SQLiteCache(cache_path, ttl_hours=runtime["cache_ttl_hours"])
        self.http = HTTPClient(timeout=runtime["request_timeout_seconds"], retries=runtime["retry_attempts"], backoff=runtime["retry_backoff_seconds"], user_agent=runtime["user_agent"])

    def run(self, clients: Iterable[Client], output_dir: str | Path | None = None, *, run_id: Optional[str] = None) -> Dict[str, Any]:
        identifier = run_id or uuid.uuid4().hex
        started = datetime.now(timezone.utc)
        self.cache.start_run(identifier, started)
        reports: List[str] = []
        errors: List[Dict[str, str]] = []
        source_statuses: Dict[str, int] = {}
        target_dir = output_dir or self.config["reports"]["output_directory"]
        normalized_clients = list(clients)
        try:
            for client in normalized_clients:
                try:
                    context = self.evaluate_client(client)
                    for name, result in context.sources.items():
                        source_statuses[f"{name}:{result.status}"] = source_statuses.get(f"{name}:{result.status}", 0) + 1
                    report_path = write_report(context, target_dir)
                    reports.append(str(report_path))
                except Exception as exc:
                    errors.append({"client_id": client.client_id, "error": str(exc)})
            status = "ok" if not errors else "partial" if reports else "failed"
            summary = {"run_id": identifier, "status": status, "clients": len(normalized_clients), "reports": len(reports), "errors": errors, "source_statuses": source_statuses}
            self.cache.finish_run(identifier, status, summary)
            return {**summary, "report_paths": reports}
        except Exception as exc:
            summary = {"run_id": identifier, "status": "failed", "clients": len(normalized_clients), "reports": len(reports), "errors": [{"pipeline": str(exc)}], "source_statuses": source_statuses}
            self.cache.finish_run(identifier, "failed", summary)
            raise

    def evaluate_client(self, client: Client) -> ReportContext:
        """Consultar fontes e montar o contexto completo de um cliente."""
        self._validate_client_for_run(client)
        sources = fetch_all_sources(client, self.config, self.http, self.cache)
        culture = self.config["cultures"][normalize_culture(client.culture)].copy()
        culture["profile_label"] = self.config["profiles"][normalize_profile(client.profile)]["label"]
        opportunity = build_opportunity(client, sources, self.config)
        return ReportContext(client=client, culture=culture, sources=sources, opportunity=opportunity)

    def _validate_client_for_run(self, client: Client) -> None:
        culture = normalize_culture(client.culture)
        profile = normalize_profile(client.profile)
        if culture not in self.config["cultures"]:
            raise ValueError(f"Cultura inválida para {client.client_id}: {client.culture}")
        if profile not in self.config["profiles"]:
            raise ValueError(f"Perfil inválido para {client.client_id}: {client.profile}")
        client.culture = culture
        client.profile = profile


def load_clients(path: str | Path) -> List[Client]:
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(f"Arquivo de clientes não encontrado: {source}")
    payload = json.loads(source.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("clients") or payload.get("clientes") or [payload]
    if not isinstance(payload, list):
        raise ValueError("O arquivo de clientes deve conter uma lista JSON ou {\"clients\": [...]}.")
    return [Client.from_dict(item) for item in payload]


def run_from_files(config_path: str | Path, clients_path: str | Path, *, cache_path: str | Path = "data/agropredict_cache.sqlite3", output_dir: str | Path | None = None) -> Dict[str, Any]:
    config = load_config(config_path)
    clients = load_clients(clients_path)
    pipeline = AgroPredictPipeline(config, cache_path=cache_path)
    return pipeline.run(clients, output_dir=output_dir)
