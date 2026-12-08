from datetime import datetime, timezone
from decimal import Decimal

from app.tests.conftest import extract_email_token


def register_user(client, name: str, email: str) -> dict:
    response = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": "SecurePass1234"},
    )
    assert response.status_code == 201, response.text
    return response.json()["user"]


def login(client, email: str) -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePass1234", "remember_me": True},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_registration_login_refresh_and_logout(client, email_outbox, database) -> None:
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "name": "  Test   User ",
            "email": "Person@Example.com",
            "password": "SecurePass1234",
        },
    )
    assert registration.status_code == 201
    assert registration.json()["message"] == "Account created. You can sign in now."
    assert registration.json()["user"].get("email_verified") is None
    assert "email_verified" not in database.users.find_one({"email": "person@example.com"})
    assert email_outbox == []
    assert client.post("/api/v1/auth/verify-email", json={"token": "x" * 24}).status_code == 404
    assert client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "person@example.com"},
    ).status_code == 404

    authenticated = login(client, "person@example.com")
    access_token = authenticated["access_token"]
    assert client.get(
        "/api/v1/users/me", headers={"Authorization": f"Bearer {access_token}"}
    ).json()["email"] == "person@example.com"

    refresh = client.post("/api/v1/auth/refresh")
    assert refresh.status_code == 200
    rotated_access_token = refresh.json()["access_token"]
    assert rotated_access_token
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {rotated_access_token}"},
    ).status_code == 401


def test_legacy_unverified_account_can_login_and_refresh(client, database) -> None:
    email = "legacy-unverified@example.com"
    register_user(client, "Legacy User", email)
    database.users.update_one({"email": email}, {"$set": {"email_verified": False}})

    authenticated = login(client, email)
    assert authenticated["user"].get("email_verified") is None
    assert client.post("/api/v1/auth/refresh").status_code == 200


def test_password_reset_email_still_works(client, email_outbox) -> None:
    email = "password-reset@example.com"
    register_user(client, "Password Reset User", email)

    forgot = client.post("/api/v1/auth/forgot-password", json={"email": email})
    assert forgot.status_code == 200
    assert len(email_outbox) == 1

    token = extract_email_token(email_outbox[-1])
    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "NewSecurePass5678"},
    )
    assert reset.status_code == 200
    assert client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePass1234"},
    ).status_code == 401
    assert client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "NewSecurePass5678"},
    ).status_code == 200


def test_refresh_accepts_naive_mongodb_expiration_datetime(client, database, monkeypatch) -> None:
    from app.routes import auth as auth_routes

    register_user(client, "Timezone User", "timezone@example.com")
    login(client, "timezone@example.com")
    original_find_one = database.refresh_tokens.find_one

    def find_one_with_naive_expiration(*args, **kwargs):
        session = original_find_one(*args, **kwargs)
        if session is not None:
            session["expires_at"] = session["expires_at"].replace(tzinfo=None)
        return session

    monkeypatch.setattr(auth_routes, "_utcnow", lambda: datetime.now(timezone.utc))
    monkeypatch.setattr(database.refresh_tokens, "find_one", find_one_with_naive_expiration)

    response = client.post("/api/v1/auth/refresh")

    assert response.status_code == 200, response.text
    assert response.json()["access_token"]


