Wiremit Transfer Service

A first-version USD transfer service developed as part of the Wiremit Graduate Trainee (Engineering) practical assessment.

The service allows customers to send money to their saved recipients, calculates the applicable transfer fee, and tracks each transfer through its lifecycle. The implementation includes a PostgreSQL database, REST API, a lightweight web interface, automated tests, and Docker-based setup.

My main focus was database engineering: designing a relational schema that protects data integrity, enforcing business rules at the database level, and writing SQL queries that support operational reporting.

Overview

The service follows these transfer rules:

Rule	Requirement
Supported currency	USD
Minimum transfer	$10.00
Maximum transfer	$1,000.00
Transfer fee	3% of the amount
Minimum fee	$2.00
Customer total	Transfer amount + fee
Initial status	PENDING
Supported statuses	PENDING, PAID, FAILED, CANCELLED

For example, a $100 transfer attracts a $3 fee, making the total payable $103.

Database design

The database was designed around three related entities:

* Customers – stores customer information.
* Recipients – stores saved beneficiaries, with each recipient associated with one customer.
* Transfers – records the customer, recipient, amount, fee, total, status, and timestamps for each transfer.

The schema is defined in db/schema.sql, with sample records in db/seed.sql.

Data integrity decisions

I wanted the database to do more than store information. It should also reject invalid records, even if an application-level validation rule is missed.

Some of the decisions behind the schema include:

1. Exact monetary values

Transfer amounts, fees, and totals use PostgreSQL NUMERIC(12,2) rather than floating-point types. This avoids the precision problems that can occur when representing financial values with binary floating-point numbers.

2. Constraints for business rules

The database uses CHECK constraints to enforce:

* Transfer amounts between USD 10.00 and USD 1,000.00.
* Fees of at least USD 2.00.
* Only the four permitted transfer statuses.
* A total that must equal the amount plus the fee.

3. Recipient ownership

A transfer must reference a recipient belonging to the same customer.

This is enforced using a composite foreign key on (recipient_id, customer_id), referencing the corresponding pair in the recipients table. A foreign key on recipient_id alone would not prevent a customer from using another customer’s saved recipient.

4. Indexing

The schema includes indexes to support common lookups:

* A case-insensitive unique index on customer email addresses.
* A composite index on customer ID and transfer creation time for retrieving a customer’s newest transfers.
* A partial index covering only PENDING transfers, supporting the identification of outstanding transfers.

These decisions place important integrity rules inside the database instead of relying exclusively on the API.

SQL reporting

The reporting queries are available in db/queries.sql.

They cover three operational requirements:

1. Outstanding transfers

Finds PENDING transfers older than one hour, including customer and recipient names. Results are ordered oldest first so that the longest-waiting transfers are visible first.

2. Monthly customer totals

Calculates the total transfer amount and fees per customer for the current calendar month, ordered by transfer amount in descending order. The query uses Harare time and includes PENDING and PAID transfers, excluding FAILED and CANCELLED records.

3. Customers with no transfers

Identifies customers who have never initiated a transfer. The query uses NOT EXISTS to check for the absence of related transfer records.

To run the queries after starting the application:

docker compose exec db psql -U wiremit -d wiremit -f /queries/queries.sql

Technology stack

Component	Technology
Backend API	Python 3.12, FastAPI
Database	PostgreSQL 16
Database access	Plain SQL
Frontend	HTML, CSS, JavaScript
Testing	pytest
Containerization	Docker, Docker Compose
CI	GitHub Actions

The project uses plain SQL for database operations rather than an ORM. This keeps the database interactions explicit and makes the schema, constraints, joins, and reporting queries easier to inspect.

Getting started

Prerequisites

* Docker
* Docker Compose v2

1. Clone the repository

git clone https://github.com/Commenceg6/wiremit-gt-practical.git
cd wiremit-gt-practical

2. Configure environment variables

Create a local environment file from the example:

cp .env.example .env

Review the values in .env and change the database password before starting the application.

Do not commit your .env file or other secrets.

3. Start the application

docker compose up --build

Docker Compose starts PostgreSQL and the API. On the first database initialization, PostgreSQL automatically executes the schema and sample data scripts.

Once the services are running:

* Web interface: http://localhost:8000
* API documentation: http://localhost:8000/docs
* Health check: http://localhost:8000/health

To reset the database and reload the schema and seed data:

docker compose down -v
docker compose up --build

