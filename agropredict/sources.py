"""Conectores das fontes públicas requeridas pelo AgroPredict Universal.

Cada função retorna SourceResult e nunca inventa uma cotação: quando a fonte está
indisponível, o pipeline pode continuar com cache, dados manuais ou estado ausente.
"""

from __future__ import annotations

import os
import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

from .cache import SQLiteCache
from .http import HTTPClient
from .models import Client, SourceResult


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _result(source: str, status: str, data: Optional[Dict[str, Any]] = None, *, from_cache: bool = False, error: Optional[str] = None, raw: Any = None) -> SourceResult:
    return SourceResult(source=source, status=status, data=data or {}, fetched_at=_now(), from_cache=from_cache, error=error, raw=raw)


def _clean_number(value: Any) -> Optional[float]:
    if value is None or value == "" or value == "-":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace("%", "")
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    else:
        text = text.replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def _strip_accents(text: str) -> str:
    return "".join(char for char in unicodedata.normalize("NFD", text) if unicodedata.category(char) != "Mn")


def _text(element: Optional[ET.Element]) -> str:
    return (element.text or "").strip() if element is not None else ""


class OpenWeatherSource:
    name = "openweather"

    def fetch(self, client: Client, config: Dict[str, Any], http: HTTPClient, cache: SQLiteCache) -> SourceResult:
        settings = config["sources"][self.name]
        if not settings.get("enabled", True):
            return _result(self.name, "disabled")
        api_key = os.getenv(settings.get("api_key_env", "OPENWEATHER_API_KEY"))
        if not api_key:
            return _result(self.name, "not_configured", error=f"Variável {settings.get('api_key_env')} não definida.")
        if client.latitude is None or client.longitude is None:
            return _result(self.name, "not_configured", error="Latitude/longitude não informadas no cadastro; geocodificação não é feita pelo endpoint depreciado.")
        params = {"lat": client.latitude, "lon": client.longitude, "appid": api_key, "units": settings.get("units", "metric"), "lang": settings.get("lang", "pt_br")}
        try:
            response = http.get_json(self.name, settings["base_url"], params=params, cache=cache)
            payload = response["payload"]
            weather = (payload.get("weather") or [{}])[0]
            data = {
                "latitude": payload.get("coord", {}).get("lat", client.latitude),
                "longitude": payload.get("coord", {}).get("lon", client.longitude),
                "city": payload.get("name", client.city),
                "country": payload.get("sys", {}).get("country", "BR"),
                "temperature_c": _clean_number(payload.get("main", {}).get("temp")),
                "feels_like_c": _clean_number(payload.get("main", {}).get("feels_like")),
                "humidity_percent": _clean_number(payload.get("main", {}).get("humidity")),
                "wind_speed_mps": _clean_number(payload.get("wind", {}).get("speed")),
                "cloud_percent": _clean_number(payload.get("clouds", {}).get("all")),
                "rain_1h_mm": _clean_number((payload.get("rain") or {}).get("1h")),
                "description": weather.get("description"),
                "condition_id": weather.get("id"),
                "observed_at_unix": payload.get("dt"),
                "timezone_offset_seconds": payload.get("timezone"),
            }
            return _result(self.name, "ok", data, from_cache=response["from_cache"], raw=payload)
        except Exception as exc:
            return _result(self.name, "unavailable", error=str(exc))


