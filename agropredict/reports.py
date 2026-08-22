"""Renderização dos relatórios comerciais em Markdown."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from .models import ReportContext, SourceResult


def _num(value: Any, digits: int = 2) -> str:
    if value is None:
        return "N/D"
    try:
        text = f"{float(value):,.{digits}f}"
        return text.replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return str(value)


def _brl(value: Any) -> str:
    return "N/D" if value is None else f"R$ {_num(value, 2)}"


def _pct(value: Any) -> str:
    return "N/D" if value is None else f"{_num(value, 2)}%"


def _status(source: SourceResult) -> str:
    labels = {"ok": "OK", "unavailable": "Indisponível", "not_configured": "Não configurado", "not_found": "Não encontrado", "not_applicable": "Não aplicável", "disabled": "Desabilitado"}
    return labels.get(source.status, source.status)


def _weather_line(context: ReportContext) -> str:
    weather = context.sources.get("openweather")
    if weather and weather.status == "ok":
        data = weather.data
        description = data.get("description") or "condição não descrita"
        rain = _num(data.get("rain_1h_mm"), 1) if data.get("rain_1h_mm") is not None else "0,0"
        humidity = _num(data.get("humidity_percent"), 0) if data.get("humidity_percent") is not None else "N/D"
        return f"{description}, { _num(data.get('temperature_c'), 1) } °C, chuva de {rain} mm/h e umidade de {humidity}%"
    cptec = context.sources.get("cptec")
    if cptec and cptec.status == "ok" and cptec.data.get("forecasts"):
        forecast = cptec.data["forecasts"][0]
        return f"previsão CPTEC para {forecast.get('tempo', 'condição variável')}"
    return "dados locais de clima indisponíveis; validar antes da ligação"


def _regional_line(context: ReportContext) -> str:
    regional = context.sources.get("ibge_pam")
    if regional and regional.status == "ok":
        data = regional.data
        pieces = []
        if data.get("production_tons") is not None:
            pieces.append(f"{_num(data['production_tons'], 0)} toneladas produzidas")
        if data.get("hectares_harvested") is not None:
            pieces.append(f"{_num(data['hectares_harvested'], 0)} ha colhidos")
        if pieces:
            return ", ".join(pieces) + f" no período {data.get('period', 'mais recente')}"
    return "produção municipal PAM/IBGE ainda não disponível"


def _opening_script(context: ReportContext) -> str:
    client = context.client
    culture = context.culture
    phase = culture.get("season_phase", "manejo")
    days = client.days_to_planting if phase == "plantio" else client.days_to_harvest if phase == "colheita" else None
    timing = f"faltam {days} dias para a janela de {phase}" if days is not None else "a janela operacional precisa ser confirmada"
    return (f"Bom dia, {client.name}. Eu estou acompanhando os dados de {client.city}/{client.state}: "
            f"a PAM do IBGE indica {_regional_line(context)} e o clima local está {_weather_line(context)}. "
            f"Como {timing}, quero comparar em poucos minutos o custo de manter a máquina atual com "
            f"o ganho de capacidade e disponibilidade de uma solução de {culture.get('label', client.culture)}. "
            f"Se os números não fecharem, paramos por aqui; se fecharem, o senhor terá uma decisão baseada em dados.")


def _source_rows(context: ReportContext) -> str:
    lines = ["| Fonte | Status | Cache | Evidência principal |", "|---|---|---:|---|"]
    for name, result in context.sources.items():
        evidence = result.error or "dados coletados"
        if result.status == "ok":
            if name == "openweather":
                evidence = result.data.get("description") or "clima atual"
            elif name == "ibge_pam":
                evidence = f"período {result.data.get('period', 'N/D')}"
            elif name == "brapi":
                evidence = f"{result.data.get('asset', '')} {result.data.get('symbol', '')}".strip()
            elif name == "rss":
                evidence = f"{result.data.get('matching_count', 0)} itens filtrados"
            else:
                evidence = "dados coletados"
        lines.append(f"| {name} | {_status(result)} | {'sim' if result.from_cache else 'não'} | {str(evidence).replace('|', '/')} |")
    return "\n".join(lines)


def render_report(context: ReportContext) -> str:
    client = context.client
    culture = context.culture
    opportunity = context.opportunity
    barter = opportunity.barter
    metrics = opportunity.metrics
    profile_label = context.culture.get("profile_label") or client.profile.title()
    score_label = opportunity.temperature.title()
    reasons = "\n".join(f"- {reason}" for reason in opportunity.reasons)
    arguments = "\n".join(f"{index}. **{argument}**" for index, argument in enumerate(opportunity.arguments, 1))
    objections = []
    for index, objection in enumerate(opportunity.objections, 1):
        objections.append(f"### {index}. {objection['label']}\n\n> **Cliente:** “{objection['question']}”\n\n**Resposta exata sugerida:** {objection['response']}")
    objection_text = "\n\n".join(objections)
    source_rows = _source_rows(context)
    market_source = barter.get("market_reference_source") or "N/D"
    generated_at = datetime.fromisoformat(context.generated_at.replace("Z", "+00:00")).strftime("%d/%m/%Y %H:%M UTC")
    return f"""# AgroPredict Universal — Relatório Comercial

