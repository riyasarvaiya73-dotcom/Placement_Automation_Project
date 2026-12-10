
import os
import logging

from datetime import datetime
from contextlib import asynccontextmanager

from dotenv import load_dotenv

from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from database import SessionLocal
from models import Job, Student, Notification

from utils import calculate_skill_match
from automation import track_placement_jobs

from routers import (
    admin,
    student,
    application,
    notification,
    job,
    automation as automation_router,
    auth
)


# Load environment variables
load_dotenv()

logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)


# Automatic placement job scanner
async def automatic_job_scan():

    db = SessionLocal()

    try:

        jobs = await track_placement_jobs()

        saved_count = 0
        skipped_count = 0
        notification_count = 0

        for job_data in jobs:

            company = job_data["company"].strip()
            role = job_data["role"].strip()

            # Check whether job already exists
            existing_job = db.query(Job).filter(
                func.lower(func.trim(Job.company)) == company.lower(),
                func.lower(func.trim(Job.role)) == role.lower()
            ).first()

            if existing_job:
                skipped_count += 1
                continue

            # Create new job
            new_job = Job(
            company=company,
            role=role,
            package=job_data["package"],
            location=job_data["location"],
            skills=job_data["skills"],
            eligibility=job_data["eligibility"],
            required_cgpa=job_data["required_cgpa"],
            max_active_backlogs=job_data["max_active_backlogs"],
            is_active=True
        )
            db.add(new_job)

            # Generate database ID
            db.flush()

            # Get active, non-admin students
            students = db.query(Student).filter(
                Student.is_active.is_(True),
                Student.is_admin.is_(False)
            ).all()

            for student in students:

                # Check CGPA eligibility
                is_cgpa_eligible = (
                    (student.cgpa or 0) >= new_job.required_cgpa
                )

                # Check backlog eligibility
                is_backlog_eligible = (
                    new_job.max_active_backlogs is None
                    or (student.active_backlogs or 0)
                    <= new_job.max_active_backlogs
                )

                if not is_cgpa_eligible or not is_backlog_eligible:
                    continue

                # Calculate skill match
                skill_match = calculate_skill_match(
                    (student.skills or "").split(","),
                    new_job.skills or ""
                )

                # Require at least one matching skill
                if skill_match <= 0:
                    continue

                # Create notification
                notification = Notification(
                    student_id=student.id,
                    job_id=new_job.id,
                    message=(
                        f"New eligible job: {new_job.role} "
                        f"at {new_job.company}. "
                        f"Your skill match is {skill_match}%."
                    )
                )

                db.add(notification)

                notification_count += 1

            saved_count += 1

        # Save all changes
        db.commit()

        logger.info("Automatic scanning completed!")
        logger.info("New jobs: %s", saved_count)
        logger.info("Skipped jobs: %s", skipped_count)
        logger.info("Notifications created: %s", notification_count)

    except Exception:

        db.rollback()

        logger.exception("Automatic job scanning failed")

    finally:

        db.close()


# Scheduler configuration
scheduler = AsyncIOScheduler()


# FastAPI lifespan
@asynccontextmanager
async def lifespan(app: FastAPI):

    scheduler.add_job(
        automatic_job_scan,
        trigger="interval",
        minutes=30,
        id="automatic_job_scan",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        next_run_time=datetime.now()
    )

    scheduler.start()

    logger.info("Automatic job scanner started!")

    yield

    scheduler.shutdown(wait=False)

    logger.info("Automatic job scanner stopped.")


# Create FastAPI application
app = FastAPI(lifespan=lifespan)


# Register routers
app.include_router(admin.router)
app.include_router(student.router)
app.include_router(application.router)
app.include_router(notification.router)
app.include_router(job.router)
app.include_router(automation_router.router)
app.include_router(auth.router)


# Session management
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv(
        "SESSION_SECRET_KEY",
        "development-only-change-this-secret"
    )
)
