"""Geração offline de um relatório de demonstração."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from .culture import build_opportunity
from .models import Client, ReportContext, SourceResult
from .reports import render_report


def build_sample_context_data(config: Dict[str, Any]) -> ReportContext:
    client = Client(
        client_id="cliente-demo-001",
        name="João Ribeiro",
        city="Sorriso",
        state="MT",
        profile="pragmatico",
        culture="graos",
        product="soja",
        latitude=-12.54,
        longitude=-55.72,
        cptec_code="",
        farm_area_ha=2400,
        machine_type="tractor",
        machine_hours=9400,
        tractor_hp=250,
        days_to_planting=14,
        equipment_price_brl=2100000,
        annual_savings_brl=350000,
        market_reference_price_brl_per_unit=137.40,
        market_reference_unit="sacas",
        market_reference_source="demonstração ilustrativa",
    )
    sources = {
        "openweather": SourceResult("openweather", "ok", {"city": "Sorriso", "country": "BR", "temperature_c": 28.4, "humidity_percent": 72, "rain_1h_mm": 7.2, "description": "chuva moderada"}),
        "cptec": SourceResult("cptec", "ok", {"forecasts": [{"data": "22/08/2026", "tempo": "pancadas de chuva"}], "cptec_code": "demo"}),
        "awesomeapi": SourceResult("awesomeapi", "ok", {"pair": "USD-BRL", "bid_brl": 5.42, "pct_change": 0.32}),
        "brapi": SourceResult("brapi", "ok", {"asset": "SJC", "product": "soja", "symbol": "SJCQ26", "price": 137.40, "pct_change": 1.2, "field": "settlement"}),
        "ibge_pam": SourceResult("ibge_pam", "ok", {"product": "soja", "city": "Sorriso", "period": "2024", "hectares_harvested": 820000, "production_tons": 2788000, "yield_kg_per_ha": 3400}),
        "rss": SourceResult("rss", "ok", {"matching_count": 3, "items": [{"title": "Exemplo de notícia sobre janela e crédito"}]}),
    }
    opportunity = build_opportunity(client, sources, config)
    culture = config["cultures"]["graos"].copy()
    culture["profile_label"] = config["profiles"]["pragmatico"]["label"]
    context = ReportContext(client=client, culture=culture, sources=sources, opportunity=opportunity, generated_at=datetime.now(timezone.utc).isoformat())
    return context


def build_sample_context(config: Dict[str, Any]) -> str:
    """Mantém a API original que retorna apenas o Markdown da demonstração."""
    return render_report(build_sample_context_data(config))
