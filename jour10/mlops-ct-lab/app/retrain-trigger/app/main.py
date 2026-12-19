"""Retrain trigger: receives the notifications of Alertmanager (webhook) and, when the
guardrails allow it, starts the "continuous-training" workflow on GitHub Actions.

Endpoints:
    POST /alertmanager   webhook called by Alertmanager
    GET  /history        last decisions
    GET  /health  /metrics
"""
import time
from collections import deque

from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest

from app.trigger import Config, decide, dispatch_workflow

config = Config.from_env()
state = {"last_trigger": None, "history": deque(maxlen=20)}

DECISIONS = Counter("iris_retrain_decisions_total", "Decisions taken for the received alerts", ["action"])
LAST_TRIGGER = Gauge("iris_retrain_last_trigger_timestamp_seconds", "Unix time of the last started retraining")
DRY_RUN = Gauge("iris_retrain_dry_run", "1 if the trigger only simulates (DRY_RUN=true)")
DRY_RUN.set(int(config.dry_run))


def handle(payload, now=None, dispatch=dispatch_workflow):
    now = time.time() if now is None else now
    decision = decide(payload, now, state["last_trigger"], config)
    if decision["action"] == "trigger":
        ok, detail = dispatch(config, decision["reason"])
        decision["action"] = "triggered" if ok else "error"
        decision["detail"] = detail
        if ok:
            state["last_trigger"] = now
            LAST_TRIGGER.set(now)
    DECISIONS.labels(decision["action"]).inc()
    decision["time"] = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(now))
    state["history"].appendleft(decision)
    print(f"[trigger] {decision}", flush=True)
    return decision


app = FastAPI(title="Iris retrain trigger", version="1.0.0")


@app.post("/alertmanager")
async def alertmanager(request: Request):
    return handle(await request.json())


@app.get("/history")
def history():
    return {"dry_run": config.dry_run, "cooldown_seconds": config.cooldown_seconds,
            "trigger_alerts": list(config.trigger_alerts), "decisions": list(state["history"])}


@app.get("/health")
def health():
    return {"status": "ok", "repository": config.repository, "workflow": config.workflow,
            "dry_run": config.dry_run, "token_configured": bool(config.token)}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
