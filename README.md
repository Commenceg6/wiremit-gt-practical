Wiremit Transfer Service

A first-version USD transfer service developed for the Wiremit Graduate Trainee (Engineering) practical assessment.

The application allows customers to send money to their saved recipients, calculates transfer fees, and tracks transfers through their lifecycle.

Technology stack: Python 3.12, FastAPI, PostgreSQL 16, plain SQL, HTML, CSS, JavaScript, pytest, Docker Compose and GitHub Actions.

Primary focus: Database engineering, relational database design, data integrity and SQL reporting.

⸻

1. Business requirements

The service implements the following financial rules:

Requirement	Rule
Currency	USD
Minimum transfer	$10.00
Maximum transfer	$1,000.00
Transfer fee	3% of the transfer amount
Minimum fee	$2.00
Total payable	Transfer amount + fee
Initial status	PENDING
Permitted statuses	PENDING, PAID, FAILED, CANCELLED

For example, a customer sending $100 pays a $3 fee, resulting in a total payable amount of $103.

⸻

2. Database design

The database uses three core relational tables:

Table	Responsibility
customers	Stores customer information.
recipients	Stores beneficiaries saved by customers.
transfers	Records transactions, including the customer, recipient, amount, fee, total, status and timestamps.

Entity relationships

The database uses one-to-many relationships between its three core tables.

                    CUSTOMERS
                    /       \
                   /         \
                  1           1
                  |           |
                MANY        MANY
                  |           |
             RECIPIENTS   TRANSFERS
                  |
                  1
                  |
                 MANY
                  |
              TRANSFERS

Parent table	Related table	Relationship	Explanation
customers	recipients	One-to-many	A customer can save multiple recipients.
customers	transfers	One-to-many	A customer can initiate multiple transfers.
recipients	transfers	One-to-many	A recipient can receive multiple transfers over time.

Each recipient belongs to one customer, and each transfer references one customer and one recipient.

Table structure

Customers

Stores the identity and contact information of each customer.

Column	Data type	Purpose
id	BIGINT	Unique customer identifier and primary key
full_name	TEXT	Customer’s full name
email	TEXT	Customer email address
phone	TEXT	Customer contact number
created_at	TIMESTAMPTZ	Record creation timestamp

Recipients

Stores beneficiaries saved by customers.

Column	Data type	Purpose
id	BIGINT	Unique recipient identifier and primary key
customer_id	BIGINT	References the customer who owns the recipient
full_name	TEXT	Recipient’s full name
phone	TEXT	Recipient contact number
country_code	CHAR(2)	Recipient’s country code
created_at	TIMESTAMPTZ	Record creation timestamp

Transfers

Stores the financial and operational details of each transaction.

Column	Data type	Purpose
id	BIGINT	Unique transfer identifier and primary key
customer_id	BIGINT	Customer initiating the transfer
recipient_id	BIGINT	Intended recipient
amount	NUMERIC(12,2)	Transfer amount
fee	NUMERIC(12,2)	Calculated transfer fee
total	NUMERIC(12,2)	Amount plus fee
status	TEXT	Current transfer status
created_at	TIMESTAMPTZ	Transfer creation timestamp
updated_at	TIMESTAMPTZ	Last update timestamp

Data integrity and constraints

An important design decision was to make PostgreSQL responsible for enforcing critical business rules, rather than relying exclusively on API validation.

Database mechanism	Rule enforced
Primary keys	Every record has a unique identifier.
Foreign keys	Referenced customers and recipients must exist.
Composite foreign key	A transfer can only use a recipient belonging to the same customer.
Unique email index	Customer email addresses must be unique regardless of letter casing.
Amount CHECK constraint	Transfer amount must be between USD 10.00 and USD 1,000.00.
Fee CHECK constraint	Transfer fee must be at least USD 2.00.
Total CHECK constraint	total must equal amount + fee.
Status CHECK constraint	Only the four permitted transfer statuses are accepted.

Composite foreign key for recipient ownership

