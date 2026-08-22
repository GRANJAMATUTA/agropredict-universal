"""Modelos de domínio do AgroPredict Universal."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


@dataclass
class SourceResult:
    source: str
    status: str
    data: Dict[str, Any] = field(default_factory=dict)
    fetched_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    from_cache: bool = False
    error: Optional[str] = None
    raw: Any = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "status": self.status,
            "data": self.data,
            "fetched_at": self.fetched_at,
            "from_cache": self.from_cache,
            "error": self.error,
        }


@dataclass
class Client:
    client_id: str
    name: str
    city: str
    state: str
    profile: str
    culture: str
    product: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    cptec_code: Optional[str] = None
    farm_area_ha: Optional[float] = None
    machine_type: str = "tractor"
    machine_hours: Optional[float] = None
    engine_hours: Optional[float] = None
    threshing_hours: Optional[float] = None
    tractor_hp: Optional[float] = None
    days_to_planting: Optional[int] = None
    days_to_harvest: Optional[int] = None
    equipment_price_brl: Optional[float] = None
    annual_savings_brl: Optional[float] = None
    market_reference_price_brl_per_unit: Optional[float] = None
    market_reference_unit: Optional[str] = None
    market_reference_source: Optional[str] = None
    notes: str = ""
    extra: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "Client":
        required = ["client_id", "name", "city", "state", "profile", "culture"]
        missing = [key for key in required if not raw.get(key)]
        if missing:
            raise ValueError(f"Cliente sem campos obrigatórios: {', '.join(missing)}")
        known = {
            "client_id", "name", "city", "state", "profile", "culture", "product",
            "latitude", "longitude", "cptec_code", "farm_area_ha", "machine_type",
            "machine_hours", "engine_hours", "threshing_hours", "tractor_hp",
            "days_to_planting", "days_to_harvest", "equipment_price_brl",
            "annual_savings_brl", "market_reference_price_brl_per_unit",
            "market_reference_unit", "market_reference_source", "notes"
        }
        return cls(**{key: value for key, value in raw.items() if key in known},
                   extra={key: value for key, value in raw.items() if key not in known})

    @property
    def municipality_code(self) -> str:
        """Código IBGE municipal, quando fornecido no cadastro."""
        value = self.extra.get("ibge_municipality_code") or self.extra.get("municipality_code")
        return str(value) if value else ""


@dataclass
class Opportunity:
    score: float
    temperature: str
    reasons: List[str]
    next_best_action: str
    critical_hours: Dict[str, Any]
    metrics: Dict[str, Any]
    barter: Dict[str, Any]
    arguments: List[str]
    objections: List[Dict[str, str]]


@dataclass
class ReportContext:
    client: Client
    culture: Dict[str, Any]
    sources: Dict[str, SourceResult]
    opportunity: Opportunity
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def source_data(self, name: str) -> Dict[str, Any]:
        result = self.sources.get(name)
        return result.data if result else {}
