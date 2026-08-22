"""Regras de negócio parametrizadas para culturas e perfis comerciais."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from .models import Client, Opportunity, SourceResult


def normalize_profile(value: str) -> str:
    value = (value or "").strip().lower().replace("á", "a").replace("ã", "a").replace("é", "e")
    aliases = {"pratico": "pragmatico", "pragmático": "pragmatico", "sistemático": "sistematico", "sistema": "sistematico"}
    return aliases.get(value, value)


def normalize_culture(value: str) -> str:
    value = (value or "").strip().lower()
    aliases = {"grãos": "graos", "grao": "graos", "grão": "graos", "cana-de-acucar": "cana", "cana de acucar": "cana", "pecuária": "pecuaria", "frutas": "fruta", "café": "cafe"}
    return aliases.get(value, value)


def _number(value: Any) -> Optional[float]:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _fmt(value: Any, digits: int = 1) -> str:
    try:
        text = f"{float(value):,.{digits}f}"
        return text.replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return str(value)


def critical_hours_for(client: Client, config: Dict[str, Any]) -> Dict[str, Any]:
    machine_type = (client.machine_type or "tractor").lower()
    if machine_type in {"combine", "combine_harvester", "colheitadeira"}:
        threshold = config["critical_hours"]["combine_harvester"]
        return {"machine_type": "combine_harvester", "engine_critical_hours": threshold["engine_hours"], "threshing_critical_hours": threshold["threshing_hours"], "engine_utilization": _clamp((client.engine_hours or 0) / threshold["engine_hours"]), "threshing_utilization": _clamp((client.threshing_hours or 0) / threshold["threshing_hours"])}
    hp = client.tractor_hp or 0
    for band in config["critical_hours"]["tractor"]:
        if float(band["min_hp"]) <= hp <= float(band["max_hp"]):
            threshold = float(band["critical_hours"])
            return {"machine_type": "tractor", "tractor_hp": hp, "critical_hours": threshold, "utilization": _clamp((client.machine_hours or 0) / threshold)}
    return {"machine_type": "tractor", "tractor_hp": hp, "critical_hours": None, "utilization": 0.0}


def climate_signal(sources: Dict[str, SourceResult], config: Dict[str, Any]) -> Tuple[float, str, Dict[str, Any]]:
    weather = sources.get("openweather")
    data = weather.data if weather and weather.status == "ok" else {}
    rain = _number(data.get("rain_1h_mm")) or 0.0
    humidity = _number(data.get("humidity_percent"))
    timing = config["opportunity"]["timing"]
    min_rain = float(timing["climate_window_rain_min_mm"])
    max_rain = float(timing["climate_window_rain_max_mm"])
    max_humidity = float(timing["climate_window_humidity_max_percent"])
    forecast = sources.get("cptec")
    forecast_text = " ".join(str(item.get("tempo", "")) for item in (forecast.data.get("forecasts", []) if forecast else []))
    forecast_text_normalized = forecast_text.lower()
    rainy_forecast = any(word in forecast_text_normalized for word in ("chuva", "tempestade", "pancadas"))
    if weather and weather.status == "ok":
        if min_rain <= rain <= max_rain and (humidity is None or humidity <= max_humidity):
            return 1.0, f"chuva observada de {_fmt(rain, 1)} mm/h e umidade de {_fmt(humidity, 0)}%" if humidity is not None else f"chuva observada de {_fmt(rain, 1)} mm/h", {"rain_mm": rain, "humidity_percent": humidity, "window": "favorável"}
        if rain > max_rain or (humidity is not None and humidity > max_humidity):
            return 0.35, f"chuva/umidade acima da janela: {_fmt(rain, 1)} mm/h e {_fmt(humidity, 0)}%" if humidity is not None else f"chuva observada de {_fmt(rain, 1)} mm/h", {"rain_mm": rain, "humidity_percent": humidity, "window": "restrita"}
        if rainy_forecast:
            return 0.65, f"CPTEC indica cenário de chuva na previsão local ({forecast_text})", {"rain_mm": rain, "humidity_percent": humidity, "window": "variável"}
        return 0.55, f"condição atual sem chuva relevante ({_fmt(rain, 1)} mm/h)", {"rain_mm": rain, "humidity_percent": humidity, "window": "neutra"}
    if rainy_forecast:
        return 0.5, f"CPTEC indica chuva na previsão local ({forecast_text})", {"rain_mm": None, "humidity_percent": None, "window": "variável"}
    return 0.0, "dados de clima local indisponíveis", {"rain_mm": None, "humidity_percent": None, "window": "indisponível"}


def regional_signal(client: Client, sources: Dict[str, SourceResult], config: Dict[str, Any]) -> Tuple[float, str, Dict[str, Any]]:
    ibge = sources.get("ibge_pam")
    data = ibge.data if ibge and ibge.status == "ok" else {}
    hectares = _number(data.get("hectares_harvested")) or _number(data.get("hectares_planted"))
    production = _number(data.get("production_tons"))
    variation = config["opportunity"]["regional_variation"].get("by_uf", {}).get(client.state.upper(), config["opportunity"]["regional_variation"]["default"])
    if production and production > 0:
        signal = _clamp(0.70 + float(variation.get("positive", 0.08)))
        message = f"PAM/IBGE registra {_fmt(production, 0)} t de {data.get('product', client.product or client.culture)}" + (f" em {_fmt(hectares, 0)} ha" if hectares else "")
        return signal, message, {"hectares": hectares, "production_tons": production, "variation": variation, "period": data.get("period")}
    return 0.0, "produção municipal PAM/IBGE indisponível", {"hectares": hectares, "production_tons": production, "variation": variation, "period": data.get("period")}


def market_signal(client: Client, sources: Dict[str, SourceResult], config: Dict[str, Any]) -> Tuple[float, str, Dict[str, Any]]:
    brapi = sources.get("brapi")
    quote = brapi.data if brapi and brapi.status == "ok" else {}
    price = _number(quote.get("price"))
    pct = _number(quote.get("pct_change"))
    if price is None:
        price = client.market_reference_price_brl_per_unit
        if price is not None:
            return 0.5, f"referência manual de mercado em R$ {_fmt(price, 2)} por unidade", {"price": price, "pct_change": None, "source": client.market_reference_source or "manual"}
        return 0.0, "cotação agrícola indisponível", {"price": None, "pct_change": pct, "source": None}
    positive = float(config["opportunity"]["timing"]["market_positive_pct_change"])
    score = 1.0 if pct is not None and pct >= positive else 0.7 if pct is not None and pct >= 0 else 0.35 if pct is not None else 0.5
    return score, f"contrato {quote.get('symbol') or quote.get('asset', 'agrícola')} a {_fmt(price, 2)} ({pct:+.2f}% no período)" if pct is not None else f"contrato {quote.get('symbol') or quote.get('asset', 'agrícola')} a {_fmt(price, 2)}", {"price": price, "pct_change": pct, "source": "brapi", "quotation_type": quote.get("quotationType"), "field": quote.get("field")}


def timing_signal(client: Client, config: Dict[str, Any]) -> Tuple[float, str]:
    timing = config["opportunity"]["timing"]
    phase = config["cultures"][normalize_culture(client.culture)].get("season_phase", "manejo")
    days = client.days_to_planting if phase == "plantio" else client.days_to_harvest if phase == "colheita" else None
    threshold = timing["planting_advance_days"] if phase == "plantio" else timing["harvest_advance_days"] if phase == "colheita" else None
    if days is None or threshold is None:
        return 0.2, "calendário da janela crítica não informado"
    if days <= threshold:
        return 1.0, f"faltam {days} dias para a janela de {phase}, abaixo do alerta configurado de {threshold} dias"
    if days <= threshold * 2:
        return 0.55, f"faltam {days} dias para a janela de {phase}"
    return 0.15, f"faltam {days} dias para a janela de {phase}; urgência ainda moderada"


def barter_metrics(client: Client, culture: Dict[str, Any], market: Dict[str, Any]) -> Dict[str, Any]:
    price = _number(client.market_reference_price_brl_per_unit) or _number(market.get("price"))
    equipment_price = _number(client.equipment_price_brl)
    savings = _number(client.annual_savings_brl)
    result: Dict[str, Any] = {"trade_unit": culture.get("trade_unit"), "trade_unit_abbreviation": culture.get("trade_unit_abbreviation"), "market_price_brl_per_unit": price, "equipment_price_brl": equipment_price, "equipment_equivalent_units": None, "annual_savings_brl": savings, "annual_savings_equivalent_units": None, "payback_years": None}
    if price and price > 0:
        if equipment_price is not None:
            result["equipment_equivalent_units"] = equipment_price / price
        if savings is not None:
            result["annual_savings_equivalent_units"] = savings / price
            if savings > 0 and equipment_price is not None:
                result["payback_years"] = equipment_price / savings
    result["market_reference_source"] = client.market_reference_source or market.get("source")
    return result


def build_opportunity(client: Client, sources: Dict[str, SourceResult], config: Dict[str, Any]) -> Opportunity:
    culture_name = normalize_culture(client.culture)
    profile_name = normalize_profile(client.profile)
    culture = config["cultures"][culture_name]
    critical = critical_hours_for(client, config)
    machine_score = critical.get("utilization", 0.0)
    if critical.get("machine_type") == "combine_harvester":
        machine_score = max(critical.get("engine_utilization", 0.0), critical.get("threshing_utilization", 0.0))
    climate_score, climate_message, climate_metrics = climate_signal(sources, config)
    regional_score, regional_message, regional_metrics = regional_signal(client, sources, config)
    market_score, market_message, market_metrics = market_signal(client, sources, config)
    timing_score, timing_message = timing_signal(client, config)
    weights = config["opportunity"]["score_weights"]
    weighted = {
        "machine_life": machine_score * float(weights["machine_life"]),
        "regional_crop": regional_score * float(weights["regional_crop"]),
        "climate_window": climate_score * float(weights["climate_window"]),
        "market": market_score * float(weights["market"]),
        "timing": timing_score * float(weights["timing"]),
    }
    score = round(sum(weighted.values()), 2)
    thresholds = config["opportunity"]["temperature_thresholds"]
    temperature = "quente" if score >= float(thresholds["quente"]) else "morna" if score >= float(thresholds["morna"]) else "fria"
    reasons = [machine_message(client, critical), regional_message, climate_message, market_message, timing_message]
    metrics = {"component_scores": weighted, "raw_scores": {"machine_life": machine_score, "regional_crop": regional_score, "climate_window": climate_score, "market": market_score, "timing": timing_score}, "climate": climate_metrics, "regional": regional_metrics, "market": market_metrics}
    market_data = market_metrics
    barter = barter_metrics(client, culture, market_data)
    arguments = list(culture["arguments"][profile_name])[: int(config["reports"]["top_arguments"])]
    objections = build_objections(client, culture, sources, barter, market_data, config)
    return Opportunity(score=score, temperature=temperature, reasons=reasons, next_best_action=culture["next_best_action"], critical_hours=critical, metrics=metrics, barter=barter, arguments=arguments, objections=objections)


def machine_message(client: Client, critical: Dict[str, Any]) -> str:
    if critical.get("machine_type") == "combine_harvester":
        return f"colheitadeira com {_fmt(client.engine_hours or 0, 0)} h de motor e {_fmt(client.threshing_hours or 0, 0)} h de trilha frente aos limites parametrizados"
    return f"trator de {_fmt(client.tractor_hp or 0, 0)} cv com {_fmt(client.machine_hours or 0, 0)} h frente a {_fmt(critical.get('critical_hours') or 0, 0)} h críticas"


def build_objections(client: Client, culture: Dict[str, Any], sources: Dict[str, SourceResult], barter: Dict[str, Any], market: Dict[str, Any], config: Dict[str, Any]) -> List[Dict[str, str]]:
    weather = sources.get("openweather")
    weather_data = weather.data if weather and weather.status == "ok" else {}
    weather_signal = weather_data.get("description") or "o clima local exige atenção à janela operacional"
    trade_unit = barter.get("trade_unit") or culture.get("trade_unit")
    price = barter.get("market_price_brl_per_unit")
    equipment_units = barter.get("equipment_equivalent_units")
    savings = barter.get("annual_savings_brl")
    savings_text = f"economia anual estimada de R$ {_fmt(savings, 2)}" if savings is not None else "economia de combustível, manutenção e insumos a ser medida no diagnóstico"
    inaction_metric = "horas improdutivas, combustível e perdas de capacidade"
    if client.machine_type.lower() in {"combine", "combine_harvester", "colheitadeira"}:
        inaction_metric = "grãos deixados no campo e horas de parada na janela de colheita"
    elif normalize_culture(client.culture) == "cana":
        inaction_metric = "toneladas de ATR perdidas e paradas na frente de colheita"
    elif normalize_culture(client.culture) == "cafe":
        inaction_metric = "sacas fora do ponto ou deixadas no chão"
    values = {
        "trade_unit": trade_unit,
        "market_price": f"R$ {_fmt(price, 2)} por {trade_unit}" if price is not None else "a cotação de referência cadastrada",
        "trade_units": _fmt(equipment_units, 1) if equipment_units is not None else "o número que calcularemos com a proposta final",
        "inaction_metric": inaction_metric,
        "efficiency_savings": savings_text,
        "weather_signal": weather_signal,
    }
    order = ["preco", "juros", "clima"]
    if weather and weather.status == "ok" and weather_data.get("rain_1h_mm") is not None:
        order = ["clima", "preco", "juros"]
    elif savings is not None:
        order = ["juros", "preco", "clima"]
    result = []
    for key in order[: int(config["reports"]["top_objections"])]:
        template = config["objections"][key]
        result.append({"type": key, "label": template["label"], "question": template["question"], "response": template["response"].format(**values)})
    return result
