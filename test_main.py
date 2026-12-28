from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from main import app

@pytest.fixture
def client(tmp_path, monkeypatch):
    #makes sure every test gets its own empty database
    monkeypatch.setenv("LEDGER_DB", str(tmp_path / "test.db"))
    with TestClient(app) as c:
        yield c

#acts as small helper to keep the tests readable
def account(client, balance):
    return client.post("/accounts", json={"name": "a", "opening_balance": balance}).json()["id"]

def send(client, a, b, amount, key):
    return client.post("/transfers", json={"from_id": a, "to_id": b, "amount": amount},
                       headers={"Idempotency-Key": key})

def balance(client, i):
    return client.get(f"/accounts/{i}").json()["balance"]

def test_retry_charges_once(client):
    a, b = account(client, 1000), account(client, 0)
    first, second = send(client, a, b, 300, "k1"), send(client, a, b, 300, "k1")
    assert first.json() == second.json()
    assert (balance(client, a), balance(client, b)) == (700, 300)

def test_key_reuse_rejected(client):
    a, b = account(client, 1000), account(client, 0)
    send(client, a, b, 300, "k1")
    assert send(client, a, b, 500, "k1").status_code == 409

def test_insufficient_funds(client):
    a, b = account(client, 100), account(client, 0)
    assert send(client, a, b, 101, "k1").status_code == 422
    assert balance(client, a) == 100

def test_no_overspend_under_concurrency(client):
    #50 transfers race for money that only covers 10 of them for this test
    a, b = account(client, 1000), account(client, 0)
    with ThreadPoolExecutor(20) as pool:
        codes = list(pool.map(lambda i: send(client, a, b, 100, f"k{i}").status_code, range(50)))
    assert codes.count(201) == 10
    assert (balance(client, a), balance(client, b)) == (0, 1000)