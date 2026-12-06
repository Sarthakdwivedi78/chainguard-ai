from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")


def test_dashboard_report_and_invalid_input():
    app = AppTest.from_file(APP).run()
    assert not app.exception
    app.selectbox[0].select("arbitrum")
    app.button[0].click().run()
    assert not app.exception
    assert app.session_state.report["network"] == "arbitrum"
    assert app.session_state.report["mode"] == "mock"
    assert app.metric[0].value == "40 / 100"
    app.text_input[0].input("invalid")
    app.button[0].click().run()
    assert app.error
    assert "report" not in app.session_state
    assert not app.exception


def test_dashboard_evaluation_and_forced_mock(monkeypatch):
    monkeypatch.setenv("CHAINGUARD_MODE", "live")
    monkeypatch.setenv("CHAINGUARD_PROVIDER", "openai")
    app = AppTest.from_file(APP).run()
    app.button[0].click().run()
    assert app.session_state.report["provider"] == "mock"
    app.button[1].click().run()
    assert any("10 / 10" in message.value for message in app.success)
    assert not app.exception
