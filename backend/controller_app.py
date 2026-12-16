"""Optional independent lightweight Railway controller service.

Deploy this tiny FastAPI service separately on Railway (using its own service)
so the admin can restart/redeploy the main backend service even after stopping it.
PostgreSQL service IDs are explicitly blocked.
"""

from __future__ import annotations

import hmac
import json
import os
import urllib.request

from fastapi import FastAPI, Header, HTTPException, status

app = FastAPI(title="College Portal Independent Server Controller", version="1.0.0")
RAILWAY_GRAPHQL_URL = "https://backboard.railway.com/graphql/v2"


def _verify_secret(secret_header: str | None) -> None:
    expected = os.getenv("SERVER_CONTROLLER_SECRET", "").strip()
    if not expected or not secret_header or not hmac.compare_digest(secret_header, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized controller request.",
        )


@app.get("/health")
def controller_health():
    return {"status": "ok", "service": "independent-server-controller"}


@app.post("/controller/start")
def start_target_service(x_controller_secret: str | None = Header(default=None)):
    _verify_secret(x_controller_secret)
    token = os.getenv("RAILWAY_API_TOKEN", "").strip()
    env_id = os.getenv("RAILWAY_ENVIRONMENT_ID", "").strip()
    svc_id = os.getenv("RAILWAY_SERVICE_ID", "").strip()
    pg_id = os.getenv("RAILWAY_POSTGRES_SERVICE_ID", "").strip()

    if not (token and env_id and svc_id):
        raise HTTPException(status_code=503, detail="Railway controller env vars are incomplete.")
    if pg_id and svc_id == pg_id:
        raise HTTPException(status_code=400, detail="Refusing to control PostgreSQL service ID.")

    query = """
    mutation RedeployBackend($environmentId: String!, $serviceId: String!) {
      serviceInstanceRedeploy(environmentId: $environmentId, serviceId: $serviceId)
    }
    """
    req = urllib.request.Request(
        RAILWAY_GRAPHQL_URL,
        data=json.dumps({"query": query, "variables": {"environmentId": env_id, "serviceId": svc_id}}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("errors"):
        raise HTTPException(status_code=502, detail=data["errors"][0].get("message", "Railway API error"))
    return {"ok": True, "message": "Backend service redeploy/start triggered independently via Railway API."}
