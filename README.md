# Wiremit Transfers

My First version of a WireMit transfer service: customers send USD to their saved recipients.
Fee is **3% of the amount, minimum USD 2.00**. The customer pays amount + fee. Amounts must be **USD 10 to 1,000**.

**Stack:** Python 3.12, FastAPI, PostgreSQL 16 (plain SQL, no ORM), plain HTML/CSS/JS, pytest, Docker Compose, GitHub Actions.

## Run it

Requires Docker with Compose v2.

```bash
cp .env.example .env        # then change the password
docker compose up --build
```

- Web page: http://localhost:8000
- API docs: http://localhost:8000/docs
- Postgres loads `db/schema.sql` and `db/seed.sql` on first start. For a fresh database: `docker compose down -v`.
- Run the three report queries: `docker compose exec db psql -U wiremit -d wiremit -f /queries/queries.sql`

```bash
curl -X POST localhost:8000/transfers -H 'Content-Type: application/json' \
     -d '{"customerId": 1, "recipientId": 1, "amount": 100}'     # 201
curl -X POST localhost:8000/transfers -H 'Content-Type: application/json' \
     -d '{"customerId": 1, "recipientId": 3, "amount": 50}'      # 400: recipient 3 is customer 2's
curl localhost:8000/transfers/1
curl -X PATCH localhost:8000/transfers/2/cancel                  # 200, then 409 the second time
curl 'localhost:8000/customers/1/transfers?status=PENDING'
```

## Tests

51 tests against a real PostgreSQL database (not mocks). The tables are recreated before each test, so **never point them at a database you care about**.

```bash
docker compose up -d db
docker compose exec db createdb -U wiremit wiremit_test
pip install -r requirements-dev.txt
DB_NAME=wiremit_test DB_USER=wiremit DB_PASSWORD=<password from .env> pytest -v
```

CI (`.github/workflows/ci.yml`) runs lint and the tests, then builds the images, starts the stack and checks it responds.

## Layout

```
app/main.py      API endpoints and error handling
app/fees.py      fee calculation (Task 2)
app/web/         the web page (index.html, styles.css, app.js)
db/              schema.sql, seed.sql, queries.sql (Task 1)
tests/           fees, API, and database/query tests
```

## API

| Endpoint | Success | Errors |
|---|---|---|
| `POST /transfers` | 201 | 400 invalid amount, unknown customer or recipient, recipient not theirs |
| `GET /transfers/{id}` | 200 | 404 |
| `PATCH /transfers/{id}/cancel` | 200 | 409 not PENDING, 404 |
| `GET /customers/{id}/transfers?status=` | 200, newest first | 400 bad status, 404 |
| `GET /health` | 200 | 503 if the database is down |

The page also uses `GET /customers` and `GET /customers/{id}/recipients`.
Errors look like `{"error": "Recipient 3 does not belong to customer 1."}`.

## Task 2: what was wrong with `calculate_fee`

1. `0.3` is 30%; the rate is `0.03`.
2. `fee == 2` compares and discards the result, so the minimum never applied. Now `max(fee, 2.00)`.
3. `round(fee)` rounds to whole dollars (3.60 became 4). Now rounded to cents.
4. Floats can't hold cents exactly, so it uses `Decimal`, rounded half-up (2.265 gives 2.27).

## Where I focused and why

I wanted to make sure the database itself could catch invalid data instead of relying entirely on the API to get everything right. I used CHECK constraints to validate transfer statuses, enforce the USD 10 to 1,000 transfer limits, and make sure the total amount always matches the transfer amount plus the fee.

I also added a composite foreign key using `recipient_id` and `customer_id` to ensure that customers can only send money to their own saved recipients. To make it easier to identify transfers that are still pending, I added a partial index on PENDING transfers. Finally, I ran all three report queries against the sample data to check that they returned the expected results.
The database enforces the rules itself: `CHECK`s on status, amount range and `total = amount + fee`, and a composite foreign key `(recipient_id, customer_id)` so a transfer can't use another customer's recipient even if the API had a bug. The partial index on PENDING rows serves the "stuck transfers" query. The queries are tested against known seed data.
- **Web:** one page to pick a customer, send money, filter their transfers and cancel pending ones. Errors from the API are shown as-is, and API text is inserted with `textContent` so names can't inject HTML.

## Decisions and assumptions

- **Cancel is race-safe:** one `UPDATE ... WHERE id = $1 AND status = 'PENDING'`; if no row changed, a lookup decides between 404 and 409.
- **Money** is `NUMERIC(12,2)` in the database, `Decimal` in Python, and strings in JSON.
- **400 vs 404:** a customer or recipient id inside the request body that doesn't exist is invalid input (400, per the brief); a missing id in the URL is 404.
- **Validation errors return 400** (FastAPI defaults to 422).
- **Report (b)** uses the calendar month in Harare time and counts PAID and PENDING; FAILED and CANCELLED moved no money.
- **Seed dates** are relative to now so the reports always have rows. Seeding in the first hours of the 1st of a month would push some "this month" rows into last month.
- The page is a staff tool with a customer picker. There is no authentication (out of scope).

## What I'd do next

Authentication; idempotency keys on `POST /transfers`; migrations and a status-history table; a reports page in the web app; endpoints to create customers and recipients.

## Not finished

<!-- List anything you didn't get to. -->
