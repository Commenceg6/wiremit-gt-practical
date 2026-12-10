"""API tests against a freshly seeded database (see db/seed.sql).

Seed facts used here: customer 1 owns recipients 1 and 2; recipient 3 belongs
to customer 2. Transfer 1 is PAID, 2 is PENDING, 4 is CANCELLED. Customer 1 has
6 transfers, 2 of them PENDING. Customer 3 has none.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def send(client, customer_id=1, recipient_id=1, amount=100):
    return client.post("/transfers", json={"customerId": customer_id, "recipientId": recipient_id, "amount": amount})


# /health


def test_health_ok(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_health_when_database_is_down():
    with TestClient(create_app("postgresql://x:x@127.0.0.1:1/x")) as client:
        response = client.get("/health")
    assert response.status_code == 503


# POST /transfers


def test_create_transfer(client):
    response = send(client, amount=100)
    assert response.status_code == 201
    transfer = response.json()
    assert transfer["amount"] == "100.00"
    assert transfer["fee"] == "3.00"
    assert transfer["total"] == "103.00"
    assert transfer["status"] == "PENDING"
    # and it was saved
    assert client.get(f"/transfers/{transfer['id']}").json() == transfer


def test_create_transfer_with_minimum_fee(client):
    transfer = send(client, amount="66.67").json()
    assert (transfer["fee"], transfer["total"]) == ("2.00", "68.67")


@pytest.mark.parametrize("amount", [10, 1000])
def test_amount_limits_are_allowed(client, amount):
    assert send(client, amount=amount).status_code == 201


@pytest.mark.parametrize("amount", [9.99, 1000.01, 0, -50, 100.001, "abc", None])
def test_invalid_amount_returns_400(client, amount):
    response = send(client, amount=amount)
    assert response.status_code == 400
    assert "amount" in response.json()["error"]


def test_missing_fields_return_400(client):
    response = client.post("/transfers", json={"amount": 50})
    assert response.status_code == 400
    assert "customerId" in response.json()["error"]


def test_unknown_customer_returns_400(client):
    response = send(client, customer_id=999)
    assert response.status_code == 400
    assert response.json()["error"] == "Customer 999 does not exist."


def test_unknown_recipient_returns_400(client):
    assert send(client, recipient_id=999).status_code == 400


def test_recipient_of_another_customer_returns_400(client):
    response = send(client, customer_id=1, recipient_id=3)
    assert response.status_code == 400
    assert response.json()["error"] == "Recipient 3 does not belong to customer 1."


# GET /transfers/{id}


def test_get_transfer(client):
    response = client.get("/transfers/1")
    assert response.status_code == 200
    assert response.json()["status"] == "PAID"


def test_get_missing_transfer_returns_404(client):
    assert client.get("/transfers/9999").status_code == 404


# PATCH /transfers/{id}/cancel


def test_cancel_pending_transfer(client):
    response = client.patch("/transfers/2/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"


@pytest.mark.parametrize("transfer_id", [1, 4])  # PAID, CANCELLED
def test_cancel_non_pending_returns_409(client, transfer_id):
    response = client.patch(f"/transfers/{transfer_id}/cancel")
    assert response.status_code == 409


def test_cancel_twice_returns_409(client):
    client.patch("/transfers/2/cancel")
    assert client.patch("/transfers/2/cancel").status_code == 409


def test_cancel_missing_transfer_returns_404(client):
    assert client.patch("/transfers/9999/cancel").status_code == 404


# GET /customers/{id}/transfers


def test_list_customer_transfers_newest_first(client):
    transfers = client.get("/customers/1/transfers").json()
    assert len(transfers) == 6
    dates = [t["createdAt"] for t in transfers]
    assert dates == sorted(dates, reverse=True)


def test_list_filtered_by_status(client):
    transfers = client.get("/customers/1/transfers?status=PENDING").json()
    assert [t["status"] for t in transfers] == ["PENDING", "PENDING"]


def test_list_with_invalid_status_returns_400(client):
    assert client.get("/customers/1/transfers?status=DONE").status_code == 400


def test_list_for_unknown_customer_returns_404(client):
    assert client.get("/customers/999/transfers").status_code == 404


# endpoints used by the web page


def test_list_recipients(client):
    recipients = client.get("/customers/1/recipients").json()
    assert [r["id"] for r in recipients] == [1, 2]


def test_web_page_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Wiremit Transfers" in response.text
