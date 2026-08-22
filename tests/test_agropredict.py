from __future__ import annotations

import json
from pathlib import Path

from agropredict.cache import SQLiteCache
from agropredict.dashboard import context_to_row, filter_contexts
from agropredict.config import load_config
from agropredict.culture import build_opportunity, critical_hours_for, normalize_culture, normalize_profile
from agropredict.models import Client, SourceResult
from agropredict.pipeline import AgroPredictPipeline
from agropredict.reports import render_report
from agropredict.sources import BrapiSource, CPTECSource


ROOT = Path(__file__).resolve().parents[1]


def test_config_is_valid_and_contains_required_matrix():
    config = load_config(ROOT / "config.json")
    assert set(config["cultures"]) == {"graos", "cana", "pecuaria", "fruta", "cafe"}
    assert set(config["profiles"]) == {"pragmatico", "sistematico"}
    assert sum(config["opportunity"]["score_weights"].values()) == 100
    assert config["reports"]["top_arguments"] == 3
    assert config["reports"]["top_objections"] == 2


def test_sqlite_cache_round_trip_and_stale(tmp_path):
    cache = SQLiteCache(tmp_path / "cache.sqlite3", ttl_hours=24)
    cache.set("test", "https://example.test", {"x": 1}, {"answer": 42}, status_code=200)
    cached = cache.get("test", "https://example.test", {"x": 1})
    assert cached is not None
    assert cached["payload"]["answer"] == 42
    assert cached["status_code"] == 200
    assert cache.get("test", "https://example.test", {"x": 2}) is None


def test_aliases_and_critical_hours():
    assert normalize_culture("Café") == "cafe"
    assert normalize_profile("Pragmático") == "pragmatico"
    config = load_config(ROOT / "config.json")
    client = Client("id", "Nome", "Sorriso", "MT", "pragmatico", "graos", tractor_hp=250, machine_hours=10000)
    critical = critical_hours_for(client, config)
    assert critical["critical_hours"] == 10000
    assert critical["utilization"] == 1.0


def test_brapi_quote_extraction_prefers_settlement():
    payload = {"results": [{"symbol": "SJCQ26", "data": {"settlement": 137.4, "close": 136.9, "settlementRate": 0.02}}]}
    result = BrapiSource._extract_quote(payload)
    assert result["price"] == 137.4
    assert result["field"] == "settlement"


def test_cptec_xml_parser():
    xml = """<cidade><nome>Sorriso</nome><uf>MT</uf><previsao><dia>22/08/2026</dia><tempo>chuva</tempo><maxima>31</maxima><minima>22</minima></previsao></cidade>"""
    parsed = CPTECSource._parse_forecast(xml)
    assert parsed["forecasts"][0]["tempo"] == "chuva"
    assert parsed["forecasts"][0]["maxima_numeric"] == 31


def test_pipeline_end_to_end_with_controlled_sources(tmp_path, monkeypatch):
    config = load_config(ROOT / "config.json")
    client = Client("e2e", "Cliente E2E", "Sorriso", "MT", "pragmatico", "graos", product="soja", tractor_hp=250, machine_hours=9000, days_to_planting=10, equipment_price_brl=1000000, annual_savings_brl=200000)
    sources = {
        "openweather": SourceResult("openweather", "ok", {"temperature_c": 28, "humidity_percent": 70, "rain_1h_mm": 5, "description": "chuva moderada"}),
        "cptec": SourceResult("cptec", "ok", {"forecasts": [{"tempo": "chuva"}]}),
        "brapi": SourceResult("brapi", "ok", {"asset": "SJC", "price": 100, "pct_change": 1.0, "symbol": "SJCQ26"}),
        "ibge_pam": SourceResult("ibge_pam", "ok", {"product": "soja", "period": "2024", "production_tons": 10000, "hectares_harvested": 3000}),
        "awesomeapi": SourceResult("awesomeapi", "ok", {"bid_brl": 5.4}),
        "rss": SourceResult("rss", "ok", {"matching_count": 1}),
    }
    monkeypatch.setattr("agropredict.pipeline.fetch_all_sources", lambda *args, **kwargs: sources)
    pipeline = AgroPredictPipeline(config, cache_path=tmp_path / "cache.sqlite3")
    summary = pipeline.run([client], output_dir=tmp_path / "reports", run_id="e2e-run")
    assert summary["status"] == "ok"
    assert Path(summary["report_paths"][0]).exists()
    assert "Guia de objeções" in Path(summary["report_paths"][0]).read_text(encoding="utf-8")