def test_user_finance_crud_summary_and_isolation(client) -> None:
    register_user(client, "Account One", "one@example.com")
    first = login(client, "one@example.com")
    first_auth = {"Authorization": f"Bearer {first['access_token']}"}

    income = client.post(
        "/api/v1/transactions",
        headers=first_auth,
        json={
            "kind": "income",
            "amount": "5000.00",
            "currency": "SGD",
            "description": "Monthly salary",
            "category": "Salary",
        },
    )
    expense = client.post(
        "/api/v1/transactions",
        headers=first_auth,
        json={
            "kind": "expense",
            "amount": "125.25",
            "currency": "SGD",
            "description": "Groceries",
            "category": "Food",
            "payment_method": "debit_card",
        },
    )
    assert income.status_code == 201, income.text
    assert expense.status_code == 201, expense.text

    summary = client.get("/api/v1/dashboard/summary", headers=first_auth).json()
    assert Decimal(summary["monthly_income"]) == Decimal("5000.00")
    assert Decimal(summary["monthly_expenses"]) == Decimal("125.25")
    assert Decimal(summary["net_savings"]) == Decimal("4874.75")
    assert summary["category_spending"] == [{"category": "Food", "amount": "125.25"}]
    assert len(summary["monthly_history"]) == 7
    assert summary["monthly_history"][-1]["month"] == datetime.now(timezone.utc).strftime("%Y-%m")
    assert Decimal(summary["monthly_history"][-1]["income"]) == Decimal("5000.00")
    assert Decimal(summary["monthly_history"][-1]["expense"]) == Decimal("125.25")

    transaction_id = expense.json()["id"]
    edited = client.patch(
        f"/api/v1/transactions/{transaction_id}",
        headers=first_auth,
        json={"amount": "75.25", "description": "Groceries updated"},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["amount"] == "75.25"

    register_user(client, "Account Two", "two@example.com")
    second = login(client, "two@example.com")
    second_auth = {"Authorization": f"Bearer {second['access_token']}"}
    assert client.get("/api/v1/transactions", headers=second_auth).json()["total"] == 0
    assert client.patch(
        f"/api/v1/transactions/{transaction_id}",
        headers=second_auth,
        json={"amount": "1.00"},
    ).status_code == 404

    assert client.delete(
        f"/api/v1/transactions/{transaction_id}", headers=first_auth
    ).status_code == 204
    summary = client.get("/api/v1/dashboard/summary", headers=first_auth).json()
    assert Decimal(summary["monthly_expenses"]) == Decimal("0")


def test_budget_goal_trip_persistence_and_trip_expense_source(client) -> None:
    register_user(client, "Travel User", "travel@example.com")
    auth = {"Authorization": f"Bearer {login(client, 'travel@example.com')['access_token']}"}

    budget = client.post(
        "/api/v1/budgets",
        headers=auth,
        json={"name": "Food budget", "month": "2026-12", "limit_amount": "400.00", "category": "Food"},
    )
    assert budget.status_code == 201, budget.text

    goal = client.post(
        "/api/v1/savings-goals",
        headers=auth,
        json={"name": "Japan trip savings", "target_amount": "1000.00", "currency": "SGD"},
    )
    assert goal.status_code == 201, goal.text
    contribution = client.post(
        f"/api/v1/savings-goals/{goal.json()['id']}/contributions",
        headers=auth,
        json={"amount": "125.50", "note": "Monthly contribution"},
    )
    assert contribution.status_code == 201
    assert Decimal(
        client.get("/api/v1/savings-goals", headers=auth).json()[0]["saved_amount"]
    ) == Decimal("125.50")

    trip = client.post(
        "/api/v1/trips",
        headers=auth,
        json={
            "name": "Kyoto visit",
            "destination": "Kyoto, Japan",
            "departure_location": "Singapore",
            "start_date": "2027-02-01",
            "end_date": "2027-02-06",
            "travelers": 2,
            "planned_budget": "1800.00",
            "currency": "SGD",
        },
    )
    assert trip.status_code == 201, trip.text
    trip_id = trip.json()["id"]
    expense = client.post(
        f"/api/v1/trips/{trip_id}/expenses",
        headers=auth,
        json={
            "kind": "expense",
            "amount": "200.00",
            "currency": "SGD",
            "description": "Rail pass",
            "category": "Travel",
        },
    )
    assert expense.status_code == 201, expense.text
    assert expense.json()["trip_id"] == trip_id
    trip_after = client.get(f"/api/v1/trips/{trip_id}", headers=auth).json()
    assert trip_after["spent_base_amount"] == "200.00"
    assert trip_after["remaining_base_amount"] == "1600.00"
    assert client.get("/api/v1/transactions", headers=auth).json()["total"] == 1


def test_ai_planner_reports_missing_provider_configuration(client, monkeypatch) -> None:
    from app.config.settings import get_settings

    register_user(client, "AI User", "ai@example.com")
    auth = {"Authorization": f"Bearer {login(client, 'ai@example.com')['access_token']}"}
    monkeypatch.setattr(get_settings(), "gemini_api_key", "")

    response = client.post(
        "/api/v1/ai/travel-plan",
        headers=auth,
        json={
            "departure_location": "Singapore",
            "destination": "Kyoto",
            "start_date": "2027-02-01",
            "end_date": "2027-02-04",
            "travelers": 2,
            "budget": "1200.00",
            "currency": "SGD",
        },
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Gemini is not configured. Set GEMINI_API_KEY on the backend."


def test_reports_exports_and_user_settings(client) -> None:
    register_user(client, "Report User", "reports@example.com")
    auth = {"Authorization": f"Bearer {login(client, 'reports@example.com')['access_token']}"}
    year = datetime.now(timezone.utc).year
    transaction = client.post(
        "/api/v1/transactions",
        headers=auth,
        json={
            "kind": "expense",
            "amount": "19.95",
            "currency": "SGD",
            "description": "=HYPERLINK(\"https://example.invalid\")",
            "category": "Food",
        },
    )
    assert transaction.status_code == 201, transaction.text

    report = client.get(f"/api/v1/reports/summary?year={year}", headers=auth)
    csv_report = client.get(f"/api/v1/reports/transactions.csv?year={year}", headers=auth)
    pdf_report = client.get(f"/api/v1/reports/summary.pdf?year={year}", headers=auth)
    assert report.status_code == 200
    assert Decimal(report.json()["category_spending"][0]["amount"]) == Decimal("19.95")
    assert csv_report.status_code == 200
    assert "'=HYPERLINK" in csv_report.text
    assert pdf_report.status_code == 200
    assert pdf_report.content.startswith(b"%PDF")

    update = client.patch(
        "/api/v1/users/me/settings",
        headers=auth,
        json={"preferred_currency": "USD", "theme": "dark"},
    )
    assert update.status_code == 200
    assert update.json()["preferred_currency"] == "USD"
    assert update.json()["theme"] == "dark"
