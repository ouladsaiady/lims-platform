# LIMS API

A Laboratory Information Management System REST API built with Flask and MySQL.

This project simulates a laboratory workflow from patient registration through test results.

## Workflow

```text
Patient → Order → Sample → Test → Result
```

### Sample Workflow

```text
RECEIVED → PROCESSING → TESTING → COMPLETED
```

### Test Workflow

```text
ORDERED → IN_PROGRESS → COMPLETED
```

### Result Workflow

```text
PRELIMINARY → FINAL
```

## Features

* Patient management
* Laboratory order management
* Sample tracking
* Laboratory test management
* Test result management
* Workflow status validation
* Duplicate record protection
* Input validation
* MySQL database integration
* Created-at timestamps
* RESTful API endpoints
* Automated testing with pytest
* Swagger / OpenAPI documentation
* GitHub Actions CI

## Tech Stack

* Python
* Flask
* Flask-SQLAlchemy
* MySQL
* PyMySQL
* pytest
* Swagger / OpenAPI
* Postman
* Git
* GitHub Actions

## Main API Endpoints

```text
GET    /patients
POST   /patients
GET    /patients/{id}
PUT    /patients/{id}
DELETE /patients/{id}

GET    /orders
POST   /orders
GET    /orders/{id}

GET    /samples
POST   /samples
GET    /samples/{id}
PATCH  /samples/{id}/status

GET    /tests
POST   /tests
GET    /tests/{id}
PATCH  /tests/{id}/status

GET    /results
POST   /results
GET    /results/{id}
PATCH  /results/{id}/status
```

## Relationship Endpoints

```text
GET /patients/{id}/orders
GET /orders/{id}/samples
GET /samples/{id}/tests
GET /orders/{id}/results
```

## Swagger Documentation

Start the application:

```bash
python3 app.py
```

Then open:

```text
http://127.0.0.1:5000/docs
```

Swagger UI allows API endpoints to be viewed and tested directly in the browser.

## Installation

Clone the repository:

```bash
git clone https://github.com/ouladsaiady/lims-api.git
cd lims-api
```

Create a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file:

```text
DATABASE_URL=mysql+pymysql://YOUR_USER:YOUR_PASSWORD@localhost/lims_db
```

Start the application:

```bash
python3 app.py
```

## Automated Tests

Run:

```bash
pytest -q
```

Current test suite:

```text
12 passed
```

GitHub Actions automatically runs the test suite whenever code is pushed to the `main` branch.

## Project Purpose

This project was created to practice building a real-world REST API backed by a relational database and to model a simplified laboratory information management workflow.
