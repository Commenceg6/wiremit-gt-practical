Wiremit Transfer Service

A first-version USD transfer service developed for the Wiremit Graduate Trainee (Engineering) practical assessment.

The application allows customers to send money to their saved recipients, calculates transfer fees, and tracks transfers through their lifecycle.

Built with Python, FastAPI, PostgreSQL, plain SQL, HTML, CSS, JavaScript, Docker Compose, and pytest.

My primary focus was database engineering, particularly relational database design, data integrity, SQL reporting, and enforcing financial business rules at the database level.

⸻

1. Business rules

The service implements the following transfer requirements:

* Currency: USD
* Minimum transfer: $10.00
* Maximum transfer: $1,000.00
* Transfer fee: 3% of the transfer amount
* Minimum fee: $2.00
* Total payable: Transfer amount + fee
* Initial transfer status: PENDING

Supported transfer statuses:

* PENDING
* PAID
* FAILED
* CANCELLED

For example, a customer sending $100 pays a $3 transfer fee, resulting in a total payable amount of $103.

⸻

2. Database design

The database is built around three core relational entities:

Customers

Stores customer information and identifies individuals using the service.

Recipients

Stores beneficiaries saved by customers. Each recipient belongs to one customer.

Transfers

Stores the financial details and status of each transaction, linking the customer initiating the transfer to the intended recipient.

Entity relationships

The database uses one-to-many relationships:

Customers → Recipients

One customer can have multiple saved recipients, but each recipient belongs to one customer.

Customers → Transfers

One customer can initiate multiple transfers, but each transfer belongs to one customer.

Recipients → Transfers

One recipient can receive multiple transfers over time, while each transfer references one recipient.

Relationship summary

CUSTOMERS
   |
   | 1 : Many
   |
   +---------------- RECIPIENTS
   |                       |
   |                       | 1 : Many
   |                       |
   +---------------- TRANSFERS

The important part of this design is that a transfer must reference a recipient belonging to the same customer initiating the transaction.

Database structure

The schema is implemented in three SQL files:

* db/schema.sql – defines the database tables, relationships, constraints, and indexes.
* db/seed.sql – inserts sample customers, recipients, and transfers.
* db/queries.sql – contains the three operational reporting queries.

Data integrity decisions

I wanted the database to do more than store records. It needed to reject invalid data even if an application-level validation rule was missed.

1. Composite foreign key for recipient ownership

A transfer references both recipient_id and customer_id when validating the recipient relationship.

FOREIGN KEY (recipient_id, customer_id)
REFERENCES recipients (id, customer_id)

This prevents a customer from initiating a transfer using another customer’s saved recipient.

A foreign key on recipient_id alone would confirm that the recipient exists, but would not enforce ownership.

2. Financial validation

PostgreSQL CHECK constraints enforce important financial rules:

* Transfer amounts must be between USD 10.00 and USD 1,000.00.
* Fees must be at least USD 2.00.
* The total must equal amount + fee.
* Transfer status must be one of the four permitted values.

3. Monetary precision

Financial values use PostgreSQL NUMERIC(12,2) rather than floating-point types.

This avoids binary floating-point precision problems when storing monetary values.

The Python implementation also uses Decimal for fee calculations.

4. Indexing strategy

The schema includes indexes designed around common application and reporting operations:

* A unique index on LOWER(email) to prevent duplicate customer email addresses regardless of letter casing.
* A composite index on (customer_id, created_at DESC) to support retrieving a customer’s newest transfers.
* A partial index on pending transfers to support identifying outstanding transactions.

The partial index only includes records with PENDING status, keeping it focused on the records needed for outstanding-transfer reporting.

⸻

3. SQL reporting

The reporting queries are implemented in db/queries.sql.

The three queries address operational reporting requirements.

Query 1: Outstanding transfers

Identifies transfers that have remained in PENDING status for more than one hour.

The results include customer and recipient information and are ordered from the oldest pending transfer to the newest.

This makes it easier to identify transactions that may require operational attention.

Query 2: Monthly customer totals