class CPTECSource:
    name = "cptec"

    def fetch(self, client: Client, config: Dict[str, Any], http: HTTPClient, cache: SQLiteCache) -> SourceResult:
        settings = config["sources"][self.name]
        if not settings.get("enabled", True):
            return _result(self.name, "disabled")
        base = settings["base_url"].rstrip("/")
        code = client.cptec_code
        try:
            if not code:
                search_url = base + settings.get("search_path", "/listaCidades")
                search = http.get_text(self.name, search_url, params={"city": _strip_accents(client.city).lower()}, cache=cache)
                code, locality = self._find_locality(search["payload"], client)
                if not code:
                    return _result(self.name, "not_found", error=f"Localidade não encontrada no CPTEC: {client.city}/{client.state}")
            else:
                locality = {"name": client.city, "state": client.state, "code": str(code)}
            forecast_url = base + settings.get("forecast_path", "/cidade/{city_code}/previsao.xml").format(city_code=code)
            response = http.get_text(self.name, forecast_url, cache=cache)
            parsed = self._parse_forecast(response["payload"])
            parsed["locality"] = locality
            parsed["cptec_code"] = str(code)
            return _result(self.name, "ok", parsed, from_cache=response["from_cache"], raw=response["payload"])
        except Exception as exc:
            return _result(self.name, "unavailable", error=str(exc))

    @staticmethod
    def _find_locality(xml_payload: str, client: Client) -> tuple[Optional[str], Dict[str, Any]]:
        root = ET.fromstring(xml_payload)
        candidates = []
        for element in root.iter():
            tag = element.tag.lower().split("}")[-1]
            if tag in {"cidade", "localidade"}:
                name = _text(element.find("nome")) or element.attrib.get("nome", "")
                state = _text(element.find("uf")) or element.attrib.get("uf", "")
                code = _text(element.find("id")) or element.attrib.get("id", "") or element.attrib.get("codigo", "")
                candidates.append({"name": name, "state": state, "code": code})
        target = _strip_accents(client.city).casefold()
        for item in candidates:
            if _strip_accents(item["name"]).casefold() == target and (not item["state"] or item["state"].upper() == client.state.upper()):
                return item["code"], item
        for item in candidates:
            if target in _strip_accents(item["name"]).casefold():
                return item["code"], item
        return None, {}

    @staticmethod
    def _parse_forecast(xml_payload: str) -> Dict[str, Any]:
        root = ET.fromstring(xml_payload)
        city = root.find("cidade")
        forecasts: List[Dict[str, Any]] = []
        for element in root.iter():
            if element.tag.lower().split("}")[-1] != "previsao":
                continue
            record: Dict[str, Any] = {}
            for child in list(element):
                key = child.tag.lower().split("}")[-1]
                record[key] = _text(child)
            if record:
                for key in ("maxima", "minima", "iuv", "tempo"):
                    if key in record:
                        numeric = _clean_number(record[key])
                        if numeric is not None and key != "tempo":
                            record[f"{key}_numeric"] = numeric
                forecasts.append(record)
        return {
            "city": _text(city.find("nome")) if city is not None else "",
            "state": _text(city.find("uf")) if city is not None else "",
            "forecasts": forecasts,
        }


class AwesomeAPISource:
    name = "awesomeapi"

    def fetch(self, client: Client, config: Dict[str, Any], http: HTTPClient, cache: SQLiteCache) -> SourceResult:
        settings = config["sources"][self.name]
        if not settings.get("enabled", True):
            return _result(self.name, "disabled")
        pair = settings.get("pairs", {}).get("USD", "USD-BRL")
        url = settings["base_url"].rstrip("/") + "/" + pair
        headers = {}
        api_key = os.getenv(settings.get("api_key_env", "AWESOMEAPI_KEY"))
        if api_key:
            headers["x-api-key"] = api_key
        try:
            response = http.get_json(self.name, url, headers=headers or None, cache=cache)
            payload = response["payload"]
            quote = payload.get(pair.replace("-", "")) or next(iter(payload.values()), {})
            data = {"pair": pair, "bid_brl": _clean_number(quote.get("bid")), "ask_brl": _clean_number(quote.get("ask")), "high_brl": _clean_number(quote.get("high")), "low_brl": _clean_number(quote.get("low")), "pct_change": _clean_number(quote.get("pctChange")), "timestamp": quote.get("timestamp"), "create_date": quote.get("create_date"), "name": quote.get("name")}
            return _result(self.name, "ok", data, from_cache=response["from_cache"], raw=payload)
        except Exception as exc:
            return _result(self.name, "unavailable", error=str(exc))


