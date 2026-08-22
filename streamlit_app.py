"""Interface web Streamlit do AgroPredict Universal.

Execute na raiz do projeto:
    streamlit run streamlit_app.py
"""

from __future__ import annotations

import io
import json
import os
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import pandas as pd
import streamlit as st

from agropredict.config import load_config
from agropredict.dashboard import DashboardState, contexts_to_rows, evaluate_clients, filter_contexts
from agropredict.models import Client, ReportContext
from agropredict.pipeline import AgroPredictPipeline, load_clients
from agropredict.reports import render_report
from agropredict.sample import build_offline_context, build_sample_context_data


ROOT = Path(__file__).resolve().parent
DEFAULT_CONFIG_PATH = ROOT / "config.json"
DEFAULT_CLIENTS_PATH = ROOT / "data" / "clientes.json"
EXAMPLE_CLIENTS_PATH = ROOT / "data" / "clientes.example.json"
DEFAULT_CACHE_PATH = ROOT / "data" / "agropredict_cache.sqlite3"
DEFAULT_OUTPUT_PATH = ROOT / "output" / "reports"

st.set_page_config(page_title="AgroPredict Universal", page_icon="🌾", layout="wide", initial_sidebar_state="expanded")

st.markdown(
    """
    <style>
      .main { background: #f7faf8; }
      .block-container { padding-top: 1.5rem; padding-bottom: 3rem; max-width: 1500px; }
      h1, h2, h3 { color: #173f2a; }
      [data-testid="stMetric"] { background: white; border: 1px solid #dce9df; border-radius: 12px; padding: 12px; box-shadow: 0 2px 10px rgba(23,63,42,.04); }
      .hero { background: linear-gradient(120deg, #164d31 0%, #28794a 65%, #6fae55 100%); color: white; padding: 28px 34px; border-radius: 18px; margin-bottom: 22px; }
      .hero h1 { color: white; margin: 0; font-size: 2.1rem; }
      .hero p { margin: 8px 0 0; color: #e7f5ea; font-size: 1.05rem; }
      .small-muted { color: #587365; font-size: .88rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def get_config(config_path: str, config_mtime_ns: int) -> Dict[str, Any]:
    return load_config(config_path)


@st.cache_resource(show_spinner=False)
def get_pipeline(config_path: str, cache_path: str, config_mtime_ns: int) -> AgroPredictPipeline:
    config = load_config(config_path)
    return AgroPredictPipeline(config, cache_path=cache_path)


def parse_clients_payload(raw_bytes: bytes) -> List[Client]:
    payload = json.loads(raw_bytes.decode("utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("clients") or payload.get("clientes") or [payload]
    if not isinstance(payload, list):
        raise ValueError("O JSON precisa ser uma lista de clientes ou conter a chave `clients`.")
    return [Client.from_dict(item) for item in payload]


def load_streamlit_secrets_into_environment() -> None:
    """Compatibiliza Settings > Secrets do Streamlit com os conectores existentes."""
    try:
        secret_values = {
            "OPENWEATHER_API_KEY": st.secrets.get("OPENWEATHER_API_KEY", ""),
            "BRAPI_TOKEN": st.secrets.get("BRAPI_TOKEN", ""),
            "AWESOMEAPI_KEY": st.secrets.get("AWESOMEAPI_KEY", ""),
        }
    except Exception:
        secret_values = {}
    for name, value in secret_values.items():
        if value and not os.getenv(name):
            os.environ[name] = str(value)


def apply_credentials() -> None:
    credentials = {
        "OPENWEATHER_API_KEY": st.session_state.get("openweather_key", "").strip(),
        "BRAPI_TOKEN": st.session_state.get("brapi_token", "").strip(),
        "AWESOMEAPI_KEY": st.session_state.get("awesome_key", "").strip(),
    }
    for name, value in credentials.items():
        if value:
            os.environ[name] = value
    st.session_state["credentials_applied"] = True


def source_health(contexts: Iterable[ReportContext]) -> pd.DataFrame:
    counter: Counter[str] = Counter()
    for context in contexts:
        for name, result in context.sources.items():
            counter[f"{name} · {result.status}"] += 1
    rows = [{"Fonte / status": key, "Clientes": value} for key, value in sorted(counter.items())]
    return pd.DataFrame(rows)


def score_frame(contexts: Iterable[ReportContext]) -> pd.DataFrame:
    rows = []
    for context in contexts:
        client = context.client
        components = context.opportunity.metrics.get("component_scores", {})
        rows.append({
            "Cliente": client.name,
            "Score": context.opportunity.score,
            "Vida útil": components.get("machine_life", 0),
            "Regional": components.get("regional_crop", 0),
            "Clima": components.get("climate_window", 0),
            "Mercado": components.get("market", 0),
            "Timing": components.get("timing", 0),
        })
    return pd.DataFrame(rows)


def build_custom_client(config: Dict[str, Any]) -> Client:
    culture = st.session_state.get("form_culture", "graos")
    profile = st.session_state.get("form_profile", "pragmatico")
    machine_type = st.session_state.get("form_machine_type", "tractor")
    def optional_float(key: str, allow_negative: bool = False) -> Optional[float]:
        value = float(st.session_state.get(key, 0) or 0)
        if allow_negative:
            return value if value != 0 else None
        return value if value > 0 else None
    def optional_int(key: str) -> Optional[int]:
        value = int(st.session_state.get(key, 0) or 0)
        return value if value > 0 else None
    return Client(
        client_id=st.session_state["form_client_id"].strip() or "diagnostico-interativo",
        name=st.session_state["form_name"].strip(),
        city=st.session_state["form_city"].strip(),
        state=st.session_state["form_state"].strip().upper(),
        profile=profile,
        culture=culture,
        product=st.session_state.get("form_product") or None,
        latitude=optional_float("form_latitude", allow_negative=True),
        longitude=optional_float("form_longitude", allow_negative=True),
        farm_area_ha=optional_float("form_area"),
        machine_type=machine_type,
        machine_hours=optional_float("form_machine_hours"),
        engine_hours=optional_float("form_engine_hours"),
        threshing_hours=optional_float("form_threshing_hours"),
        tractor_hp=optional_float("form_tractor_hp"),
        days_to_planting=optional_int("form_days_planting"),
        days_to_harvest=optional_int("form_days_harvest"),
        equipment_price_brl=optional_float("form_equipment_price"),
        annual_savings_brl=optional_float("form_annual_savings"),
        market_reference_price_brl_per_unit=optional_float("form_market_price"),
        market_reference_unit=config["cultures"][culture].get("trade_unit"),
        market_reference_source="informado no diagnóstico interativo",
    )


def report_zip(contexts: Iterable[ReportContext]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for context in contexts:
            safe_id = "".join(char if char.isalnum() or char in "-_" else "_" for char in context.client.client_id)
            archive.writestr(f"relatorio_{safe_id}.md", render_report(context))
    return buffer.getvalue()


def sidebar_controls(config: Dict[str, Any]) -> Dict[str, Any]:
    st.sidebar.markdown("## Controles")
    mode = st.sidebar.radio("Fonte da carteira", ["Demonstração offline", "Carteira local", "Upload JSON"], index=0)
    st.sidebar.caption("A demonstração offline não chama APIs e serve para explorar o painel.")
    if mode == "Carteira local":
        default_path = str(DEFAULT_CLIENTS_PATH if DEFAULT_CLIENTS_PATH.exists() else EXAMPLE_CLIENTS_PATH)
        clients_path = st.sidebar.text_input("Caminho do JSON de clientes", value=default_path)
    else:
        clients_path = str(EXAMPLE_CLIENTS_PATH)
    uploaded = st.sidebar.file_uploader("Upload da carteira JSON", type=["json"], disabled=mode != "Upload JSON")
    st.sidebar.markdown("## Credenciais de APIs")
    st.sidebar.caption("As chaves são mantidas somente na sessão do processo e não são gravadas no config.json.")
    st.sidebar.text_input("OpenWeather API key", type="password", key="openweather_key")
    st.sidebar.text_input("brapi.dev token", type="password", key="brapi_token")
    st.sidebar.text_input("AwesomeAPI key", type="password", key="awesome_key")
    st.sidebar.button("Aplicar credenciais", on_click=apply_credentials, width="stretch")
    if st.session_state.get("credentials_applied"):
        st.sidebar.success("Credenciais aplicadas à sessão.")
    st.sidebar.divider()
    refresh = st.sidebar.button("Atualizar dados agora", type="primary", width="stretch")
    st.sidebar.caption(f"Cache configurado: {config['runtime']['cache_ttl_hours']} horas")
    return {"mode": mode, "clients_path": clients_path, "uploaded": uploaded, "refresh": refresh}


def has_live_credentials() -> bool:
    return any(os.getenv(name, "").strip() for name in ("OPENWEATHER_API_KEY", "BRAPI_TOKEN", "AWESOMEAPI_KEY"))


def interactive_diagnostic(config: Dict[str, Any], pipeline: AgroPredictPipeline, *, offline_mode: bool) -> None:
    st.sidebar.markdown("## Novo diagnóstico")
    with st.sidebar.form("interactive_diagnostic_form", clear_on_submit=False):
        st.text_input("ID do cliente", value="diagnostico-001", key="form_client_id")
        st.text_input("Nome do cliente", value="", key="form_name")
        st.text_input("Município", value="", key="form_city")
        st.text_input("UF", value="MT", max_chars=2, key="form_state")
        st.selectbox("Perfil", options=list(config["profiles"]), format_func=lambda value: config["profiles"][value]["label"], key="form_profile")
        st.selectbox("Cultura", options=list(config["cultures"]), format_func=lambda value: config["cultures"][value]["label"], key="form_culture")
        products = config["cultures"][st.session_state.get("form_culture", "graos")].get("products", [])
        st.selectbox("Produto", options=[""] + products, key="form_product")
        st.selectbox("Tipo de máquina atual", ["tractor", "combine_harvester", "colheitadeira"], key="form_machine_type")
        st.number_input("Área (ha)", min_value=0.0, value=0.0, step=10.0, key="form_area")
        st.number_input("Latitude", value=0.0, format="%.5f", key="form_latitude")
        st.number_input("Longitude", value=0.0, format="%.5f", key="form_longitude")
        st.number_input("Horas da máquina", min_value=0.0, value=0.0, step=100.0, key="form_machine_hours")
        st.number_input("Horas de motor", min_value=0.0, value=0.0, step=100.0, key="form_engine_hours")
        st.number_input("Horas de trilha", min_value=0.0, value=0.0, step=100.0, key="form_threshing_hours")
        st.number_input("Potência do trator (cv)", min_value=0.0, value=0.0, step=10.0, key="form_tractor_hp")
        st.number_input("Dias até plantio", min_value=0, value=0, step=1, key="form_days_planting")
        st.number_input("Dias até colheita", min_value=0, value=0, step=1, key="form_days_harvest")
        st.number_input("Preço do equipamento (R$)", min_value=0.0, value=0.0, step=10000.0, key="form_equipment_price")
        st.number_input("Economia anual estimada (R$)", min_value=0.0, value=0.0, step=10000.0, key="form_annual_savings")
        st.number_input("Cotação por unidade de barter (R$)", min_value=0.0, value=0.0, step=1.0, key="form_market_price")
        submitted = st.form_submit_button("Gerar diagnóstico", width="stretch")
    if submitted:
        try:
            client = build_custom_client(config)
            if not client.name or not client.city or len(client.state) != 2:
                raise ValueError("Informe nome, município e uma UF de dois caracteres.")
            state = DashboardState(contexts=[build_offline_context(config, client)], errors=[]) if offline_mode else evaluate_clients(pipeline, [client])
            if state.contexts:
                st.session_state["interactive_contexts"] = state.contexts
                st.session_state["interactive_errors"] = state.errors
                st.session_state["selected_client_id"] = client.client_id
                st.success("Diagnóstico gerado. Abra a aba Detalhe ou Relatório.")
            else:
                st.error("Não foi possível gerar o diagnóstico.")
                for error in state.errors:
                    st.error(error["error"])
        except Exception as exc:
            st.error(f"Erro no diagnóstico: {exc}")
    if st.sidebar.button("Limpar diagnóstico interativo", width="stretch"):
        st.session_state.pop("interactive_contexts", None)
        st.session_state.pop("interactive_errors", None)
        st.rerun()


def load_state(config: Dict[str, Any], controls: Dict[str, Any], pipeline: AgroPredictPipeline, state_key: str) -> DashboardState:
    if controls["mode"] == "Demonstração offline":
        return DashboardState(contexts=[build_sample_context_data(config)], errors=[])
    if controls["mode"] == "Upload JSON":
        uploaded = controls["uploaded"]
        if uploaded is None:
            return DashboardState(contexts=[], errors=[])
        clients = parse_clients_payload(uploaded.getvalue())
        return evaluate_clients(pipeline, clients)
    clients_path = Path(controls["clients_path"])
    if not clients_path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {clients_path}")
    return evaluate_clients(pipeline, load_clients(clients_path))


def main() -> None:
    load_streamlit_secrets_into_environment()
    config_path = str(DEFAULT_CONFIG_PATH)
    config_mtime_ns = DEFAULT_CONFIG_PATH.stat().st_mtime_ns
    config = get_config(config_path, config_mtime_ns)
    pipeline = get_pipeline(config_path, str(DEFAULT_CACHE_PATH), config_mtime_ns)
    controls = sidebar_controls(config)
    offline_mode = controls["mode"] == "Demonstração offline" or not has_live_credentials()
    interactive_diagnostic(config, pipeline, offline_mode=offline_mode)

    source_key = controls["mode"] + "|" + controls["clients_path"]
    if controls["uploaded"] is not None:
        source_key += f"|{controls['uploaded'].name}|{controls['uploaded'].size}"
    if controls["refresh"]:
        st.session_state.pop("dashboard_state", None)
        st.session_state.pop("dashboard_state_key", None)
    if st.session_state.get("dashboard_state_key") != source_key:
        try:
            with st.spinner("Consultando fontes e calculando oportunidades..."):
                state = load_state(config, controls, pipeline, source_key)
            st.session_state["dashboard_state"] = state
            st.session_state["dashboard_state_key"] = source_key
            st.session_state["last_update"] = pd.Timestamp.now(tz="UTC").strftime("%d/%m/%Y %H:%M UTC")
        except Exception as exc:
            st.session_state["dashboard_state"] = DashboardState(contexts=[], errors=[{"pipeline": str(exc)}])
            st.session_state["dashboard_state_key"] = source_key
    state: DashboardState = st.session_state.get("dashboard_state", DashboardState([], []))
    contexts = list(state.contexts) + list(st.session_state.get("interactive_contexts", []))

    st.markdown('<div class="hero"><h1>AgroPredict Universal</h1><p>Inteligência comercial regionalizada para priorizar oportunidades, orientar a abordagem e transformar dados agrícolas em próxima ação.</p></div>', unsafe_allow_html=True)
    last_update = st.session_state.get("last_update", "ainda não executada")
    st.caption(f"Última atualização da carteira: {last_update} · Fonte atual: {controls['mode']}")
    if state.errors:
        with st.expander(f"Avisos de processamento ({len(state.errors)})", expanded=False):
            for error in state.errors:
                st.warning(f"{error.get('client_id', 'pipeline')}: {error['error']}")
    if not contexts:
        if controls["mode"] == "Upload JSON":
            st.info("Envie um arquivo JSON pela barra lateral para começar.")
        else:
            st.warning("Nenhuma oportunidade disponível para exibição.")
        return

    rows = contexts_to_rows(contexts)
    all_temperatures = sorted({row["temperatura"] for row in rows})
    all_cultures = sorted({row["cultura"] for row in rows})
    all_profiles = sorted({row["perfil"] for row in rows})
    filter_col1, filter_col2, filter_col3, filter_col4 = st.columns([1.1, 1.4, 1.4, 2.0])
    with filter_col1:
        selected_temperatures = st.multiselect("Temperatura", all_temperatures, default=all_temperatures)
    with filter_col2:
        selected_cultures = st.multiselect("Cultura", all_cultures, default=all_cultures)
    with filter_col3:
        selected_profiles = st.multiselect("Perfil", all_profiles, default=all_profiles)
    with filter_col4:
        search = st.text_input("Buscar cliente, município ou equipamento", placeholder="Ex.: Sorriso, soja, plantadeira")
    filtered = filter_contexts(contexts, temperatures=selected_temperatures, cultures=selected_cultures, profiles=selected_profiles, search=search)
    filtered_rows = contexts_to_rows(filtered)

    hot_count = sum(1 for context in filtered if context.opportunity.temperature == "quente")
    warm_count = sum(1 for context in filtered if context.opportunity.temperature == "morna")
    avg_score = sum(context.opportunity.score for context in filtered) / len(filtered) if filtered else 0
    source_ok = sum(sum(1 for result in context.sources.values() if result.status == "ok") for context in filtered)
    source_total = sum(len(context.sources) for context in filtered)
    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    kpi1.metric("Oportunidades filtradas", len(filtered))
    kpi2.metric("Quentes", hot_count, delta=f"{warm_count} mornas")
    kpi3.metric("Score médio", f"{avg_score:.1f}/100")
    kpi4.metric("Saúde das fontes", f"{source_ok}/{source_total}" if source_total else "N/D")

    tabs = st.tabs(["Painel executivo", "Carteira", "Detalhe", "Relatório"])
    with tabs[0]:
        left, right = st.columns([1.2, 1.0])
        with left:
            st.subheader("Prioridade comercial")
            if filtered_rows:
                chart_df = pd.DataFrame(filtered_rows).set_index("cliente")[["score"]].rename(columns={"score": "Score"}).sort_values("Score", ascending=False)
                st.bar_chart(chart_df, height=320, width="stretch")
            else:
                st.info("Ajuste os filtros para visualizar as prioridades.")
        with right:
            st.subheader("Distribuição de temperatura")
            distribution = Counter(context.opportunity.temperature.title() for context in filtered)
            if distribution:
                st.bar_chart(pd.DataFrame.from_dict(distribution, orient="index", columns=["Oportunidades"]), height=320, width="stretch")
            st.subheader("Saúde dos conectores")
            health = source_health(filtered)
            if not health.empty:
                st.dataframe(health, hide_index=True, width="stretch")
        st.subheader("Ranking de próxima ação")
        ranking_df = pd.DataFrame(filtered_rows)
        if not ranking_df.empty:
            st.dataframe(ranking_df[["cliente", "municipio", "cultura", "temperatura", "score", "equipamento", "next_best_action", "barter", "unidade_barter"]].sort_values("score", ascending=False), hide_index=True, width="stretch")
    with tabs[1]:
        st.subheader("Carteira de oportunidades")
        if filtered_rows:
            st.dataframe(pd.DataFrame(filtered_rows).sort_values("score", ascending=False), hide_index=True, width="stretch")
            st.download_button("Baixar relatórios filtrados em ZIP", data=report_zip(filtered), file_name="agropredict_relatorios_filtrados.zip", mime="application/zip", width="stretch")
        else:
            st.info("Nenhuma linha corresponde aos filtros atuais.")
    with tabs[2]:
        if not filtered:
            st.info("Nenhuma oportunidade filtrada.")
        else:
            options = [context.client.client_id for context in filtered]
            default_index = 0
            selected_id = st.session_state.get("selected_client_id")
            if selected_id in options:
                default_index = options.index(selected_id)
            selected_id = st.selectbox("Selecione o cliente", options, index=default_index, format_func=lambda value: next((f"{context.client.name} · {context.client.city}/{context.client.state}" for context in filtered if context.client.client_id == value), value))
            st.session_state["selected_client_id"] = selected_id
            selected = next(context for context in filtered if context.client.client_id == selected_id)
            detail_col1, detail_col2, detail_col3 = st.columns(3)
            detail_col1.metric("Temperatura", selected.opportunity.temperature.title())
            detail_col2.metric("Score", f"{selected.opportunity.score:.1f}/100")
            detail_col3.metric("Barter", f"R$ {selected.opportunity.barter.get('market_price_brl_per_unit', 0):,.2f}" if selected.opportunity.barter.get("market_price_brl_per_unit") is not None else "N/D")
            st.markdown(f"**Next Best Action:** {selected.opportunity.next_best_action}")
            st.subheader("Componentes do score")
            detail_scores = score_frame([selected]).set_index("Cliente").T
            st.dataframe(detail_scores, width="stretch")
            st.subheader("Sinais e fontes")
            for reason in selected.opportunity.reasons:
                st.markdown(f"- {reason}")
            with st.expander("Dados de fonte e erros", expanded=False):
                for name, result in selected.sources.items():
                    st.markdown(f"**{name}** — {result.status} · cache: {'sim' if result.from_cache else 'não'}")
                    if result.error:
                        st.caption(result.error)
    with tabs[3]:
        if not filtered:
            st.info("Nenhuma oportunidade filtrada.")
        else:
            options = [context.client.client_id for context in filtered]
            report_id = st.selectbox("Cliente do relatório", options, key="report_client_select", format_func=lambda value: next((f"{context.client.name} · {context.client.city}/{context.client.state}" for context in filtered if context.client.client_id == value), value))
            report_context = next(context for context in filtered if context.client.client_id == report_id)
            markdown = render_report(report_context)
            st.download_button("Baixar Markdown", data=markdown.encode("utf-8"), file_name=f"relatorio_{report_id}.md", mime="text/markdown", width="stretch")
            st.markdown(markdown)


if __name__ == "__main__":
    main()