Calculates monthly transfer amounts and fees for each customer.

The query:

* Uses the calendar month in the Africa/Harare timezone.
* Includes PAID and PENDING transfers.
* Excludes FAILED and CANCELLED transfers.
* Orders customers by transfer amount in descending order.

Query 3: Customers who have never sent a transfer

Identifies customers who have no associated transfer records.

The query uses NOT EXISTS to check whether a customer has initiated any transfers.

Running the reporting queries

After starting the application, run:

docker compose exec db psql -U wiremit -d wiremit -f /queries/queries.sql

⸻

4. Technology stack

Backend

* Python 3.12
* FastAPI

Database

* PostgreSQL 16
* Plain SQL
* Psycopg

Frontend

* HTML
* CSS
* JavaScript

Testing

* pytest

Infrastructure and automation

* Docker
* Docker Compose
* GitHub Actions

The project uses plain SQL rather than an ORM. This keeps database operations explicit and makes the schema, constraints, relationships, and reporting queries easier to inspect.

⸻

5. Getting started

Prerequisites

* Docker
* Docker Compose v2

Step 1: Clone the repository

git clone https://github.com/Commenceg6/wiremit-gt-practical.git
cd wiremit-gt-practical

Step 2: Configure environment variables

Create a local environment file:

cp .env.example .env

Review the configuration and change the database password before starting the application.

Do not commit .env or any file containing secrets.

Step 3: Start the application

docker compose up --build

Docker Compose starts the API and PostgreSQL database.

On the first database initialization, PostgreSQL loads the schema and sample records.

Once the services are running, access:

* Web interface: http://localhost:8000
* API documentation: http://localhost:8000/docs
* Health endpoint: http://localhost:8000/health

Resetting the database

To remove the database volume and initialize a fresh database:

docker compose down -v
docker compose up --build

Warning: The -v option deletes the database volume and all data stored in it.

⸻

6. API reference

The service exposes the following endpoints:

Health check

GET /health

Checks API availability and database connectivity.

Returns HTTP 200 when healthy and 503 when the database is unavailable.

Create a transfer

POST /transfers

Creates a new transfer after validating the customer, recipient ownership, and transfer amount.

A successful request returns HTTP 201.

Example:

curl -X POST localhost:8000/transfers \
  -H 'Content-Type: application/json' \
  -d '{"customerId": 1, "recipientId": 1, "amount": 100}'

Retrieve a transfer

GET /transfers/{id}

Retrieves an individual transfer by its ID.

Returns 404 if the transfer does not exist.

curl localhost:8000/transfers/1

Cancel a transfer

PATCH /transfers/{id}/cancel

Cancels a transfer only when its current status is PENDING.

Returns 409 if the transfer cannot be cancelled because it is no longer pending.

curl -X PATCH localhost:8000/transfers/2/cancel

Retrieve customer transfers

GET /customers/{id}/transfers

Retrieves a customer’s transfers in newest-first order.

Supports an optional status filter.

curl 'localhost:8000/customers/1/transfers?status=PENDING'

Additional frontend endpoints

The web interface also uses:

* GET /customers – retrieves customers.
* GET /customers/{id}/recipients – retrieves a customer’s saved recipients.

Validation and HTTP responses

The API distinguishes between invalid input and missing resources:

* 400 – invalid amount, unknown customer or recipient, recipient ownership violation, or invalid status filter.
* 404 – requested resource does not exist.
* 409 – attempt to cancel a transfer that is not pending.
* 503 – database unavailable during health check.

Validation errors are returned as HTTP 400 rather than FastAPI’s default 422.

⸻

7. Fee calculation

The fee calculation is implemented in app/fees.py.

The service charges 3% of the transfer amount, subject to a minimum fee of USD 2.00.

The implementation uses Python’s Decimal type and rounds monetary values to two decimal places using ROUND_HALF_UP.

The original example function contained several issues:

1. 0.3 represents 30%, not 3%. The correct rate is 0.03.
2. fee == 2 performs a comparison rather than assigning the minimum fee.
3. round(fee) rounds to whole dollars instead of cents.
4. Floating-point arithmetic can introduce precision issues when working with monetary values.