class BrapiSource:
    name = "brapi"

    def fetch(self, client: Client, config: Dict[str, Any], http: HTTPClient, cache: SQLiteCache) -> SourceResult:
        settings = config["sources"][self.name]
        if not settings.get("enabled", True):
            return _result(self.name, "disabled")
        culture = config["cultures"].get(client.culture, {})
        product = client.product or culture.get("default_product") or client.culture
        asset = culture.get("market_asset_by_product", {}).get(product) or settings.get("assets", {}).get(client.culture, "")
        if not asset:
            return _result(self.name, "not_applicable", {"asset": "", "product": product}, error="Não há contrato B3 configurado para esta cultura.")
        url = settings["base_url"].rstrip("/") + settings.get("term_structure_path", "/futures/term-structure")
        params = {"asset": asset}
        token = os.getenv(settings.get("token_env", "BRAPI_TOKEN"))
        headers = {"Authorization": f"Bearer {token}"} if token else None
        try:
            response = http.get_json(self.name, url, params=params, headers=headers, cache=cache)
            payload = response["payload"]
            quote = self._extract_quote(payload)
            if quote.get("price") is None:
                return _result(self.name, "unavailable", {"asset": asset, "product": product}, from_cache=response["from_cache"], error="A resposta não contém settlement/close/preço reconhecível.", raw=payload)
            quote.update({"asset": asset, "product": product})
            return _result(self.name, "ok", quote, from_cache=response["from_cache"], raw=payload)
        except Exception as exc:
            return _result(self.name, "unavailable", {"asset": asset, "product": product}, error=str(exc))

    @classmethod
    def _extract_quote(cls, payload: Any) -> Dict[str, Any]:
        preferred = ("settlement", "regularMarketPrice", "price", "close", "lastPrice", "last")
        candidate: Dict[str, Any] = {}

        def visit(node: Any) -> None:
            nonlocal candidate
            if isinstance(node, dict):
                for key in preferred:
                    if key in node and _clean_number(node[key]) is not None and "price" not in candidate:
                        candidate["price"] = _clean_number(node[key])
                        candidate["field"] = key
                for key in ("symbol", "asset", "quotationType", "settlementRate", "expirationDate", "contractMultiplier"):
                    if key in node and key not in candidate:
                        candidate[key] = node[key]
                for value in node.values():
                    visit(value)
            elif isinstance(node, list):
                for value in node:
                    visit(value)
        visit(payload)
        candidate["unit"] = "preço conforme contrato"
        return candidate


class IBGEPAMSource:
    name = "ibge_pam"

    def fetch(self, client: Client, config: Dict[str, Any], http: HTTPClient, cache: SQLiteCache) -> SourceResult:
        settings = config["sources"][self.name]
        if not settings.get("enabled", True):
            return _result(self.name, "disabled")
        municipality = client.municipality_code or "all"
        culture = config["cultures"].get(client.culture, {})
        product = client.product or culture.get("default_product") or client.culture
        product_id = settings.get("product_ids", {}).get(product)
        if not product_id:
            return _result(self.name, "not_applicable", error=f"Produto sem código PAM configurado: {product}")
        variables = ",".join(str(item) for item in settings.get("variables", [8331, 216, 214, 112, 215]))
        url = settings["base_url"].rstrip("/") + f"/t/{settings.get('table', 5457)}/n{settings.get('territory_level', 6)}/{municipality}/v/{variables}/p/{settings.get('period', 'last')}/c{settings.get('product_classification', 782)}/{product_id}"
        try:
            response = http.get_any(self.name, url, cache=cache)
            records = response["payload"] if isinstance(response["payload"], list) else [response["payload"]]
            normalized = self._normalize(records, client, product)
            return _result(self.name, "ok", normalized, from_cache=response["from_cache"], raw=records)
        except Exception as exc:
            return _result(self.name, "unavailable", {"product": product, "municipality_code": municipality}, error=str(exc))

    @staticmethod
    def _normalize(records: Iterable[Dict[str, Any]], client: Client, product: str) -> Dict[str, Any]:
        rows = [row for row in records if isinstance(row, dict) and row.get("D2C") not in ("Total", "")]
        if not rows:
            rows = [row for row in records if isinstance(row, dict)]
        latest = rows[-1] if rows else {}
        def value(*keys: str) -> Optional[float]:
            for key in keys:
                if key in latest:
                    number = _clean_number(latest[key])
                    if number is not None:
                        return number
            return None
        return {
            "product": product,
            "city": latest.get("D1N") or client.city,
            "state": client.state,
            "municipality_code": client.municipality_code,
            "period": latest.get("D3N") or latest.get("D3C"),
            "hectares_planted": value("V8331", "V8331N"),
            "hectares_harvested": value("V216", "V216N"),
            "production_tons": value("V214", "V214N"),
            "yield_kg_per_ha": value("V112", "V112N", "V215"),
            "production_value_thousand_brl": value("V215", "V215N"),
            "record_count": len(records),
        }


