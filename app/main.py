"""Wiremit transfers API (Task 3), plus the web page in app/web/."""

import os
from contextlib import asynccontextmanager
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

import psycopg
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolTimeout
from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, StrictInt

from app.fees import CENT, calculate_fee

TRANSFER_COLUMNS = "id, customer_id, recipient_id, amount, fee, total, status, created_at, updated_at"
Status = Literal["PENDING", "PAID", "FAILED", "CANCELLED"]

# Money is sent to clients as a string ("103.00") so nobody turns it into a float.
Money = Annotated[Decimal, PlainSerializer(lambda d: f"{d:.2f}", return_type=str)]


# ---------------------------------------------------------------- models


class NewTransfer(BaseModel):
    model_config = ConfigDict(extra="forbid")  # reject typos like "ammount"

    customerId: StrictInt
    recipientId: StrictInt
    amount: Decimal = Field(ge=10, le=1000, decimal_places=2)


class Transfer(BaseModel):
    id: int
    customerId: int
    recipientId: int
    amount: Money
    fee: Money
    total: Money
    status: Status
    createdAt: datetime
    updatedAt: datetime

    @classmethod
    def from_row(cls, row: dict) -> "Transfer":
        return cls(
            id=row["id"],
            customerId=row["customer_id"],
            recipientId=row["recipient_id"],
            amount=row["amount"],
            fee=row["fee"],
            total=row["total"],
            status=row["status"],
            createdAt=row["created_at"],
            updatedAt=row["updated_at"],
        )


class ApiError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message


# ---------------------------------------------------------------- app


def database_url() -> str:
    env = os.environ
    return (
        f"postgresql://{env['DB_USER']}:{env['DB_PASSWORD']}"
        f"@{env.get('DB_HOST', 'localhost')}:{env.get('DB_PORT', '5432')}/{env['DB_NAME']}"
    )


def create_app(db_url: str | None = None) -> FastAPI:
    pool = ConnectionPool(db_url or database_url(), kwargs={"row_factory": dict_row}, timeout=5, open=False)

    @asynccontextmanager
    async def lifespan(_app):
        pool.open(wait=False)  # start even if the database is down; /health reports it
        yield
        pool.close()

    app = FastAPI(title="Wiremit Transfers", lifespan=lifespan)

    # Every error response has the same shape: {"error": "message"}

    @app.exception_handler(ApiError)
    def api_error(_request, exc: ApiError):
        return JSONResponse(status_code=exc.status_code, content={"error": exc.message})

    @app.exception_handler(RequestValidationError)
    def validation_error(_request, exc: RequestValidationError):
        # FastAPI returns 422 by default; the brief asks for 400.
        problems = []
        for err in exc.errors():
            field = ".".join(str(part) for part in err["loc"] if part not in ("body", "query", "path"))
            problems.append(f"{field}: {err['msg']}" if field else err["msg"])
        return JSONResponse(status_code=400, content={"error": "; ".join(problems)})

    @app.exception_handler(PoolTimeout)
    def database_down(_request, _exc):
        return JSONResponse(status_code=503, content={"error": "Database unavailable. Try again shortly."})

    # ---------------------------------------------------------- endpoints

    @app.get("/health")
    def health():
        try:
            with pool.connection(timeout=3) as conn:
                conn.execute("SELECT 1")
        except (PoolTimeout, psycopg.Error):
            return JSONResponse(status_code=503, content={"status": "error", "database": "unreachable"})
        return {"status": "ok"}

    @app.post("/transfers", status_code=201)
    def create_transfer(body: NewTransfer) -> Transfer:
        amount = body.amount.quantize(CENT)  # 100 -> 100.00
        fee = calculate_fee(amount)

        with pool.connection() as conn:
            customer = conn.execute("SELECT id FROM customers WHERE id = %s", (body.customerId,)).fetchone()
            if customer is None:
                raise ApiError(400, f"Customer {body.customerId} does not exist.")

            recipient = conn.execute("SELECT customer_id FROM recipients WHERE id = %s", (body.recipientId,)).fetchone()
            if recipient is None:
                raise ApiError(400, f"Recipient {body.recipientId} does not exist.")
            if recipient["customer_id"] != body.customerId:
                raise ApiError(400, f"Recipient {body.recipientId} does not belong to customer {body.customerId}.")

            row = conn.execute(
                f"""
                INSERT INTO transfers (customer_id, recipient_id, amount, fee, total)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING {TRANSFER_COLUMNS}
                """,
                (body.customerId, body.recipientId, amount, fee, amount + fee),
            ).fetchone()
        return Transfer.from_row(row)

    @app.get("/transfers/{transfer_id}")
    def get_transfer(transfer_id: int) -> Transfer:
        with pool.connection() as conn:
            row = conn.execute(f"SELECT {TRANSFER_COLUMNS} FROM transfers WHERE id = %s", (transfer_id,)).fetchone()
        if row is None:
            raise ApiError(404, f"Transfer {transfer_id} not found.")
        return Transfer.from_row(row)

    @app.patch("/transfers/{transfer_id}/cancel")
    def cancel_transfer(transfer_id: int) -> Transfer:
        with pool.connection() as conn:
            # The status check is inside the UPDATE, so two cancels arriving at
            # the same moment can't both succeed: only one still sees PENDING.
            row = conn.execute(
                f"""
                UPDATE transfers SET status = 'CANCELLED', updated_at = now()
                WHERE id = %s AND status = 'PENDING'
                RETURNING {TRANSFER_COLUMNS}
                """,
                (transfer_id,),
            ).fetchone()
            if row is None:
                existing = conn.execute("SELECT status FROM transfers WHERE id = %s", (transfer_id,)).fetchone()
                if existing is None:
                    raise ApiError(404, f"Transfer {transfer_id} not found.")
                raise ApiError(
                    409, f"Transfer {transfer_id} is {existing['status']}. Only PENDING transfers can be cancelled."
                )
        return Transfer.from_row(row)

    @app.get("/customers/{customer_id}/transfers")
    def list_transfers(customer_id: int, status: Status | None = None) -> list[Transfer]:
        with pool.connection() as conn:
            if conn.execute("SELECT 1 FROM customers WHERE id = %s", (customer_id,)).fetchone() is None:
                raise ApiError(404, f"Customer {customer_id} not found.")
            sql = f"SELECT {TRANSFER_COLUMNS} FROM transfers WHERE customer_id = %s"
            params: list = [customer_id]
            if status:
                sql += " AND status = %s"
                params.append(status)
            rows = conn.execute(sql + " ORDER BY created_at DESC, id DESC", params).fetchall()
        return [Transfer.from_row(r) for r in rows]

    # ------------------------------------- used by the web page's dropdowns

    @app.get("/customers")
    def list_customers() -> list[dict]:
        with pool.connection() as conn:
            rows = conn.execute("SELECT id, full_name FROM customers ORDER BY id").fetchall()
        return [{"id": r["id"], "fullName": r["full_name"]} for r in rows]

    @app.get("/customers/{customer_id}/recipients")
    def list_recipients(customer_id: int) -> list[dict]:
        with pool.connection() as conn:
            rows = conn.execute(
                "SELECT id, full_name, country_code FROM recipients WHERE customer_id = %s ORDER BY id",
                (customer_id,),
            ).fetchall()
        return [{"id": r["id"], "fullName": r["full_name"], "countryCode": r["country_code"]} for r in rows]

    # The web page. Mounted last so the API routes above take priority.
    app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="web")

    return app