The most important relational integrity decision is the composite foreign key between transfers and recipients.

FOREIGN KEY (recipient_id, customer_id)
REFERENCES recipients (id, customer_id)

This ensures that the recipient belongs to the customer initiating the transfer.

A foreign key on recipient_id alone would only confirm that the recipient exists. It would not prevent one customer from using another customer’s saved recipient.

Monetary precision

Financial values use PostgreSQL NUMERIC(12,2) instead of floating-point types. This avoids binary floating-point precision problems when storing monetary amounts.

The Python implementation also uses Decimal for fee calculations.

Indexing strategy

Indexes were selected based on the application’s common lookup and reporting operations.

Index	Definition	Purpose
customers_email_unique	LOWER(email)	Enforces case-insensitive email uniqueness.
transfers_customer_created_idx	(customer_id, created_at DESC)	Supports retrieving a customer’s newest transfers.
transfers_pending_idx	created_at WHERE status = 'PENDING'	Supports identifying outstanding pending transfers.

The pending-transfers index is a partial index. It only includes records with PENDING status, keeping the index focused on outstanding transactions.

⸻

3. SQL reporting

The three reporting queries are implemented in db/queries.sql.

Query	Purpose	Key implementation
Outstanding transfers	Identifies pending transfers older than one hour, including customer and recipient names.	Filters PENDING records and orders them oldest first.
Monthly customer totals	Calculates transfer amounts and fees per customer for the current month.	Uses Harare calendar time, includes PAID and PENDING, and orders by transfer amount descending.
Customers without transfers	Identifies customers who have never initiated a transfer.	Uses NOT EXISTS to check for the absence of related transfers.

The monthly report excludes FAILED and CANCELLED transfers because they do not represent completed or pending transfer activity.

Running the reporting queries

After starting the application, execute:

docker compose exec db psql -U wiremit -d wiremit -f /queries/queries.sql

⸻

4. Technology stack

Component	Technology	Purpose
Backend	Python 3.12	Application logic
API framework	FastAPI	REST API implementation
Database	PostgreSQL 16	Relational data storage
Database access	Psycopg and plain SQL	Database operations
Frontend	HTML, CSS and JavaScript	User interface
Testing	pytest	Automated testing
Containerization	Docker	Application packaging
Orchestration	Docker Compose	API and database services
CI	GitHub Actions	Automated checks

The project uses plain SQL instead of an ORM. This keeps database operations explicit and makes the schema, constraints, relationships and reporting queries easier to inspect.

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

Once the services are running:

Resource	Address
Web interface	http://localhost:8000
API documentation	http://localhost:8000/docs
Health endpoint	http://localhost:8000/health

Resetting the database

To remove the database volume and initialize a fresh database:

docker compose down -v
docker compose up --build

Warning: The -v option deletes the database volume and all data stored in it.

⸻

6. API reference

The service exposes the following endpoints:

Method	Endpoint	Success response	Error responses
GET	/health	200	503 if database is unavailable
POST	/transfers	201	400 for invalid input
GET	/transfers/{id}	200	404 if not found
PATCH	/transfers/{id}/cancel	200	404 if not found; 409 if not pending
GET	/customers/{id}/transfers	200, newest first	400 for invalid status; 404 if customer not found
GET	/customers	200	—
GET	/customers/{id}/recipients	200	—

Create a transfer

POST /transfers

Creates a transfer after validating the customer, recipient ownership and transfer amount.

Example:

curl -X POST localhost:8000/transfers \
  -H 'Content-Type: application/json' \
  -d '{"customerId": 1, "recipientId": 1, "amount": 100}'

A successful request returns HTTP 201 and creates a transfer with PENDING status.

Test recipient ownership validation

The following example attempts to use recipient 3 with customer 1. In the sample data, recipient 3 belongs to customer 2.

curl -X POST localhost:8000/transfers \
  -H 'Content-Type: application/json' \
  -d '{"customerId": 1, "recipientId": 3, "amount": 50}'