The corrected implementation addresses these issues.

⸻

8. Testing

The project includes 51 automated tests covering fee calculations, API behaviour, database constraints, and SQL reporting queries.

The tests run against a real PostgreSQL database rather than relying exclusively on mocked database responses.

Run the tests

Start PostgreSQL:

docker compose up -d db

Create the dedicated test database:

docker compose exec db createdb -U wiremit wiremit_test

Install development dependencies:

pip install -r requirements-dev.txt

Run the test suite:

DB_NAME=wiremit_test DB_USER=wiremit DB_PASSWORD=your_password pytest -v

Replace your_password with the password configured in .env.

Important: The test suite recreates its tables. Always use the dedicated wiremit_test database, never a database containing data you need to preserve.

⸻

9. Continuous integration

GitHub Actions is configured in:

.github/workflows/ci.yml

The workflow:

1. Runs linting.
2. Executes automated tests.
3. Builds the Docker images.
4. Starts the application stack.
5. Checks that the service responds.

This provides automated verification of the application’s build and test process.

⸻

10. Project structure

The repository is organized into separate areas for application logic, database resources, testing, and deployment.

Application

* app/main.py – API endpoints, request validation, and error handling.
* app/fees.py – transfer fee calculation.
* app/web/index.html – web interface structure.
* app/web/styles.css – frontend styling.
* app/web/app.js – frontend interactions and API communication.

Database

* db/schema.sql – database tables, relationships, constraints, and indexes.
* db/seed.sql – sample database records.
* db/queries.sql – operational reporting queries.

Testing and automation

* tests/ – fee, API, database, and reporting tests.
* .github/workflows/ci.yml – GitHub Actions workflow.

Deployment and configuration

* Dockerfile – API container configuration.
* docker-compose.yml – API and PostgreSQL orchestration.
* .env.example – example environment configuration.
* .dockerignore – files excluded from Docker build context.
* .gitignore – files excluded from version control.
* pyproject.toml – project and tool configuration.
* requirements.txt – application dependencies.
* requirements-dev.txt – development and testing dependencies.
* README.md – project documentation.

⸻

11. Engineering decisions and trade-offs

A few implementation decisions were made deliberately.

Database-level validation

Important business rules are enforced by PostgreSQL as well as the API. This provides an additional layer of protection against invalid records.

Race-safe cancellation

Cancellation uses a conditional SQL update:

UPDATE transfers
SET status = 'CANCELLED',
    updated_at = now()
WHERE id = $1
  AND status = 'PENDING';

The status condition is part of the update itself. If no row is updated, the application performs a lookup to distinguish between a missing transfer and one that is no longer pending.

Financial precision

PostgreSQL NUMERIC(12,2) and Python Decimal are used to preserve monetary precision. Monetary values are serialized as strings in JSON responses.

Validation and error handling

The implementation distinguishes invalid request data from missing resources. This provides clearer and more predictable API behaviour.

Reporting timezone

Monthly reporting uses the Africa/Harare timezone to determine the calendar month consistently.

Seed data

Sample dates are relative to the current time so that the reporting queries continue to return useful results when the database is initialized.

Frontend security

The web interface uses textContent when inserting API-provided text into the page, avoiding unsafe HTML insertion of customer or recipient names.

Application scope

The web interface provides a customer picker, transfer creation, transfer filtering, and cancellation. Authentication is not implemented because it was outside the scope of this first-version assessment.

⸻

12. What I would improve next

Given more development time, I would prioritize:

1. Authentication and customer-level authorization.
2. Idempotency keys on transfer creation to prevent duplicate requests.
3. Database migrations instead of relying solely on initialization scripts.
4. A transfer status-history table for improved auditability.
5. A dedicated reporting interface for operational monitoring.
6. Endpoints for creating and managing customers and recipients.

⸻

Author

Commence Goredema

Graduate Trainee (Engineering) Practical Assessment

GitHub Profile

Project Repository