> **Uso interno de vendas.** Este documento é uma recomendação determinística baseada nos dados coletados, no cadastro do cliente e nos parâmetros de `config.json`. Valores ausentes estão marcados como **N/D** e devem ser confirmados antes de uma proposta.

## 1. Identificação

| Campo | Valor |
|---|---|
| Cliente | **{client.name}** |
| Município/UF | **{client.city}/{client.state.upper()}** |
| Perfil | **{profile_label}** |
| ID | `{client.client_id}` |
| Área cadastrada | {_num(client.farm_area_ha, 0)} ha |
| Equipamento atual | {client.machine_type} |

## 2. Segmentação e próxima ação

| Campo | Recomendação |
|---|---|
| Cultura principal | **{culture.get('label', client.culture)}** |
| Produto considerado | {client.product or culture.get('default_product', 'N/D')} |
| Equipamento recomendado | **{culture.get('equipment', 'N/D')}** |
| Next Best Action | **{opportunity.next_best_action}** |
| Fase operacional | {culture.get('season_phase', 'manejo')} |

## 3. Temperatura da oportunidade

# {score_label} · {_num(opportunity.score, 1)}/100

**Leitura executiva:** a oportunidade foi classificada como **{opportunity.temperature}** pelo cruzamento dos sinais de vida útil, produção regional, clima, mercado e proximidade da janela operacional.

### Sinais usados no score

{reasons}

| Componente | Score ponderado |
|---|---:|
| Vida útil / horas críticas | {_num(metrics['component_scores'].get('machine_life'), 1)} |
| Produção regional | {_num(metrics['component_scores'].get('regional_crop'), 1)} |
| Janela climática | {_num(metrics['component_scores'].get('climate_window'), 1)} |
| Mercado | {_num(metrics['component_scores'].get('market'), 1)} |
| Timing de plantio/colheita | {_num(metrics['component_scores'].get('timing'), 1)} |
| **Total** | **{_num(opportunity.score, 1)}** |

## 4. Relação de troca atualizada — Barter

| Indicador | Valor |
|---|---:|
| Unidade da cultura | **{barter.get('trade_unit', culture.get('trade_unit', 'N/D'))}** |
| Cotação de referência | **{_brl(barter.get('market_price_brl_per_unit'))} por unidade** |
| Fonte da cotação | {market_source} |
| Preço do equipamento informado | {_brl(barter.get('equipment_price_brl'))} |
| Investimento equivalente | **{_num(barter.get('equipment_equivalent_units'), 1)} {barter.get('trade_unit', '')}** |
| Economia anual estimada | {_brl(barter.get('annual_savings_brl'))} |
| Economia anual equivalente | {_num(barter.get('annual_savings_equivalent_units'), 1)} {barter.get('trade_unit', '')} |
| Payback simples | {_num(barter.get('payback_years'), 1)} anos |

> **Nota de precisão:** contratos B3 de commodities podem exigir token/plano e podem ser cotados em preço de contrato. O sistema só converte para a unidade de barter quando existe uma referência monetária configurada ou retornada pela fonte; caso contrário, mantém **N/D** em vez de fabricar uma equivalência.

## 5. 🚀 Script de abordagem — o que falar na ligação

> { _opening_script(context) }

**Pergunta de diagnóstico para avançar:** “Quantas horas e hectares o senhor precisa cobrir na janela crítica, e qual foi o custo real da última parada ou perda de capacidade?”

## 6. 🎯 Os 3 argumentos mais fortes

{arguments}

## 7. 🛡️ Guia de objeções — como rebater

{objection_text}

## 8. Checklist de manejo e próximos passos

| Ordem | Ação do vendedor | Evidência a confirmar |
|---:|---|---|
| 1 | Confirmar horas reais, potência e tipo de máquina | Horímetro, motor e trilha quando aplicável |
| 2 | Validar área e janela de plantio/colheita | Calendário do cliente e dias restantes |
| 3 | Substituir referências N/D por cotação e proposta do dia | Barter, preço, financiamento e condição comercial |
| 4 | Quantificar custo da inação | Combustível, manutenção, perdas, terceirização e parada |
| 5 | Agendar demonstração ou visita técnica | Área, talhão e condição operacional |

## 9. Qualidade e rastreabilidade dos dados

{source_rows}

**Gerado em:** {generated_at}  
**Configuração:** `config.json`  
**Versão do projeto:** AgroPredict Universal 0.1.0

### Referências técnicas

[1]: https://openweathermap.org/current "OpenWeather Current Weather Data"
[2]: https://servicos.cptec.inpe.br/XML/ "CPTEC/INPE Web Service XML"
[3]: https://docs.awesomeapi.com.br/api-de-moedas "AwesomeAPI — API de Cotações"
[4]: https://brapi.dev/docs/futuros "brapi.dev — Futuros"
[5]: https://apisidra.ibge.gov.br/ "API SIDRA/IBGE"
[6]: https://www.embrapa.br/en/noticias-rss "Embrapa RSS"
"""


def write_report(context: ReportContext, output_dir: str | Path) -> Path:
    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_id = "".join(char if char.isalnum() or char in "-_" else "_" for char in context.client.client_id)
    path = target_dir / f"relatorio_{safe_id}.md"
    path.write_text(render_report(context), encoding="utf-8")
    return path
