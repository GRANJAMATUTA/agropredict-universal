from pathlib import Path

from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]


def test_streamlit_app_renders_offline_demo():
    app = AppTest.from_file(str(ROOT / "streamlit_app.py")).run(timeout=30)
    assert not app.exception
    assert any("AgroPredict Universal" in item.value for item in app.markdown)
    assert any("Oportunidades filtradas" in metric.label for metric in app.metric)
    assert len(app.tabs) == 4
