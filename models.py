from sqlalchemy import Column, Integer, String, Float, Boolean
from database import Base
from sqlalchemy import ForeignKey, DateTime, UniqueConstraint
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    company = Column(String(100))
    role = Column(String(100))
    package = Column(String(50))
    location = Column(String(100))
    skills = Column(String(255))
    eligibility = Column(String(100))
    required_cgpa = Column(Float)
    is_active = Column(Boolean, default=True)
    max_active_backlogs = Column(Integer, nullable=True)

    applications = relationship(
    "Application",
    back_populates="job"
    )
    notifications = relationship(
    "Notification",
    back_populates="job"
    )

class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)

    job_id = Column(Integer, ForeignKey("jobs.id"))

    status = Column(String(50), default="Not Applied")

    applied_at = Column(
        DateTime,
        server_default=func.now()
    )
    student_id = Column(
    Integer,
    ForeignKey("students.id"),
    nullable=False
    )

    student = relationship(
    "Student",
    back_populates="applications"
    )

    job = relationship(
    "Job",
    back_populates="applications"
    )


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100), nullable=False)

    email = Column(String(150), unique=True, index=True, nullable=False)

    cgpa = Column(Float, nullable=False)

    skills = Column(String(500), nullable=False)

    active_backlogs = Column(Integer, default=0)    

    password_hash = Column(String(255), nullable=True)

    is_admin = Column(Boolean, default=False, nullable=False)

    is_active = Column(Boolean, default=True, nullable=False)

    applications = relationship(
    "Application",
    back_populates="student"
    )
    notifications = relationship(
    "Notification",
    back_populates="student"
    )


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)

    student_id = Column(
        Integer,
        ForeignKey("students.id"),
        nullable=False
    )

    job_id = Column(
        Integer,
        ForeignKey("jobs.id"),
        nullable=False
    )

    message = Column(String(500), nullable=False)

    is_read = Column(Boolean, default=False)

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    student = relationship(
        "Student",
        back_populates="notifications"
    )

    job = relationship(
        "Job",
        back_populates="notifications"
    )

    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "job_id",
            name="unique_student_job_notification"
        ),
    )


class AutomationLog(Base):
    __tablename__ = "automation_logs"

    id = Column(Integer, primary_key=True, index=True)

    activity_type = Column(String(50), nullable=False)

    message = Column(String(500), nullable=False)

    status = Column(String(30), nullable=False)

    created_at = Column(
        DateTime,
        server_default=func.now()
    )
