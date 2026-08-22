"""Executor contínuo opcional para hosts sempre ligados.

Para hospedagens com cron, prefira executar o comando `run` uma vez por dia.
Este módulo é útil quando o serviço já possui um worker persistente.
"""

from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path

from .config import load_config
from .pipeline import run_from_files


LOGGER = logging.getLogger("agropredict.scheduler")


def run_forever(config_path: str, clients_path: str, cache_path: str, output_dir: str | None = None) -> None:
    config = load_config(config_path)
    interval = int(config["runtime"].get("daily_interval_seconds", 86400))
    while True:
        try:
            summary = run_from_files(config_path, clients_path, cache_path=cache_path, output_dir=output_dir)
            LOGGER.info("Atualização concluída: %s", summary)
        except Exception:
            LOGGER.exception("Falha na atualização; nova tentativa após o intervalo configurado")
        time.sleep(interval)


def main() -> int:
    parser = argparse.ArgumentParser(description="Worker diário do AgroPredict Universal")
    parser.add_argument("--config", default="config.json")
    parser.add_argument("--clients", default="data/clientes.json")
    parser.add_argument("--cache", default="data/agropredict_cache.sqlite3")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run_forever(args.config, args.clients, args.cache, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
