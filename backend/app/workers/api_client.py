"""Thin authenticated client workers use to reach the API ingest endpoints."""
from __future__ import annotations

import os

import httpx

API_BASE = os.getenv("API_BASE_URL", "http://api:8000")
API_PREFIX = os.getenv("API_V1_PREFIX", "/api/v1")
SERVICE_EMAIL = os.getenv("WORKER_SERVICE_EMAIL", "recorder@royalty.local")
SERVICE_PASSWORD = os.getenv("WORKER_SERVICE_PASSWORD", "recorder-service-pass")

_token: str | None = None


def _login(client: httpx.Client) -> str:
    resp = client.post(
        f"{API_BASE}{API_PREFIX}/auth/login",
        data={"username": SERVICE_EMAIL, "password": SERVICE_PASSWORD},
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def post_ingest(path: str, payload: dict) -> dict:
    """POST to an ingest endpoint, refreshing the token on 401."""
    global _token
    with httpx.Client(timeout=30) as client:
        if _token is None:
            _token = _login(client)
        headers = {"Authorization": f"Bearer {_token}"}
        resp = client.post(f"{API_BASE}{API_PREFIX}{path}", json=payload, headers=headers)
        if resp.status_code == 401:
            _token = _login(client)
            headers = {"Authorization": f"Bearer {_token}"}
            resp = client.post(f"{API_BASE}{API_PREFIX}{path}", json=payload, headers=headers)
        resp.raise_for_status()
        return resp.json()


def list_stations(source_type: str) -> list[dict]:
    global _token
    with httpx.Client(timeout=30) as client:
        if _token is None:
            _token = _login(client)
        headers = {"Authorization": f"Bearer {_token}"}
        resp = client.get(f"{API_BASE}{API_PREFIX}/stations", headers=headers)
        resp.raise_for_status()
        return [s for s in resp.json() if s["source_type"] == source_type and s["is_active"]]
