"""Интеграционные тесты REST API (HTTP + БД)."""
from app.models import User
from app.security import hash_password

PASSWORD = "StrongPass1"


# ---------- вспомогательные функции ----------
def register(client, email="user@test.com", name="Иван Петров"):
    r = client.post("/api/auth/register", json={"email": email, "full_name": name, "password": PASSWORD})
    assert r.status_code == 201, r.text
    return r.json()


def login_headers(client, email="user@test.com", password=PASSWORD):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def make_user(client, email="user@test.com"):
    register(client, email)
    return login_headers(client, email)


def make_admin(client):
    with client.session_factory() as db:
        db.add(User(email="admin@test.com", full_name="Админ", password_hash=hash_password(PASSWORD), role="admin"))
        db.commit()
    return login_headers(client, "admin@test.com")


def open_account(client, headers, name="Основной", deposit=None):
    r = client.post("/api/accounts", json={"name": name}, headers=headers)
    assert r.status_code == 201, r.text
    acc = r.json()
    if deposit:
        r = client.post(f"/api/accounts/{acc['id']}/deposit", json={"amount": deposit}, headers=headers)
        assert r.status_code == 200, r.text
        acc = r.json()
    return acc


# ---------- регистрация и вход ----------
def test_register_ok_and_no_password_leak(client):
    data = register(client)
    assert data["role"] == "client" and data["email"] == "user@test.com"
    assert "password" not in data and "password_hash" not in data


def test_register_duplicate_email(client):
    register(client)
    r = client.post("/api/auth/register", json={"email": "USER@test.com", "full_name": "Двойник", "password": PASSWORD})
    assert r.status_code == 409


def test_register_validation(client):
    bad = [
        {"email": "не-email", "full_name": "Иван", "password": PASSWORD},
        {"email": "a@b.com", "full_name": "Иван", "password": "short1"},
        {"email": "a@b.com", "full_name": "Иван", "password": "onlyletters"},
        {"email": "a@b.com", "full_name": "И", "password": PASSWORD},
    ]
    for payload in bad:
        assert client.post("/api/auth/register", json=payload).status_code == 422


def test_login_wrong_password_and_unknown_user(client):
    register(client)
    assert client.post("/api/auth/login", json={"email": "user@test.com", "password": "Wrong12345"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "no@test.com", "password": PASSWORD}).status_code == 401


def test_sql_injection_attempt_in_login(client):
    register(client)
    r = client.post("/api/auth/login", json={"email": "' OR 1=1 --", "password": "' OR '1'='1"})
    assert r.status_code == 401


