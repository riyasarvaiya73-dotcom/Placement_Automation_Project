
# Placement Automation System

## Overview

The Placement Automation System is a web-based application designed to simplify and automate the college placement process.

The system helps students discover eligible placement opportunities, apply for jobs, track application statuses, and receive notifications about new placement drives.

It also provides administrators with tools to manage students, job postings, applications, and placement activities.

The system includes automated job scanning using Playwright and placement notice text extraction using OCR technology.


## Features

### 1. Student Module
- Student registration and login
- Student profile management
- View eligible placement opportunities
- Apply for placement drives
- Track application status
- Receive placement notifications
- Mark notifications as read

### 2. Admin Module
- Admin authentication
- Dashboard with placement statistics
- Manage student records
- Manage job postings
- Activate and deactivate jobs
- Manage student applications
- View company performance analytics
- View job analytics
- Monitor student eligibility

### 3. Automation Module
- Automated placement job scanning using Playwright
- Extract placement details from notices using OCR
- Automatic job eligibility matching
- Duplicate job prevention
- Generate notifications for eligible students

### 4. Backend Features
- RESTful APIs using FastAPI
- Database management using SQLAlchemy
- Database migrations using Alembic
- Authentication and access control
- Application and notification management



## Technologies Used

### Programming Language
- Python

### Backend Framework
- FastAPI

### Frontend
- HTML
- CSS
- JavaScript
- Jinja2 Templates

### Database
- SQLite
- SQLAlchemy ORM
- Alembic (Database Migrations)

### Automation
- Playwright (Automated Job Scanning)

### OCR
- Tesseract OCR
- Pytesseract
- Pillow

### Authentication and Security
- Session-based Authentication
- Password Hashing

### Development Tools
- Visual Studio Code
- Swagger UI
- Git
- GitHub



## Project Architecture

The Placement Automation System follows a modular architecture that separates frontend, backend, database, and automation responsibilities.

### 1. Frontend Layer
- Built using HTML, CSS, JavaScript, and Jinja2.
- Provides interfaces for students and administrators.
- Communicates with backend endpoints to retrieve and update information.

### 2. Backend Layer
- Developed using FastAPI.
- Handles business logic, authentication, and API requests.
- Uses separate routers to organize application functionality.

### 3. Database Layer
- SQLite stores student, job, application, and notification data.
- SQLAlchemy handles database operations.
- Alembic manages database schema migrations.

### 4. Automation Layer
- Playwright automates browser-based placement job scanning.
- Tesseract OCR extracts text from uploaded placement notices.
- Extracted placement information supports the placement management workflow.

### Application Flow

1. Students and administrators interact with the frontend.
2. Frontend requests are processed by FastAPI.
3. Backend performs business logic and database operations.
4. SQLAlchemy communicates with SQLite.
5. Automation components scan placement opportunities and extract notice information.
6. Relevant placement updates and notifications are made available through the application.


## Project Structure

```text
Placement_Automation_Project/
|
+-- migrations/
|   +-- versions/
|   +-- env.py
|   +-- script.py.mako
|
+-- routers/
|   +-- __init__.py
|   +-- admin.py
|   +-- application.py
|   +-- auth.py
|   +-- automation.py
|   +-- job.py
|   +-- notification.py
|   +-- student.py
|
+-- templates/
|   +-- admin_applications.html
|   +-- admin_automation.html
|   +-- admin_dashboard.html
|   +-- admin_jobs.html
|   +-- admin_login.html
|   +-- admin_students.html
|   +-- dashboard.html
|   +-- login.html
|   +-- profile.html
|   +-- register.html
|   +-- student_applications.html
|
+-- .dockerignore
+-- .gitignore
+-- alembic.ini
+-- automation.py
+-- compose.yaml
+-- create_admin.py
+-- database.py
+-- Dockerfile
+-- JOB_EXTRACTOR.py
+-- main.py
+-- models.py
+-- OCR_SERVICE.py
+-- README.md
+-- requirements.txt
+-- run.py
+-- schemas.py
+-- security.py
+-- update_existing_jobs.py
+-- utils.py
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/riyasarvaiya73-dotcom/Placement_Automation_Project.git```

