# backend/app.py
# Run: uvicorn backend.app:app --reload --port 8000
import asyncio
import json
import os
from datetime import datetime
from typing import List, Dict, Any

import numpy as np
import pandas as pd
import joblib
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

# ---------- Config ----------
MODEL_PATH = os.getenv("MODEL_PATH", "./churn_model.joblib")
SCALER_PATH = os.getenv("SCALER_PATH", "./scaler.joblib")
STREAM_RATE_HZ = float(os.getenv("STREAM_RATE_HZ", "4"))   # ~4 events/sec
CITY_OPTS = ["Mumbai","Delhi","Bangalore","Chennai","Hyderabad"]
TIER_OPTS = ["Bronze","Silver","Gold"]

# feature columns must match training's one-hot layout
FEATURE_COLUMNS = [
    'signup_days_ago','total_orders','avg_order_value','days_since_last_order',
    'coupon_usage_rate','app_opens_last_30d','complaints_last_90d',
    'city_Chennai','city_Delhi','city_Hyderabad','city_Mumbai','tier_Gold','tier_Silver'
]

# ---------- App ----------
app = FastAPI(title="Real-time Churn Scoring API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # lock down in prod
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- Load model & scaler ----------
model = joblib.load(MODEL_PATH)
scaler = joblib.load(SCALER_PATH)

# ---------- Streaming state ----------
clients: List[WebSocket] = []
last_predictions: List[Dict[str, Any]] = []
MAX_BUFFER = 500  # keep last 500 predictions
ema_churn = None  # exponential moving average of churn prob
EMA_ALPHA = 0.05

summary_kpis = {
    "total_events": 0,
    "high_risk_count": 0,
    "threshold": 0.5,
    "last_update_utc": None,
}

# ---------- Helpers ----------
def encode_features(rec: Dict[str, Any]) -> np.ndarray:
    """Map raw event dict to model feature vector."""
    row = [
        rec["signup_days_ago"],
        rec["total_orders"],
        rec["avg_order_value"],
        rec["days_since_last_order"],
        rec["coupon_usage_rate"],
        rec["app_opens_last_30d"],
        rec["complaints_last_90d"],
        1 if rec["city"] == "Chennai" else 0,
        1 if rec["city"] == "Delhi" else 0,
        1 if rec["city"] == "Hyderabad" else 0,
        1 if rec["city"] == "Mumbai" else 0,
        1 if rec["tier"] == "Gold" else 0,
        1 if rec["tier"] == "Silver" else 0,
    ]
    X = np.array(row, dtype=float).reshape(1, -1)
    Xs = scaler.transform(pd.DataFrame(X, columns=FEATURE_COLUMNS))
    return Xs

def coupon_for(p: float) -> str:
    if p > 0.8: return "50% OFF - Winback"
    if p > 0.6: return "30% OFF - Re-engage"
    if p > 0.4: return "10% OFF - Stay Active"
    return "No coupon"

async def broadcast(payload: Dict[str, Any]):
    """Send JSON to all connected WebSocket clients; drop dead clients."""
    dead = []
    for ws in clients:
        try:
            await ws.send_text(json.dumps(payload))
        except Exception:
            dead.append(ws)
    for d in dead:
        try:
            clients.remove(d)
        except ValueError:
            pass

def simulate_event() -> Dict[str, Any]:
    """Simulated live event (swap with Kafka consumer message.value() dict)."""
    return {
        "event_time": datetime.utcnow().isoformat(),
        "user_id": f"U{np.random.randint(100000,999999)}",
        "signup_days_ago": int(np.random.randint(5, 800)),
        "total_orders": int(np.random.poisson(6)),
        "avg_order_value": float(np.random.uniform(200, 1000)),
        "days_since_last_order": int(np.random.randint(1, 120)),
        "coupon_usage_rate": float(np.random.beta(2, 5)),
        "app_opens_last_30d": int(np.random.poisson(15)),
        "complaints_last_90d": int(np.random.poisson(0.3)),
        "city": np.random.choice(CITY_OPTS),
        "tier": np.random.choice(TIER_OPTS, p=[0.6,0.3,0.1]),
    }

# ---------- Background consumer ----------
async def consumer_loop():
    global ema_churn
    interval = 1.0 / STREAM_RATE_HZ
    while True:
        await asyncio.sleep(interval)

        # In production, pull from Kafka here instead of simulate_event()
        rec = simulate_event()

        # score
        Xs = encode_features(rec)
        p = float(model.predict_proba(Xs)[:,1][0])
        rec["churn_probability"] = p
        rec["coupon_offer"] = coupon_for(p)

        # update state
        summary_kpis["total_events"] += 1
        summary_kpis["high_risk_count"] += 1 if p >= summary_kpis["threshold"] else 0
        summary_kpis["last_update_utc"] = datetime.utcnow().isoformat()
        ema_churn = p if ema_churn is None else (EMA_ALPHA * p + (1-EMA_ALPHA) * ema_churn)

        last_predictions.append(rec)
        if len(last_predictions) > MAX_BUFFER:
            del last_predictions[: len(last_predictions) - MAX_BUFFER]

        # broadcast single event + summary
        await broadcast({
            "type": "prediction",
            "data": rec,
            "summary": {
                "ema_churn": ema_churn,
                "total_events": summary_kpis["total_events"],
                "high_risk": summary_kpis["high_risk_count"],
                "threshold": summary_kpis["threshold"],
                "last_update_utc": summary_kpis["last_update_utc"],
            }
        })

# ---------- Startup ----------
@app.on_event("startup")
async def on_start():
    asyncio.create_task(consumer_loop())

# ---------- WebSocket ----------
@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await websocket.accept()
    clients.append(websocket)
    try:
        # on connect: send a snapshot
        await websocket.send_text(json.dumps({
            "type": "snapshot",
            "recent": last_predictions[-50:],
            "summary": {
                "ema_churn": ema_churn,
                "total_events": summary_kpis["total_events"],
                "high_risk": summary_kpis["high_risk_count"],
                "threshold": summary_kpis["threshold"],
                "last_update_utc": summary_kpis["last_update_utc"],
            }
        }))
        while True:
            # optional: receive commands from client (e.g., change threshold)
            msg = await websocket.receive_text()
            try:
                cmd = json.loads(msg)
                if cmd.get("type") == "set_threshold":
                    thr = float(cmd.get("value", 0.5))
                    summary_kpis["threshold"] = max(0.0, min(1.0, thr))
            except Exception:
                pass
    except WebSocketDisconnect:
        try:
            clients.remove(websocket)
        except ValueError:
            pass

# ---------- REST fallback ----------
@app.get("/snapshot")
def snapshot(limit: int = 100):
    recent = last_predictions[-limit:]
    return {
        "recent": recent,
        "summary": {
            "ema_churn": ema_churn,
            "total_events": summary_kpis["total_events"],
            "high_risk": summary_kpis["high_risk_count"],
            "threshold": summary_kpis["threshold"],
            "last_update_utc": summary_kpis["last_update_utc"],
        }
    }
