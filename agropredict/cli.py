"""CLI do AgroPredict Universal."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import load_config
from .pipeline import AgroPredictPipeline, load_clients, run_from_files


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="AgroPredict Universal — inteligência comercial para máquinas agrícolas")
    parser.add_argument("--config", default="config.json", help="Caminho do config.json")
    parser.add_argument("--cache", default="data/agropredict_cache.sqlite3", help="Caminho do cache SQLite")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser("validate-config", help="Validar config.json")
    validate.set_defaults(handler=_validate_config)

    run = subparsers.add_parser("run", help="Consultar dados e gerar relatórios")
    run.add_argument("--clients", default="data/clientes.json", help="JSON com clientes")
    run.add_argument("--output", default=None, help="Pasta dos relatórios Markdown")
    run.set_defaults(handler=_run)

    sample = subparsers.add_parser("sample", help="Gerar relatório offline usando dados de demonstração")
    sample.add_argument("--output", default="examples/relatorio_joao.md", help="Arquivo Markdown de saída")
    sample.set_defaults(handler=_sample)
    return parser


def _validate_config(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    print(f"Configuração válida: {config['project']['name']} {config['project']['version']}")
    print(f"Culturas: {', '.join(config['cultures'])}")
    print(f"TTL do cache: {config['runtime']['cache_ttl_hours']} horas")
    return 0


def _run(args: argparse.Namespace) -> int:
    summary = run_from_files(args.config, args.clients, cache_path=args.cache, output_dir=args.output)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["status"] in {"ok", "partial"} else 1


def _sample(args: argparse.Namespace) -> int:
    from .sample import build_sample_context
    config = load_config(args.config)
    context = build_sample_context(config)
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(context, encoding="utf-8")
    print(f"Relatório de demonstração salvo em: {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.handler(args)
    except Exception as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
