# LIMS Platform

A multi-laboratory Laboratory Information Management System (LIMS) built with Python, Flask, SQLAlchemy, and MySQL.

LIMS Platform is an ongoing software development project designed to manage laboratory workflows, from patient registration and laboratory orders to sample tracking, testing, and result management.

The project currently provides a REST API backend with JWT authentication, multi-laboratory support, database migrations, automated testing, and API documentation.

**Project status:** Backend development in progress. React frontend and deployment are planned.

## Laboratory Workflow

The application models the following workflow:

```text
Patient → Order → Sample → Test → Result
```

### Sample Status

```text
RECEIVED → PROCESSING → TESTING → COMPLETED
```

### Test Status

```text
ORDERED → IN_PROGRESS → COMPLETED
```

### Result Status

```text
PRELIMINARY → FINAL
```

## Features

### Laboratory Management
- Multi-laboratory architecture
- Laboratory-specific patient data
- Data isolation between laboratories
- Laboratory and user database models

### Patient and Laboratory Workflow
- Patient management
- Laboratory order management
- Sample tracking
- Laboratory test management
- Test result management
- Workflow status validation
- Input validation
- Duplicate record protection

### Authentication and Audit Logging
- JWT-based authentication
- User authentication support
- Audit logging for tracked operations

### Database Management
- MySQL relational database
- SQLAlchemy ORM
- Database relationships
- Flask-Migrate and Alembic migrations

### Testing and Documentation
- Automated testing using pytest
- 50 passing backend tests locally
- Swagger / OpenAPI documentation
- GitHub Actions CI workflow

## Technology Stack

**Backend**
- Python
- Flask
- Flask-SQLAlchemy
- Flask-Migrate
- JWT authentication

**Database**
- MySQL
- PyMySQL
- SQLAlchemy
- Alembic

**Testing**
- pytest
- Postman
- GitHub Actions

**Documentation**
- Swagger / OpenAPI

**Planned Frontend**
- React
- JavaScript
- HTML / CSS

## Project Structure

```text
lims-platform/
├── app.py
├── test_app.py
├── requirements.txt
├── README.md
├── .gitignore
├── migrations/
│   ├── env.py
│   ├── alembic.ini
│   └── versions/
├── static/
│   └── swagger.json
└── .github/
    └── workflows/
        └── python-tests.yml
```

## Main API Endpoints

The API includes endpoints for managing patients, orders, samples, tests, and results.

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

### Relationship Endpoints

```text
GET /patients/{id}/orders
GET /orders/{id}/samples
GET /samples/{id}/tests
GET /orders/{id}/results
```

**Note:** Authentication requirements may apply to protected endpoints.

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/ouladsaiady/lims-platform.git
cd lims-platform
```

The repository is currently private, so GitHub access is required.

### 2. Create a Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file containing your local configuration:

```env
DATABASE_URL=mysql+pymysql://YOUR_USER:YOUR_PASSWORD@localhost/lims_db
TEST_DATABASE_URL=mysql+pymysql://YOUR_USER:YOUR_PASSWORD@localhost/lims_test_db
JWT_SECRET_KEY=REPLACE_WITH_A_SECURE_RANDOM_SECRET
```

Create the corresponding MySQL databases and configure database permissions before running migrations.

**Security:** Never commit `.env`, database passwords, JWT secrets, or real patient information to GitHub.

### 5. Apply Database Migrations

```bash
flask db upgrade
```

### 6. Start the Application

```bash
python3 app.py
```

## API Documentation

With the application running locally, open:

```text
http://127.0.0.1:5000/docs
```

Swagger UI provides interactive API documentation.

## Automated Testing

Run the backend test suite:

```bash
LIMS_TESTING=1 pytest -q
```

The application uses a separate test database when testing mode is enabled.

**Latest locally verified result:**

```text
50 passed
```

The project also includes a GitHub Actions workflow for automated testing.

## Database Migrations

Database schema changes are managed using Flask-Migrate and Alembic.

Useful commands:

```bash
flask db upgrade
flask db current
flask db check
```

The migration history includes the initial database schema, user and laboratory tables, and laboratory relationships.

## Development Roadmap

### Implemented
- [x] Flask REST API
- [x] MySQL database integration
- [x] Patient, order, sample, test, and result models
- [x] Workflow status validation
- [x] JWT authentication foundation
- [x] Multi-laboratory data isolation
- [x] Audit logging
- [x] Database migrations
- [x] Automated backend tests
- [x] Swagger documentation
- [x] GitHub repository and CI workflow

### Planned
- [ ] React frontend
- [ ] Login interface
- [ ] Laboratory dashboard
- [ ] Patient and order management screens
- [ ] Sample tracking interface
- [ ] Test and result management screens
- [ ] Role-based access control
- [ ] End-to-end testing
- [ ] Production deployment
- [ ] Security hardening and production validation

## Project Purpose

LIMS Platform is a software engineering portfolio project inspired by real laboratory operations.

Its purpose is to demonstrate REST API development, relational database design, authentication, multi-tenant architecture, automated testing, and laboratory workflow management.

The long-term goal is to develop a complete web-based laboratory management application.

**Current limitation:** This is a development project and is not validated or approved for managing real clinical patient information.