def test_protected_routes_require_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/accounts").status_code == 401
    assert client.get("/api/accounts", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_me(client):
    h = make_user(client)
    assert client.get("/api/auth/me", headers=h).json()["email"] == "user@test.com"


# ---------- счета (CRUD) ----------
def test_account_crud(client):
    h = make_user(client)
    acc = open_account(client, h, "Основной")
    assert len(acc["number"]) == 20 and acc["balance"] == 0

    assert [a["id"] for a in client.get("/api/accounts", headers=h).json()] == [acc["id"]]
    assert client.get(f"/api/accounts/{acc['id']}", headers=h).json()["name"] == "Основной"

    r = client.patch(f"/api/accounts/{acc['id']}", json={"name": "Зарплатный"}, headers=h)
    assert r.json()["name"] == "Зарплатный"

    assert client.delete(f"/api/accounts/{acc['id']}", headers=h).status_code == 204
    assert client.get("/api/accounts", headers=h).json() == []
    assert client.get(f"/api/accounts/{acc['id']}", headers=h).status_code == 404


def test_cannot_close_account_with_money(client):
    h = make_user(client)
    acc = open_account(client, h, deposit=100)
    assert client.delete(f"/api/accounts/{acc['id']}", headers=h).status_code == 409


def test_account_limit(client):
    h = make_user(client)
    for i in range(5):
        open_account(client, h, f"Счёт {i}")
    assert client.post("/api/accounts", json={"name": "Лишний"}, headers=h).status_code == 409


def test_user_cannot_access_foreign_account(client):
    h1 = make_user(client, "a@test.com")
    h2 = make_user(client, "b@test.com")
    acc = open_account(client, h1, deposit=500)
    assert client.get(f"/api/accounts/{acc['id']}", headers=h2).status_code == 404
    assert client.post(f"/api/accounts/{acc['id']}/withdraw", json={"amount": 10}, headers=h2).status_code == 404
    assert client.delete(f"/api/accounts/{acc['id']}", headers=h2).status_code == 404


def test_xss_payload_stored_as_plain_text(client):
    h = make_user(client)
    acc = open_account(client, h, "<script>alert(1)</script>")
    assert acc["name"] == "<script>alert(1)</script>"  # экранирование выполняет фронтенд при выводе


# ---------- пополнение / снятие ----------
def test_deposit_and_withdraw(client):
    h = make_user(client)
    acc = open_account(client, h, deposit=1000.50)
    assert acc["balance"] == 1000.50
    r = client.post(f"/api/accounts/{acc['id']}/withdraw", json={"amount": 400.25}, headers=h)
    assert r.json()["balance"] == 600.25


def test_withdraw_insufficient_funds(client):
    h = make_user(client)
    acc = open_account(client, h, deposit=100)
    r = client.post(f"/api/accounts/{acc['id']}/withdraw", json={"amount": 100.01}, headers=h)
    assert r.status_code == 400
    assert client.get(f"/api/accounts/{acc['id']}", headers=h).json()["balance"] == 100


def test_amount_validation(client):
    h = make_user(client)
    acc = open_account(client, h)
    url = f"/api/accounts/{acc['id']}/deposit"
    for bad in (-5, 0, 10.001, 99_999_999):
        assert client.post(url, json={"amount": bad}, headers=h).status_code == 422
    assert client.post(url, json={"amount": "abc"}, headers=h).status_code == 422


# ---------- переводы ----------
def test_transfer_between_users(client):
    h1 = make_user(client, "a@test.com")
    h2 = make_user(client, "b@test.com")
    src = open_account(client, h1, deposit=1000)
    dst = open_account(client, h2)
    r = client.post(
        "/api/transfers",
        json={"from_account_id": src["id"], "to_account_number": dst["number"], "amount": 250.75, "description": "Долг"},
        headers=h1,
    )
    assert r.status_code == 201, r.text
    assert r.json()["amount"] == 250.75
    assert client.get(f"/api/accounts/{src['id']}", headers=h1).json()["balance"] == 749.25
    assert client.get(f"/api/accounts/{dst['id']}", headers=h2).json()["balance"] == 250.75


def test_transfer_errors(client):
    h1 = make_user(client, "a@test.com")
    h2 = make_user(client, "b@test.com")
    src = open_account(client, h1, deposit=100)
    dst = open_account(client, h2)
    url = "/api/transfers"

    # недостаточно средств
    r = client.post(url, json={"from_account_id": src["id"], "to_account_number": dst["number"], "amount": 500}, headers=h1)
    assert r.status_code == 400
    # на тот же счёт
    r = client.post(url, json={"from_account_id": src["id"], "to_account_number": src["number"], "amount": 1}, headers=h1)
    assert r.status_code == 400
    # несуществующий получатель
    r = client.post(url, json={"from_account_id": src["id"], "to_account_number": "1" * 20, "amount": 1}, headers=h1)
    assert r.status_code == 404
    # чужой счёт в качестве источника
    r = client.post(url, json={"from_account_id": src["id"], "to_account_number": dst["number"], "amount": 1}, headers=h2)
    assert r.status_code == 404
    # неверный формат номера
    r = client.post(url, json={"from_account_id": src["id"], "to_account_number": "abc", "amount": 1}, headers=h1)
    assert r.status_code == 422
    # деньги не пропали
    assert client.get(f"/api/accounts/{src['id']}", headers=h1).json()["balance"] == 100


def test_transaction_history_and_pagination(client):
    h = make_user(client)
    acc = open_account(client, h)
    for _ in range(5):
        client.post(f"/api/accounts/{acc['id']}/deposit", json={"amount": 10}, headers=h)
    page1 = client.get(f"/api/accounts/{acc['id']}/transactions?limit=3", headers=h).json()
    page2 = client.get(f"/api/accounts/{acc['id']}/transactions?limit=3&skip=3", headers=h).json()
    assert len(page1) == 3 and len(page2) == 2
    assert page1[0]["id"] > page1[-1]["id"]  # новые сверху
    all_tx = client.get("/api/transactions?kind=deposit", headers=h).json()
    assert len(all_tx) == 5
    assert client.get("/api/transactions?kind=hack", headers=h).status_code == 422


# ---------- кредиты ----------
def test_loan_lifecycle_approve(client):
    h = make_user(client)
    admin = make_admin(client)
    acc = open_account(client, h)

    r = client.post("/api/loans", json={"account_id": acc["id"], "amount": 120000, "term_months": 12, "purpose": "Ремонт"}, headers=h)
    assert r.status_code == 201, r.text
    loan = r.json()
    assert loan["status"] == "pending" and loan["monthly_payment"] > 10000

    r = client.post(f"/api/admin/loans/{loan['id']}/approve", json={"comment": "Одобрено"}, headers=admin)
    assert r.status_code == 200 and r.json()["status"] == "approved"
    assert client.get(f"/api/accounts/{acc['id']}", headers=h).json()["balance"] == 120000
    # повторное решение невозможно
    assert client.post(f"/api/admin/loans/{loan['id']}/reject", json={}, headers=admin).status_code == 409
    # одобренную заявку отозвать нельзя
    assert client.delete(f"/api/loans/{loan['id']}", headers=h).status_code == 409


def test_loan_reject_and_withdraw_pending(client):
    h = make_user(client)
    admin = make_admin(client)
    acc = open_account(client, h)
    body = {"account_id": acc["id"], "amount": 50000, "term_months": 6, "purpose": "Техника"}
    l1 = client.post("/api/loans", json=body, headers=h).json()
    l2 = client.post("/api/loans", json=body, headers=h).json()

    r = client.post(f"/api/admin/loans/{l1['id']}/reject", json={"comment": "Низкий доход"}, headers=admin)
    assert r.json()["status"] == "rejected" and r.json()["admin_comment"] == "Низкий доход"
    assert client.get(f"/api/accounts/{acc['id']}", headers=h).json()["balance"] == 0

    assert client.delete(f"/api/loans/{l2['id']}", headers=h).status_code == 204
    assert client.get(f"/api/loans/{l2['id']}", headers=h).status_code == 404


def test_loan_validation_and_limits(client):
    h = make_user(client)
    acc = open_account(client, h)
    base = {"account_id": acc["id"], "amount": 10000, "term_months": 12, "purpose": "Цель"}
    assert client.post("/api/loans", json={**base, "term_months": 1}, headers=h).status_code == 422
    assert client.post("/api/loans", json={**base, "amount": 9_000_000}, headers=h).status_code == 422
    assert client.post("/api/loans", json={**base, "account_id": 9999}, headers=h).status_code == 404
    for _ in range(3):
        assert client.post("/api/loans", json=base, headers=h).status_code == 201
    assert client.post("/api/loans", json=base, headers=h).status_code == 409


# ---------- администратор ----------
def test_client_cannot_use_admin_endpoints(client):
    h = make_user(client)
    for path in ("/api/admin/stats", "/api/admin/users", "/api/admin/loans"):
        assert client.get(path, headers=h).status_code == 403
    assert client.get("/api/admin/stats").status_code == 401


def test_admin_block_user(client):
    h = make_user(client, "victim@test.com")
    admin = make_admin(client)
    users = client.get("/api/admin/users?q=victim", headers=admin).json()
    assert len(users) == 1
    uid = users[0]["id"]

    r = client.patch(f"/api/admin/users/{uid}", json={"is_active": False}, headers=admin)
    assert r.status_code == 200 and r.json()["is_active"] is False
    # старый токен перестаёт работать, вход запрещён
    assert client.get("/api/auth/me", headers=h).status_code == 401
    assert client.post("/api/auth/login", json={"email": "victim@test.com", "password": PASSWORD}).status_code == 403

    client.patch(f"/api/admin/users/{uid}", json={"is_active": True}, headers=admin)
    assert client.post("/api/auth/login", json={"email": "victim@test.com", "password": PASSWORD}).status_code == 200


def test_admin_cannot_block_self(client):
    admin = make_admin(client)
    me = client.get("/api/auth/me", headers=admin).json()
    assert client.patch(f"/api/admin/users/{me['id']}", json={"is_active": False}, headers=admin).status_code == 400


def test_admin_stats(client):
    h = make_user(client)
    admin = make_admin(client)
    acc = open_account(client, h, deposit=300)
    client.post("/api/loans", json={"account_id": acc["id"], "amount": 10000, "term_months": 12, "purpose": "Цель"}, headers=h)
    s = client.get("/api/admin/stats", headers=admin).json()
    assert s["users"] == 2 and s["accounts"] == 1
    assert s["total_balance"] == 300 and s["transactions"] == 1
    assert s["loans_pending"] == 1 and s["loans_approved"] == 0
