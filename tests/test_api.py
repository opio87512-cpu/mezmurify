from fastapi.testclient import TestClient
from app.main import app
def test_health_and_private_api_guard():
    with TestClient(app) as client:
        health=client.get("/health")
        assert health.status_code==200
        assert health.json()["status"]=="ok"
        private=client.get("/api/users/123/favorites")
        assert private.status_code==401
        assert client.get("/api/songs").status_code==200
