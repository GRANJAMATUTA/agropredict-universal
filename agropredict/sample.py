"""Geração offline de um relatório de demonstração."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from .culture import build_opportunity, normalize_culture, normalize_profile
from .models import Client, ReportContext, SourceResult
from .reports import render_report


def build_offline_context(config: Dict[str, Any], client: Client) -> ReportContext:
    """Monta um diagnóstico determinístico sem rede para demonstrações e testes."""
    culture_name = normalize_culture(client.culture)
    profile_name = normalize_profile(client.profile)
    client.culture = culture_name
    client.profile = profile_name
    culture_config = config["cultures"][culture_name]
    product = client.product or culture_config.get("default_product")
    client.product = product
    market_price = client.market_reference_price_brl_per_unit or 100.0
    area = client.farm_area_ha or 100.0
    production = max(area * 3.2, 10000.0)
    asset = (culture_config.get("market_asset_by_product", {}).get(product) or product or culture_name).upper()
    sources = {
        "openweather": SourceResult("openweather", "ok", {"city": client.city, "country": "BR", "temperature_c": 27.0, "humidity_percent": 70, "rain_1h_mm": 6.0, "description": "chuva moderada — demonstração offline"}),
        "cptec": SourceResult("cptec", "ok", {"forecasts": [{"data": datetime.now(timezone.utc).strftime("%d/%m/%Y"), "tempo": "pancadas de chuva — demonstração offline"}], "cptec_code": "demo-offline"}),
        "awesomeapi": SourceResult("awesomeapi", "ok", {"pair": "USD-BRL", "bid_brl": 5.40, "pct_change": 0.0, "mode": "demo"}),
        "brapi": SourceResult("brapi", "ok", {"asset": asset, "product": product, "symbol": f"{asset}-DEMO", "price": market_price, "pct_change": 0.8, "field": "referência manual/demonstração"}),
        "ibge_pam": SourceResult("ibge_pam", "ok", {"product": product, "city": client.city, "period": "demonstração", "hectares_harvested": area, "production_tons": production, "yield_kg_per_ha": 3200}),
        "rss": SourceResult("rss", "ok", {"matching_count": 1, "items": [{"title": "Sinal demonstrativo de janela e crédito"}], "mode": "demo"}),
    }
    opportunity = build_opportunity(client, sources, config)
    culture = culture_config.copy()
    culture["profile_label"] = config["profiles"][profile_name]["label"]
    culture["offline_mode"] = True
    return ReportContext(client=client, culture=culture, sources=sources, opportunity=opportunity, generated_at=datetime.now(timezone.utc).isoformat())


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
