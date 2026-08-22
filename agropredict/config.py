"""Carga, validação e acesso seguro à configuração."""

from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, Optional


class ConfigError(ValueError):
    """Erro de configuração inválida ou incompleta."""


REQUIRED_CULTURES = {"graos", "cana", "pecuaria", "fruta", "cafe"}
REQUIRED_PROFILES = {"pragmatico", "sistematico"}
REQUIRED_SOURCES = {"openweather", "cptec", "awesomeapi", "brapi", "ibge_pam", "rss"}


def load_config(path: str | Path) -> Dict[str, Any]:
    config_path = Path(path)
    if not config_path.exists():
        raise ConfigError(f"Arquivo de configuração não encontrado: {config_path}")
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"JSON inválido em {config_path}: {exc}") from exc
    validate_config(data)
    return data


def validate_config(config: Dict[str, Any]) -> None:
    if not isinstance(config, dict):
        raise ConfigError("A configuração precisa ser um objeto JSON.")
    for section in ("project", "runtime", "opportunity", "critical_hours", "sources", "cultures", "profiles", "objections", "reports"):
        if section not in config:
            raise ConfigError(f"Seção obrigatória ausente: {section}")
    cultures = set(config["cultures"])
    missing = REQUIRED_CULTURES - cultures
    if missing:
        raise ConfigError(f"Culturas obrigatórias ausentes: {', '.join(sorted(missing))}")
    profiles = set(config["profiles"])
    missing = REQUIRED_PROFILES - profiles
    if missing:
        raise ConfigError(f"Perfis obrigatórios ausentes: {', '.join(sorted(missing))}")
    sources = set(config["sources"])
    missing = REQUIRED_SOURCES - sources
    if missing:
        raise ConfigError(f"Fontes obrigatórias ausentes: {', '.join(sorted(missing))}")
    thresholds = config["opportunity"].get("temperature_thresholds", {})
    if not {"quente", "morna", "fria"}.issubset(thresholds):
        raise ConfigError("temperature_thresholds deve conter quente, morna e fria.")
    if not 0 <= float(thresholds["morna"]) <= float(thresholds["quente"]) <= 100:
        raise ConfigError("Os thresholds de temperatura devem estar entre 0 e 100 e em ordem.")
    weights = config["opportunity"].get("score_weights", {})
    if not weights or abs(sum(float(value) for value in weights.values()) - 100) > 1e-6:
        raise ConfigError("score_weights deve somar exatamente 100.")
    if float(config["runtime"].get("cache_ttl_hours", 0)) <= 0:
        raise ConfigError("cache_ttl_hours deve ser positivo.")
    if int(config["reports"].get("top_arguments", 0)) != 3:
        raise ConfigError("A estrutura exigida prevê exatamente 3 argumentos fortes.")
    if int(config["reports"].get("top_objections", 0)) != 2:
        raise ConfigError("A estrutura exigida prevê exatamente 2 objeções.")
    for culture_name, culture in config["cultures"].items():
        for key in ("label", "equipment", "next_best_action", "arguments", "trade_unit"):
            if not culture.get(key):
                raise ConfigError(f"Cultura {culture_name} sem parâmetro obrigatório: {key}")
        for profile in REQUIRED_PROFILES:
            if len(culture["arguments"].get(profile, [])) < 3:
                raise ConfigError(f"Cultura {culture_name} precisa de ao menos 3 argumentos para {profile}.")


def env_value(config: Dict[str, Any], section: str, key: str, default: Optional[str] = None) -> Optional[str]:
    """Lê segredo pelo nome de variável definido no config, sem expor o valor."""
    env_name = config.get("sources", {}).get(section, {}).get(key)
    return os.getenv(env_name, default) if env_name else default


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Mescla overrides de teste/deploy sem alterar o objeto original."""
    result = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = deepcopy(value)
    return result