The API rejects the request with HTTP 400.

Retrieve a transfer

GET /transfers/{id}

curl localhost:8000/transfers/1

Returns HTTP 404 if the requested transfer does not exist.

Cancel a transfer

PATCH /transfers/{id}/cancel

curl -X PATCH localhost:8000/transfers/2/cancel

Only transfers with PENDING status can be cancelled. Attempting to cancel a transfer in another status returns HTTP 409.

Filter customer transfers

GET /customers/{id}/transfers

The endpoint supports an optional status filter and returns transfers newest first.

curl 'localhost:8000/customers/1/transfers?status=PENDING'

⸻

7. Fee calculation

The fee calculation is implemented in app/fees.py.

The service charges 3% of the transfer amount, subject to a minimum fee of USD 2.00.

The implementation uses Python’s Decimal type and rounds monetary values to two decimal places using ROUND_HALF_UP.

The original example function contained several issues:

Original issue	Correction
0.3 represents 30%, not 3%.	Uses 0.03.
fee == 2 compares values and does not assign the minimum.	Applies the minimum using max(fee, 2.00).
round(fee) rounds to whole dollars.	Rounds to two decimal places.
Floating-point values can introduce monetary precision issues.	Uses Decimal and explicit rounding.

⸻

8. Testing

The project includes 51 automated tests covering fee calculations, API behaviour, database constraints and SQL reporting queries.

The tests run against a real PostgreSQL database rather than relying exclusively on mocked database responses.

Run the tests

Start PostgreSQL:

docker compose up -d db

Create the dedicated test database:

docker compose exec db createdb -U wiremit wiremit_test

Install development dependencies:

pip install -r requirements-dev.txt

Run the test suite:

DB_NAME=wiremit_test DB_USER=wiremit DB_PASSWORD=<password-from-.env> pytest -v

Important: The test suite recreates its tables. Always use the dedicated wiremit_test database, never a database containing data you need to preserve.

⸻

9. Continuous integration

GitHub Actions is configured in .github/workflows/ci.yml.

The workflow:

1. Runs linting.
2. Executes automated tests.
3. Builds the Docker images.
4. Starts the application stack.
5. Checks that the service responds.

This provides automated verification of the application’s build and test process.

⸻

10. Project structure

The repository is organized into four main areas.

Application

Path	Responsibility
app/main.py	API endpoints, validation and error handling
app/fees.py	Transfer fee calculation
app/web/index.html	Web interface structure
app/web/styles.css	Frontend styling
app/web/app.js	Frontend interactions and API communication

Database

Path	Responsibility
db/schema.sql	Database tables, relationships, constraints and indexes
db/seed.sql	Sample customers, recipients and transfers
db/queries.sql	Operational SQL reporting queries

Testing and automation

Path	Responsibility
tests/	Automated fee, API, database and query tests
.github/workflows/ci.yml	GitHub Actions workflow

Deployment and configuration

Path	Responsibility
Dockerfile	API container configuration
docker-compose.yml	API and PostgreSQL orchestration
.env.example	Example environment configuration
.dockerignore	Files excluded from Docker build context
.gitignore	Files excluded from version control
pyproject.toml	Project and tool configuration
requirements.txt	Application dependencies
requirements-dev.txt	Development and testing dependencies
README.md	Project documentation

⸻

11. Engineering decisions and trade-offs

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

The implementation distinguishes invalid request data from missing resources. Validation errors return HTTP 400 rather than FastAPI’s default 422.

Reporting timezone

Monthly reporting uses the Africa/Harare timezone to determine the calendar month consistently.

Seed data

Sample dates are relative to the current time so that the reporting queries continue to return useful results when the database is initialized.

Frontend security

The web interface uses textContent when inserting API-provided text into the page, avoiding unsafe HTML insertion of customer or recipient names.

Application scope

The web interface provides a customer picker, transfer creation, transfer filtering and cancellation. Authentication is not implemented because it was outside the scope of this first-version assessment.

⸻

12. Future improvements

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
