"""Funções de integração entre o domínio AgroPredict e a UI Streamlit.

Este módulo mantém a maior parte da transformação fora da camada visual,
facilitando testes e permitindo trocar Streamlit por outra UI no futuro.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .models import Client, ReportContext
from .pipeline import AgroPredictPipeline, load_clients
from .reports import render_report, write_report


@dataclass
class DashboardState:
    contexts: List[ReportContext]
    errors: List[Dict[str, str]]


def evaluate_clients(pipeline: AgroPredictPipeline, clients: Iterable[Client]) -> DashboardState:
    contexts: List[ReportContext] = []
    errors: List[Dict[str, str]] = []
    for client in clients:
        try:
            contexts.append(pipeline.evaluate_client(client))
        except Exception as exc:
            errors.append({"client_id": client.client_id, "error": str(exc)})
    return DashboardState(contexts=contexts, errors=errors)


def load_and_evaluate(pipeline: AgroPredictPipeline, clients_path: str | Path) -> DashboardState:
    return evaluate_clients(pipeline, load_clients(clients_path))


def context_to_row(context: ReportContext) -> Dict[str, Any]:
    client = context.client
    opportunity = context.opportunity
    barter = opportunity.barter
    return {
        "client_id": client.client_id,
        "cliente": client.name,
        "municipio": f"{client.city}/{client.state.upper()}",
        "perfil": context.culture.get("profile_label", client.profile.title()),
        "cultura": context.culture.get("label", client.culture),
        "temperatura": opportunity.temperature.title(),
        "score": opportunity.score,
        "equipamento": context.culture.get("equipment", "N/D"),
        "next_best_action": opportunity.next_best_action,
        "barter": barter.get("market_price_brl_per_unit"),
        "unidade_barter": barter.get("trade_unit", context.culture.get("trade_unit", "N/D")),
        "fontes_ok": sum(1 for source in context.sources.values() if source.status == "ok"),
        "fontes_total": len(context.sources),
    }


def contexts_to_rows(contexts: Iterable[ReportContext]) -> List[Dict[str, Any]]:
    return [context_to_row(context) for context in contexts]


def filter_contexts(contexts: Iterable[ReportContext], *, temperatures: Optional[Iterable[str]] = None, cultures: Optional[Iterable[str]] = None, profiles: Optional[Iterable[str]] = None, search: str = "") -> List[ReportContext]:
    temperature_set = {value.casefold() for value in temperatures or []}
    culture_set = {value.casefold() for value in cultures or []}
    profile_set = {value.casefold() for value in profiles or []}
    query = search.strip().casefold()
    result = []
    for context in contexts:
        row = context_to_row(context)
        if temperature_set and row["temperatura"].casefold() not in temperature_set:
            continue
        if culture_set and row["cultura"].casefold() not in culture_set:
            continue
        if profile_set and row["perfil"].casefold() not in profile_set:
            continue
        haystack = " ".join(str(row.get(key, "")) for key in ("cliente", "municipio", "cultura", "equipamento")).casefold()
        if query and query not in haystack:
            continue
        result.append(context)
    return result


def report_markdown(context: ReportContext) -> str:
    return render_report(context)


def save_context_report(context: ReportContext, output_dir: str | Path) -> Path:
    return write_report(context, output_dir)