Note: The -v option removes the database volume and its stored data.

API endpoints

Method	Endpoint	Description
GET	/health	Checks API and database connectivity
POST	/transfers	Creates a transfer
GET	/transfers/{id}	Retrieves a transfer
PATCH	/transfers/{id}/cancel	Cancels a pending transfer
GET	/customers/{id}/transfers	Lists a customer’s transfers
GET	/customers	Lists customers for the web interface
GET	/customers/{id}/recipients	Lists a customer’s saved recipients

The customer transfers endpoint supports an optional status filter and returns the newest transfers first.

Example: create a transfer

curl -X POST http://localhost:8000/transfers \
  -H "Content-Type: application/json" \
  -d '{
    "customerId": 1,
    "recipientId": 1,
    "amount": 100
  }'

A successful request returns HTTP 201 and creates a PENDING transfer.

Example: retrieve a transfer

curl http://localhost:8000/transfers/1

Example: cancel a transfer

curl -X PATCH http://localhost:8000/transfers/1/cancel

Only transfers with PENDING status can be cancelled. Attempting to cancel a transfer in another status returns HTTP 409.

Example: reject an invalid recipient relationship

curl -X POST http://localhost:8000/transfers \
  -H "Content-Type: application/json" \
  -d '{
    "customerId": 1,
    "recipientId": 3,
    "amount": 50
  }'

In the sample data, recipient 3 belongs to a different customer. The API rejects this request rather than creating an invalid transfer.

Fee calculation

The fee calculation is implemented in app/fees.py.

The fee is calculated as 3% of the transfer amount, subject to a minimum charge of USD 2.00. The implementation uses Python’s Decimal type and rounds monetary values to two decimal places using ROUND_HALF_UP.

The implementation also addresses common mistakes in the original example function:

* Using 0.30 instead of 0.03 would calculate a 30% fee.
* Comparing a fee with 2 does not assign the minimum fee.
* Rounding to a whole number loses cent-level precision.
* Floating-point arithmetic is not ideal for financial calculations.

Testing

The project includes automated tests covering fee calculations, API behaviour, database constraints, and reporting queries.

The test suite contains 51 tests and uses a PostgreSQL test database rather than relying only on mocked database responses.

Start the database:

docker compose up -d db

Create the test database:

docker compose exec db createdb -U wiremit wiremit_test

Install development dependencies:

pip install -r requirements-dev.txt

Run the tests:

DB_NAME=wiremit_test DB_USER=wiremit DB_PASSWORD=your_password pytest -v

Replace your_password with the password configured in your .env file.

Important: The tests recreate their tables. Use only the dedicated wiremit_test database, never a database containing data you need to keep.

Continuous integration

GitHub Actions is configured in .github/workflows/ci.yml.

The workflow runs linting and automated tests, builds the Docker images, starts the application stack, and checks that the service responds.

Project structure

wiremit-gt-practical/
│
├── .github/
│   └── workflows/
│       └── ci.yml
│
├── app/
│   ├── main.py
│   ├── fees.py
│   └── web/
│       ├── index.html
│       ├── styles.css
│       └── app.js
│
├── db/
│   ├── schema.sql
│   ├── seed.sql
│   └── queries.sql
│
├── tests/
│
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
└── README.md

Engineering decisions and trade-offs

A few implementation decisions were made deliberately:

* Database-level validation: Important business rules are enforced by PostgreSQL as well as the API, providing another layer of protection against invalid data.
* Race-safe cancellation: Cancellation uses a conditional update that only changes a transfer if its current status is PENDING. This avoids relying on a separate status check before updating the record.
* Explicit monetary handling: PostgreSQL NUMERIC and Python Decimal are used to preserve monetary precision.
* HTTP response handling: Invalid request data returns 400, missing resources return 404, and attempts to cancel transfers that are not pending return 409.
* Reporting timezone: Monthly reporting uses the Africa/Harare timezone to define the calendar month consistently.

The application is a first-version assessment implementation. Authentication and authorization are not included.

What I would improve next

Given more development time, I would prioritize:

1. Authentication and customer-level authorization.
2. Idempotency keys to protect transfer creation against duplicate requests.
3. Database migrations instead of relying on initialization scripts.
4. A transfer status history table for better auditability.
5. More comprehensive reporting and operational monitoring.

Author

Commence Goredema

Wiremit Graduate Trainee (Engineering) Practical Assessment

