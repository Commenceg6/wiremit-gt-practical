"""Checks that the database rejects bad data, and that each report query
returns the right rows for the seed data."""

from decimal import Decimal
from pathlib import Path

import psycopg
import pytest

QUERIES_SQL = (Path(__file__).resolve().parent.parent / "db" / "queries.sql").read_text()
# Split the file into its three queries, skipping chunks that are only comments.
QUERIES = [
    q
    for q in QUERIES_SQL.split(";")
    if any(line.strip() and not line.strip().startswith("--") for line in q.splitlines())
]


def test_queries_file_has_three_queries():
    assert len(QUERIES) == 3


def test_query_a_stuck_pending_transfers(db):
    rows = db.execute(QUERIES[0]).fetchall()
    # oldest first; transfer 7 is only 10 minutes old, so it's left out
    assert [r["transfer_id"] for r in rows] == [5, 11, 2]
    assert rows[0]["customer_name"] == "Rudo Chikwanha"
    assert rows[0]["recipient_name"] == "Kudzai Chikwanha"


def test_query_b_totals_this_month(db):
    rows = db.execute(QUERIES[1]).fetchall()
    totals = {r["customer_name"]: (r["total_amount"], r["total_fees"]) for r in rows}
    # Tendai: 100 + 1000 + 50 + 400. Not the cancelled 250, not last month's 120.
    assert totals["Tendai Moyo"] == (Decimal("1550.00"), Decimal("47.00"))
    # Rudo: 66.67 + 10 + 75.50. Not the failed 500, not last month's 300.
    assert totals["Rudo Chikwanha"] == (Decimal("152.17"), Decimal("6.27"))
    assert [r["customer_name"] for r in rows] == ["Tendai Moyo", "Rudo Chikwanha"]


def test_query_c_customers_who_never_sent(db):
    rows = db.execute(QUERIES[2]).fetchall()
    assert [r["full_name"] for r in rows] == ["Farai Ndlovu", "Chipo Mutasa"]


# The database itself refuses bad transfers, even if the API had a bug.

INSERT = "INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status) VALUES (%s, %s, %s, %s, %s, %s)"


@pytest.mark.parametrize(
    "values",
    [
        (1, 1, "100.00", "3.00", "103.00", "DONE"),  # unknown status
        (1, 1, "9.99", "2.00", "11.99", "PENDING"),  # amount below 10
        (1, 1, "1000.01", "30.00", "1030.01", "PENDING"),  # amount above 1000
        (1, 1, "100.00", "3.00", "999.00", "PENDING"),  # total isn't amount + fee
    ],
)
def test_check_constraints(db, values):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(INSERT, values)


def test_recipient_must_belong_to_the_customer(db):
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        db.execute(INSERT, (1, 3, "100.00", "3.00", "103.00", "PENDING"))  # recipient 3 is customer 2's


def test_email_is_unique_ignoring_case(db):
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.execute("INSERT INTO customers (full_name, email) VALUES ('X', 'TENDAI.MOYO@example.com')")
