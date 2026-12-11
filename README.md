Wiremit Transfer Service

A first-version USD transfer service developed for the Wiremit Graduate Trainee (Engineering) practical assessment.

The application allows customers to send money to their saved recipients, calculates transfer fees, and tracks transfers through their lifecycle. It combines a PostgreSQL database, REST API, lightweight web interface, automated tests, and Docker-based deployment.

My primary engineering focus was database design, data integrity, and SQL. I wanted the database to do more than store records. It needed to enforce important financial and relational rules independently of the application layer.

Overview

The service implements the following transfer rules:

Requirement	Implementation
Currency	USD
Minimum transfer	$10.00
Maximum transfer	$1,000.00
Transfer fee	3% of the amount
Minimum fee	$2.00
Total payable	Amount + fee
Initial status	PENDING
Supported statuses	PENDING, PAID, FAILED, CANCELLED

For example, a customer sending $100 pays a $3 transfer fee, resulting in a total of $103.

Database design

The database is built around three core relational entities:

* customers – stores customer information.
* recipients – stores beneficiaries saved by customers.
* transfers – records financial transactions between customers and their saved recipients.

The schema is defined in db/schema.sql, while db/seed.sql provides sample data for development and testing.

Entity relationship diagram

erDiagram
    CUSTOMERS ||--o{ RECIPIENTS : owns
    CUSTOMERS ||--o{ TRANSFERS : initiates
    RECIPIENTS ||--o{ TRANSFERS : receives
    CUSTOMERS {
        BIGINT id PK
        TEXT full_name
        TEXT email
        TEXT phone
        TIMESTAMPTZ created_at
    }
    RECIPIENTS {
        BIGINT id PK
        BIGINT customer_id FK
        TEXT full_name
        TEXT phone
        CHAR country_code
        TIMESTAMPTZ created_at
    }
    TRANSFERS {
        BIGINT id PK
        BIGINT customer_id FK
        BIGINT recipient_id FK
        NUMERIC amount
        NUMERIC fee
        NUMERIC total
        TEXT status
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

Table responsibilities

1. Customers

Stores the identity and contact information of each customer.

Column	Type	Description
id	BIGINT	Primary key; generated identity
full_name	TEXT	Customer’s full name
email	TEXT	Customer email address
phone	TEXT	Optional contact number
created_at	TIMESTAMPTZ	Record creation timestamp

A unique index on LOWER(email) prevents duplicate email addresses regardless of letter casing.

2. Recipients

Stores the beneficiaries associated with individual customers.

Column	Type	Description
id	BIGINT	Primary key; generated identity
customer_id	BIGINT	Foreign key referencing the owning customer
full_name	TEXT	Recipient’s full name
phone	TEXT	Optional contact number
country_code	CHAR(2)	Two-character country code
created_at	TIMESTAMPTZ	Record creation timestamp

The database also enforces uniqueness on (id, customer_id). This allows a transfer to reference the recipient and their owner as a pair.

3. Transfers

Stores the financial and operational details of each transaction.

Column	Type	Description
id	BIGINT	Primary key; generated identity
customer_id	BIGINT	Customer initiating the transfer
recipient_id	BIGINT	Intended recipient
amount	NUMERIC(12,2)	Transfer amount
fee	NUMERIC(12,2)	Calculated transfer fee
total	NUMERIC(12,2)	Amount plus fee
status	TEXT	Current transfer status
created_at	TIMESTAMPTZ	Transfer creation timestamp
updated_at	TIMESTAMPTZ	Last update timestamp

Data integrity and constraints

One of my main design decisions was to enforce business rules directly in PostgreSQL rather than relying entirely on API validation.

Composite foreign key for recipient ownership

A transfer must reference a recipient belonging to the same customer initiating the transaction.

FOREIGN KEY (recipient_id, customer_id)
REFERENCES recipients (id, customer_id)

Using a composite foreign key prevents a customer from sending money to another customer’s saved recipient. A foreign key on recipient_id alone would not enforce this ownership relationship.

Financial validation

The database uses CHECK constraints to enforce:

Constraint	Rule
Amount	Must be between USD 10.00 and USD 1,000.00
Fee	Must be at least USD 2.00
Total	Must equal amount + fee
Status	Must be one of the four permitted values

Monetary precision

Financial values use PostgreSQL NUMERIC(12,2) instead of floating-point types. This avoids binary floating-point precision issues when storing monetary amounts.

Status management

Transfer status is stored as TEXT with a CHECK constraint instead of a PostgreSQL ENUM. This keeps the permitted values controlled while making future status changes easier to manage through a constraint update.

Indexing strategy

The schema includes indexes designed around the application’s common access patterns.

Index	Definition	Purpose
customers_email_unique	LOWER(email)	Enforces case-insensitive email uniqueness
transfers_customer_created_idx	(customer_id, created_at DESC)	Supports customer transfer history, newest first
transfers_pending_idx	created_at WHERE status = 'PENDING'	Supports queries for outstanding pending transfers

The pending-transfers index is a partial index. It includes only records with PENDING status, keeping the index focused on the records needed by the outstanding-transfer report.

SQL reporting

The three reporting queries are implemented in db/queries.sql.

1. Outstanding transfers

Identifies pending transfers older than one hour and returns the transfer ID, customer name, recipient name, amount, and creation timestamp.

Results are ordered oldest first, making it easier to identify transfers that have been pending for the longest time.

2. Monthly customer totals

Calculates the total transfer amount and fees per customer for the current calendar month.

The query uses the Africa/Harare timezone and includes PENDING and PAID transfers, excluding FAILED and CANCELLED transactions.

Results are ordered by total transfer amount in descending order.

3. Customers who have never sent a transfer

Identifies customers without any associated transfer records.

This query uses NOT EXISTS to check for the absence of related transactions.

Run all three queries using:

docker compose exec db psql -U wiremit -d wiremit -f /queries/queries.sql

Technology stack

Component	Technology
Backend	Python 3.12, FastAPI
Database	PostgreSQL 16
Database access	Psycopg, plain SQL
Frontend	HTML, CSS, JavaScript
Testing	pytest
Containerization	Docker, Docker Compose
CI/CD	GitHub Actions

The project uses plain SQL rather than an ORM. This keeps database operations explicit and makes the schema, constraints, joins, and reporting queries easier to inspect.

Getting started

Prerequisites

* Docker
* Docker Compose v2

1. Clone the repository

git clone https://github.com/Commenceg6/wiremit-gt-practical.git
cd wiremit-gt-practical

2. Configure environment variables

Create a local environment file:

cp .env.example .env

Review the configuration and change the database password before starting the application.

Never commit .env or other files containing secrets.

3. Start the application

docker compose up --build

Docker Compose starts PostgreSQL and the API. On the first initialization, PostgreSQL automatically executes the schema and sample data scripts.

Once the services are running:

Resource	URL
Web interface	http://localhost:8000
API documentation	http://localhost:8000/docs
Health endpoint	http://localhost:8000/health

To reset the database and reload the schema and sample data:

docker compose down -v
docker compose up --build

Note: The -v option deletes the database volume and all data stored in it.

API reference

The service exposes the following endpoints:

Method	Endpoint	Description
GET	/health	Checks API and database connectivity
POST	/transfers	Creates a new transfer
GET	/transfers/{id}	Retrieves a transfer by ID
PATCH	/transfers/{id}/cancel	Cancels a pending transfer
GET	/customers/{id}/transfers	Retrieves a customer’s transfers
GET	/customers	Lists customers for the web interface
GET	/customers/{id}/recipients	Lists a customer’s saved recipients

The customer transfers endpoint supports an optional status query parameter and returns records newest first.

Create a transfer

curl -X POST http://localhost:8000/transfers \
  -H "Content-Type: application/json" \
  -d '{
    "customerId": 1,
    "recipientId": 1,
    "amount": 100
  }'

A successful request returns HTTP 201 and creates a transfer with PENDING status.

Retrieve a transfer

curl http://localhost:8000/transfers/1

Cancel a transfer

curl -X PATCH http://localhost:8000/transfers/1/cancel

Only transfers with PENDING status can be cancelled. Attempting to cancel a transfer in another status returns HTTP 409.

Filter customer transfers

curl "http://localhost:8000/customers/1/transfers?status=PENDING"

Validate recipient ownership

The following example attempts to use recipient 3 with customer 1. In the sample data, recipient 3 belongs to customer 2.

curl -X POST http://localhost:8000/transfers \
  -H "Content-Type: application/json" \
  -d '{
    "customerId": 1,
    "recipientId": 3,
    "amount": 50
  }'

The API rejects the request with HTTP 400 rather than creating an invalid transfer.

Fee calculation

The fee calculation is implemented in app/fees.py.

The service charges 3% of the transfer amount, subject to a minimum fee of USD 2.00.

The implementation uses Python’s Decimal type and rounds monetary values to two decimal places using ROUND_HALF_UP.

The original example function contained several issues:

1. 0.3 represents 30%, not 3%.
2. fee == 2 performs a comparison instead of assigning the minimum fee.
3. round(fee) rounds to whole dollars rather than cents.
4. Floating-point arithmetic can introduce precision issues when working with money.

The revised implementation addresses these issues and includes automated tests for the expected fee calculations.

Testing

The project includes 51 automated tests covering fee calculations, API behaviour, database constraints, and SQL reporting queries against a real PostgreSQL database rather than relying exclusively on mocks.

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

Important: The tests recreate their tables. Always use the dedicated wiremit_test database, never a database containing data you need to preserve.

Continuous integration

GitHub Actions is configured in .github/workflows/ci.yml.

The workflow runs linting and automated tests, builds the Docker images, starts the application stack, and checks that the service responds.

This provides an automated check that the application remains buildable and that its tests pass.

Project structure

The repository is organized to keep application logic, database implementation, tests, and deployment configuration separate.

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
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
└── README.md

Directory / file	Responsibility
app/main.py	API endpoints, validation, and error handling
app/fees.py	Transfer fee calculation
app/web/	Lightweight web interface
db/schema.sql	Database tables, constraints, relationships, and indexes
db/seed.sql	Sample database records
db/queries.sql	Operational reporting queries
tests/	Automated application and database tests
.github/workflows/ci.yml	Continuous integration workflow
Dockerfile	API container image
docker-compose.yml	Application and database orchestration
.env.example	Environment variable template

Engineering decisions and trade-offs

A few implementation decisions were made deliberately.

Database-level validation

Important business rules are enforced in PostgreSQL as well as the API. This provides an additional layer of protection against invalid records.

Race-safe cancellation

Cancellation uses a conditional SQL update:

UPDATE transfers
SET status = 'CANCELLED',
    updated_at = now()
WHERE id = $1
  AND status = 'PENDING';

The status condition is part of the update itself. This means concurrent cancellation requests cannot both successfully cancel the same pending transfer.

Financial precision

PostgreSQL NUMERIC(12,2) and Python Decimal are used to preserve monetary precision. API responses serialize monetary values as strings rather than floating-point numbers.

HTTP error handling

The implementation distinguishes invalid request data from missing resources. Validation errors return 400, missing records return 404, and attempts to cancel non-pending transfers return 409.

Reporting timezone

Monthly reporting uses the Africa/Harare timezone to determine the calendar month consistently, regardless of the database server’s timezone.

Application scope

The web interface provides a customer picker, transfer creation, transfer filtering, and cancellation. Authentication and authorization are not implemented because they were outside the scope of this first-version assessment.

What I would improve next

Given more development time, I would prioritize:

1. Authentication and customer-level authorization.
2. Idempotency keys to prevent duplicate transfers when clients retry requests.
3. Database migrations instead of relying solely on initialization scripts.
4. A transfer status-history table for improved auditability.
5. A dedicated reporting interface for operational monitoring.

Author

Commence Goredema

Graduate Trainee (Engineering) Practical Assessment
