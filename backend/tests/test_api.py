import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from jose import jwt

os.environ["DATABASE_URL"] = "sqlite:///./test_intelliflow.db"
os.environ["JWT_SECRET"] = "test-only-jwt-secret-long-enough-for-tests"
os.environ["AI_PROVIDER"] = "mock"

from app.main import app
from app.core import JWT_ALGORITHM, JWT_SECRET, SessionLocal
from app.models import User


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def auth_headers(client):
    response = client.post("/api/auth/register", json={
        "email": f"{uuid4().hex}@example.com",
        "password": "password123",
    })
    assert response.status_code == 201
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_login_requires_a_real_account_and_correct_password(client):
    registration = client.post("/api/auth/register", json={
        "email": f"{uuid4().hex}@example.com",
        "password": "correct-password",
    })
    assert registration.status_code == 201

    login = client.post("/api/auth/login", json={
        "email": registration.json()["user"]["email"],
        "password": "wrong-password",
    })
    assert login.status_code == 401

    login = client.post("/api/auth/login", json={
        "email": registration.json()["user"]["email"],
        "password": "correct-password",
    })
    assert login.status_code == 200


def test_login_missing_fields_returns_validation_details(client):
    response = client.post("/api/auth/login", json={"email": "user@example.com"})

    assert response.status_code == 422
    assert any(issue["loc"][-1] == "password" for issue in response.json()["detail"])


def test_short_login_password_is_treated_as_invalid_credentials(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "x"},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "endpoint", ["/api/dashboard/stats", "/api/dashboard/analytics"]
)
def test_dashboard_requires_valid_token(client, endpoint):
    assert client.get(endpoint).status_code == 401
    invalid_headers = {"Authorization": "Bearer invalid"}
    assert client.get(endpoint, headers=invalid_headers).status_code == 401

    expired_token = jwt.encode(
        {
            "sub": "missing-user",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )
    assert client.get(
        endpoint,
        headers={"Authorization": f"Bearer {expired_token}"},
    ).status_code == 401


def test_dashboard_endpoints_accept_token_returned_from_login(client):
    registration = client.post(
        "/api/auth/register",
        json={"email": f"{uuid4().hex}@example.com", "password": "correct-password"},
    )
    assert registration.status_code == 201

    login = client.post(
        "/api/auth/login",
        json={
            "email": registration.json()["user"]["email"],
            "password": "correct-password",
        },
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/dashboard/stats", headers=headers).status_code == 200
    analytics = client.get("/api/dashboard/analytics", headers=headers)
    assert analytics.status_code == 200
    assert "requests_by_department" in analytics.json()


def test_registration_does_not_accept_a_client_selected_role(client):
    first = client.post("/api/auth/register", json={
        "email": f"{uuid4().hex}@example.com",
        "password": "correct-password",
    })
    assert first.status_code == 201
    response = client.post("/api/auth/register", json={
        "email": f"{uuid4().hex}@example.com",
        "password": "correct-password",
        "role": "Admin",
    })
    assert response.status_code == 201
    assert response.json()["user"]["role"] == "Employee"


def test_request_workflow(client):
    headers = auth_headers(client)
    created = client.post("/api/requests", json={
        "sender": "customer@example.com",
        "subject": "Refund request",
        "message": "I am frustrated and need an urgent refund.",
    }, headers=headers)
    assert created.status_code == 201
    request_id = created.json()["id"]

    processed = client.post(f"/api/ai/process/{request_id}", headers=headers)
    assert processed.status_code == 200
    assert processed.json()["status"] == "Awaiting Approval"

    approval = client.post(f"/api/approvals/{request_id}/approve", json={
        "comments": "Reviewed",
        "draft": "Thank you for your request. Our finance team will review it.",
    }, headers=headers)
    assert approval.status_code == 200
    assert approval.json()["status"] == "Approved"


def test_create_request_rate_limit_returns_429(client):
    app.state.limiter.reset()
    headers = auth_headers(client)
    payload = {
        "sender": "customer@example.com",
        "subject": "Rate limit test",
        "message": "Testing the create request rate limit.",
    }

    try:
        responses = [
            client.post("/api/requests", json=payload, headers=headers)
            for _ in range(31)
        ]
    finally:
        app.state.limiter.reset()

    assert all(response.status_code == 201 for response in responses[:30])
    assert responses[30].status_code == 429


def test_request_processing_records_agent_executions(client):
    headers = auth_headers(client)
    created = client.post("/api/requests", json={
        "sender": "customer@example.com",
        "subject": "Technical issue",
        "message": "The server is down and customers cannot log in.",
    }, headers=headers)
    request_id = created.json()["id"]

    processed = client.post(f"/api/ai/process/{request_id}", headers=headers)
    assert processed.status_code == 200

    executions = client.get(f"/api/ai/executions/{request_id}", headers=headers)
    assert executions.status_code == 200
    items = executions.json()
    assert items
    assert {item["agent_name"] for item in items} >= {
        "Classification",
        "Sentiment Analysis",
        "Priority Assessment",
        "Department Routing",
        "Knowledge Retrieval",
        "Response Generation",
        "Supervisor",
    }


def test_txt_knowledge_upload_search_and_delete(client, tmp_path, monkeypatch):
    monkeypatch.setenv("CHROMA_PERSIST_DIRECTORY", str(tmp_path))
    monkeypatch.setenv("EMBEDDING_PROVIDER", "mock")
    monkeypatch.setenv("RAG_SIMILARITY_THRESHOLD", "-1")
    headers = auth_headers(client)
    me = client.get("/api/auth/me", headers=headers).json()
    with SessionLocal() as db:
        user = db.get(User, me["sub"])
        user.role = "Manager"
        db.commit()

    uploaded = client.post(
        "/api/knowledge/upload",
        files={"file": ("policy.txt", b"Employee leave is 20 days per year.", "text/plain")},
        headers=headers,
    )
    assert uploaded.status_code == 200
    assert uploaded.json()["ingestion_status"] == "Completed"

    searched = client.post(
        "/api/knowledge/search",
        json={"query": "employee annual leave"},
        headers=headers,
    )
    assert searched.status_code == 200
    assert searched.json()["rag_used"] is True

    deleted = client.delete(
        f"/api/knowledge/documents/{uploaded.json()['id']}",
        headers=headers,
    )
    assert deleted.status_code == 204