class RSSSource:
    name = "rss"

    def fetch(self, client: Client, config: Dict[str, Any], http: HTTPClient, cache: SQLiteCache) -> SourceResult:
        settings = config["sources"][self.name]
        if not settings.get("enabled", True):
            return _result(self.name, "disabled")
        keywords = [_strip_accents(item).casefold() for item in settings.get("keywords", [])]
        items: List[Dict[str, Any]] = []
        source_status: List[Dict[str, Any]] = []
        for feed in settings.get("feeds", []):
            try:
                response = http.get_text(self.name, feed["url"], cache=cache)
                parsed = self._parse_feed(response["payload"], feed["name"], keywords, int(settings.get("max_items_per_feed", 10)))
                items.extend(parsed)
                source_status.append({"name": feed["name"], "status": "ok", "from_cache": response["from_cache"], "count": len(parsed)})
            except Exception as exc:
                source_status.append({"name": feed["name"], "status": "unavailable", "error": str(exc)})
        status = "ok" if items or any(item["status"] == "ok" for item in source_status) else "unavailable"
        return _result(self.name, status, {"items": items, "feeds": source_status, "matching_count": len(items)}, error=None if status == "ok" else "Nenhum feed RSS respondeu.")

    @staticmethod
    def _parse_feed(xml_payload: str, source_name: str, keywords: List[str], limit: int) -> List[Dict[str, Any]]:
        root = ET.fromstring(xml_payload)
        result: List[Dict[str, Any]] = []
        for element in root.iter():
            tag = element.tag.lower().split("}")[-1]
            if tag not in {"item", "entry"}:
                continue
            fields: Dict[str, str] = {}
            for child in list(element):
                child_tag = child.tag.lower().split("}")[-1]
                if child_tag == "link" and child.attrib.get("href"):
                    fields["link"] = child.attrib["href"]
                elif child_tag in {"title", "description", "summary", "pubdate", "published", "updated", "link"}:
                    text = _text(child)
                    if text and child_tag not in fields:
                        fields[child_tag] = text
            haystack = _strip_accents(" ".join(fields.values())).casefold()
            if keywords and not any(keyword in haystack for keyword in keywords):
                continue
            result.append({"source": source_name, "title": fields.get("title", "Sem título"), "summary": fields.get("description") or fields.get("summary", ""), "link": fields.get("link", ""), "published": fields.get("pubdate") or fields.get("published") or fields.get("updated", "")})
            if len(result) >= limit:
                break
        return result


def fetch_all_sources(client: Client, config: Dict[str, Any], http: HTTPClient, cache: SQLiteCache) -> Dict[str, SourceResult]:
    connectors = [OpenWeatherSource(), CPTECSource(), AwesomeAPISource(), BrapiSource(), IBGEPAMSource(), RSSSource()]
    return {connector.name: connector.fetch(client, config, http, cache) for connector in connectors}