def test_dashboard_row_and_filters():
    config = load_config(ROOT / "config.json")
    client = Client("dash", "Cliente Dashboard", "Sorriso", "MT", "pragmatico", "graos", product="soja", tractor_hp=250, machine_hours=9000, days_to_planting=10)
    sources = {
        "openweather": SourceResult("openweather", "ok", {"temperature_c": 28, "humidity_percent": 70, "rain_1h_mm": 5, "description": "chuva moderada"}),
        "cptec": SourceResult("cptec", "ok", {"forecasts": [{"tempo": "chuva"}]}),
        "brapi": SourceResult("brapi", "ok", {"asset": "SJC", "price": 100, "pct_change": 1.0, "symbol": "SJCQ26"}),
        "ibge_pam": SourceResult("ibge_pam", "ok", {"product": "soja", "period": "2024", "production_tons": 10000, "hectares_harvested": 3000}),
        "awesomeapi": SourceResult("awesomeapi", "ok", {"bid_brl": 5.4}),
        "rss": SourceResult("rss", "ok", {"matching_count": 1}),
    }
    from agropredict.models import ReportContext
    opportunity = build_opportunity(client, sources, config)
    context = ReportContext(client, {**config["cultures"]["graos"], "profile_label": "Pragmático"}, sources, opportunity)
    row = context_to_row(context)
    assert row["cliente"] == "Cliente Dashboard"
    assert row["temperatura"] == "Quente"
    assert len(filter_contexts([context], temperatures=["Quente"], cultures=["Grãos"], search="sorriso")) == 1
    assert len(filter_contexts([context], temperatures=["Fria"])) == 0


def test_report_has_required_commercial_sections():
    config = load_config(ROOT / "config.json")
    client = Client("id", "Ana", "Sorriso", "MT", "pragmatico", "graos", product="soja", farm_area_ha=100, tractor_hp=250, machine_hours=9000, days_to_planting=10, equipment_price_brl=1000000, annual_savings_brl=200000)
    sources = {
        "openweather": SourceResult("openweather", "ok", {"temperature_c": 28, "humidity_percent": 70, "rain_1h_mm": 5, "description": "chuva moderada"}),
        "cptec": SourceResult("cptec", "ok", {"forecasts": [{"tempo": "chuva"}]}),
        "brapi": SourceResult("brapi", "ok", {"asset": "SJC", "price": 100, "pct_change": 1.0, "symbol": "SJCQ26"}),
        "ibge_pam": SourceResult("ibge_pam", "ok", {"product": "soja", "period": "2024", "production_tons": 10000, "hectares_harvested": 3000}),
        "awesomeapi": SourceResult("awesomeapi", "ok", {"bid_brl": 5.4}),
        "rss": SourceResult("rss", "ok", {"matching_count": 1}),
    }
    opportunity = build_opportunity(client, sources, config)
    context = __import__("agropredict.models", fromlist=["ReportContext"]).ReportContext(client, {**config["cultures"]["graos"], "profile_label": "Pragmático"}, sources, opportunity)
    report = render_report(context)
    for heading in ["Identificação", "Segmentação", "Temperatura", "Barter", "Script de abordagem", "3 argumentos", "Guia de objeções"]:
        assert heading in report
    assert report.count("**") > 10
