"""Decision logic of the retrain trigger (pure functions: easy to test) + GitHub call.

Guardrails, in this order:
  1. only FIRING alerts whose name is in the allow-list (TRIGGER_ALERTS) can trigger;
  2. COOLDOWN: at most one retraining every COOLDOWN_SECONDS (an alert that stays firing
     is sent again by Alertmanager: it must not start a retraining each time);
  3. DRY_RUN: decide and log, but call nothing (to test the chain safely).
The workflow itself adds the other guardrails: enough labelled data, quality gate, smoke test.
"""
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field


@dataclass
class Config:
    repository: str = ""
    token: str = ""
    workflow: str = "continuous-training.yml"
    ref: str = "main"
    trigger_alerts: tuple = ("IrisDataDrift", "IrisLowAccuracy")
    cooldown_seconds: float = 1800
    dry_run: bool = True
    inputs: dict = field(default_factory=lambda: {"model": "logreg"})

    @classmethod
    def from_env(cls):
        alerts = os.getenv("TRIGGER_ALERTS", "IrisDataDrift,IrisLowAccuracy")
        return cls(
            repository=os.getenv("GITHUB_REPOSITORY", ""),
            token=os.getenv("GITHUB_TOKEN", ""),
            workflow=os.getenv("WORKFLOW_FILE", "continuous-training.yml"),
            ref=os.getenv("GIT_REF", "main"),
            trigger_alerts=tuple(name.strip() for name in alerts.split(",") if name.strip()),
            cooldown_seconds=float(os.getenv("COOLDOWN_SECONDS", "1800")),
            dry_run=os.getenv("DRY_RUN", "true").lower() != "false",
        )


def decide(payload, now, last_trigger, config):
    """Return {"action": ignore|cooldown|dry_run|trigger, "reason": ..., "alerts": [...]}."""
    alerts = payload.get("alerts", []) if isinstance(payload, dict) else []
    firing = sorted({alert.get("labels", {}).get("alertname", "")
                     for alert in alerts
                     if alert.get("status") == "firing"
                     and alert.get("labels", {}).get("alertname") in config.trigger_alerts})
    received = sorted({f"{a.get('labels', {}).get('alertname', '?')}:{a.get('status', '?')}" for a in alerts})
    if not firing:
        return {"action": "ignore", "reason": "no firing alert from the allow-list", "alerts": received}
    if last_trigger is not None and now - last_trigger < config.cooldown_seconds:
        remaining = int(config.cooldown_seconds - (now - last_trigger))
        return {"action": "cooldown", "reason": f"last retraining too recent ({remaining} s left)", "alerts": firing}
    if config.dry_run:
        return {"action": "dry_run", "reason": "DRY_RUN=true: the workflow is NOT started", "alerts": firing}
    return {"action": "trigger", "reason": "alert:" + ",".join(firing), "alerts": firing}


def dispatch_workflow(config, reason):
    """Start the GitHub Actions workflow (workflow_dispatch). Return (ok, detail)."""
    url = f"https://api.github.com/repos/{config.repository}/actions/workflows/{config.workflow}/dispatches"
    body = {"ref": config.ref, "inputs": {**config.inputs, "reason": reason}, "return_run_details": True}
    request = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {config.token}",
        "X-GitHub-Api-Version": "2026-03-10",
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            text = response.read().decode() or "{}"
            details = json.loads(text) if response.status == 200 else {}
            return True, details.get("html_url", f"HTTP {response.status}")
    except urllib.error.HTTPError as error:
        return False, f"HTTP {error.code}: {error.read().decode()[:200]}"
    except (urllib.error.URLError, TimeoutError) as error:
        return False, f"{type(error).__name__}: {error}"
