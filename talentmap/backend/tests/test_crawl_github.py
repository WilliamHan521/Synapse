from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_trigger_github_crawl_sync():
    with patch("api.crawl_github._process_github_crawl", new_callable=AsyncMock) as mock_process:
        mock_process.return_value = ([], 0, 0)
        response = client.post("/api/crawl/github", json={
            "query": "machine learning",
            "search_mode": "topic",
            "max_people": 5,
        })
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    assert data["people_found"] == 0
    assert data["dedup_count"] == 0


def test_trigger_github_crawl_async():
    with patch("api.crawl_github._process_github_crawl") as mock_process:
        mock_process.return_value = None
        response = client.post("/api/crawl/github", json={
            "query": "machine learning",
            "search_mode": "topic",
            "max_people": 5,
            "sync": False,
        })
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "running"


def test_trigger_github_crawl_invalid_mode():
    response = client.post("/api/crawl/github", json={
        "query": "machine learning",
        "search_mode": "invalid_mode",
        "max_people": 5,
    })
    assert response.status_code == 422
