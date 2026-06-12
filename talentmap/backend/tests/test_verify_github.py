import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_verify_returns_running():
    resp = client.post("/api/github/verify", json={
        "sub_category": "分布式训练框架与并行策略",
        "max_people": 3,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "running"
    assert "开始验证" in data["message"]


def test_verify_without_sub_category_returns_422():
    resp = client.post("/api/github/verify", json={})
    assert resp.status_code == 422