### 2. Navigate to the Project Directory

```bash
cd Placement_Automation_Project
```

### 3. Create a Virtual Environment

```bash
python -m venv .venv
```

### 4. Activate the Virtual Environment

Windows:

```bash
.venv\Scripts\activate
```

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

### 6. Configure Environment Variables

Create a `.env` file in the project root directory.

Configure the following environment variables:

| Variable | Description |
|---|---|
| `SESSION_SECRET_KEY` | Secret key used for session security |
| `PLACEMENT_SCANNER_EMAIL` | Email used by automated placement scanning |
| `PLACEMENT_SCANNER_PASSWORD` | Password used by automated placement scanning |
| `DATABASE_URL` | Optional database connection URL; defaults to the application's configured SQLite database |
| `TESSERACT_CMD` | Optional path to the Tesseract OCR executable |

For Docker Compose, the database URL is configured to use the persistent SQLite database at `/app/data/placement.db`.

Configure scanner credentials using an existing registered student account.

Never commit `.env` files, passwords, or secret keys to GitHub.

### 7. Initialize the Database

Apply database migrations:

       alembic upgrade head


### 8. Run the Application

python run.py


### 9. Access the Application

Open your browser and visit:


http://127.0.0.1:8000


## Running with Docker

The application can be containerized and executed using Docker and Docker Compose.

### Prerequisites

- Docker Desktop installed and running.
- Docker Compose.

### 1. Clone the Repository

```bash
git clone https://github.com/riyasarvaiya73-dotcom/Placement_Automation_Project.git
cd Placement_Automation_Project
```

### 2. Configure Environment Variables

Create a `.env` file in the project root directory.

Configure the required environment variables:

- `SESSION_SECRET_KEY`
- `PLACEMENT_SCANNER_EMAIL`
- `PLACEMENT_SCANNER_PASSWORD`

Configure additional variables when required by your environment.

Never commit `.env` files, passwords, or secret keys to GitHub.

### 3. Build the Docker Image

```bash
docker compose build
```

### 4. Initialize the Database

Run database migrations:

```bash
docker compose run --rm placement-app alembic upgrade head
```

### 5. Start the Application

```bash
docker compose up -d
```

### 6. Access the Application

Application:

```text
http://localhost:8000
```

API documentation:

```text
http://localhost:8000/docs
```

### 7. View Container Logs

```bash
docker compose logs -f placement-app
```

### 8. Stop the Application

```bash
docker compose down
```

### Database Persistence

Docker Compose uses a named volume (`placement-data`) to persist the SQLite database.

The database remains available when the application container is stopped or recreated.

**Important:** Running `docker compose down -v` removes the named volume and its database data. Use it only when you intentionally want to delete that data.



## API Documentation

The project uses FastAPI to provide RESTful APIs for managing placement activities.

Interactive API documentation is available through Swagger UI.

### Swagger UI

```text
http://127.0.0.1:8000/docs
```

### API Modules

The APIs are organized into separate routers:

- Authentication APIs
- Student APIs
- Admin APIs
- Job APIs
- Application APIs
- Notification APIs
- Automation and OCR APIs

Swagger UI allows developers to:

- View available API endpoints.
- Understand request parameters and response schemas.
- Execute API requests.
- Test API functionality interactively.


## Database Design

The application uses SQLite as its relational database and SQLAlchemy ORM for database operations.

### Main Database Tables

#### 1. Students
Stores student details, including name, email, CGPA, skills, active backlogs, and password hash.

#### 2. Jobs
Stores placement information, including company, role, package, location, required skills, CGPA eligibility, and backlog criteria.

#### 3. Applications
Maintains the relationship between students and jobs. Tracks application status and application date.

#### 4. Notifications
Stores notifications generated for students about relevant placement opportunities.

### Database Relationships

- One student can have multiple applications.
- One job can receive applications from multiple students.
- Each application belongs to a student and a job.
- One student can receive multiple notifications.

### Database Migrations

Alembic is used to manage database schema changes and maintain migration history.
