"""Guardrails of the retrain trigger.  Run from app/retrain-trigger:  python -m pytest -q"""
import pytest

from app import main
from app.trigger import Config, decide


def alert(name, status="firing"):
    return {"status": status, "labels": {"alertname": name}}


def payload(*alerts):
    return {"version": "4", "status": "firing", "alerts": list(alerts)}


LIVE = Config(repository="me/repo", token="t", cooldown_seconds=1800, dry_run=False)


def test_ignores_alerts_outside_the_allow_list():
    assert decide(payload(alert("IrisHighLatency")), 1000, None, LIVE)["action"] == "ignore"


def test_ignores_resolved_alerts():
    assert decide(payload(alert("IrisDataDrift", "resolved")), 1000, None, LIVE)["action"] == "ignore"


def test_triggers_on_drift():
    decision = decide(payload(alert("IrisDataDrift"), alert("IrisHighLatency")), 1000, None, LIVE)
    assert decision == {"action": "trigger", "reason": "alert:IrisDataDrift", "alerts": ["IrisDataDrift"]}


def test_cooldown_blocks_a_second_trigger():
    assert decide(payload(alert("IrisLowAccuracy")), 1000 + 600, 1000, LIVE)["action"] == "cooldown"
    assert decide(payload(alert("IrisLowAccuracy")), 1000 + 1801, 1000, LIVE)["action"] == "trigger"


def test_dry_run_never_triggers():
    dry = Config(repository="me/repo", token="t", dry_run=True)
    assert decide(payload(alert("IrisDataDrift")), 1000, None, dry)["action"] == "dry_run"


@pytest.fixture()
def live_service(monkeypatch):
    monkeypatch.setattr(main, "config", LIVE)
    monkeypatch.setattr(main, "state", {"last_trigger": None, "history": main.deque(maxlen=20)})


def test_handle_calls_github_once_then_cooldown(live_service):
    calls = []

    def fake_dispatch(config, reason):
        calls.append(reason)
        return True, "https://github.com/me/repo/actions/runs/1"

    first = main.handle(payload(alert("IrisDataDrift")), now=1000, dispatch=fake_dispatch)
    second = main.handle(payload(alert("IrisDataDrift")), now=1300, dispatch=fake_dispatch)
    assert first["action"] == "triggered" and second["action"] == "cooldown"
    assert calls == ["alert:IrisDataDrift"]


def test_failed_call_does_not_start_the_cooldown(live_service):
    main.handle(payload(alert("IrisDataDrift")), now=1000, dispatch=lambda c, r: (False, "HTTP 401"))
    assert main.state["last_trigger"] is None
    retry = main.handle(payload(alert("IrisDataDrift")), now=1060, dispatch=lambda c, r: (True, "ok"))
    assert retry["action"] == "triggered"
