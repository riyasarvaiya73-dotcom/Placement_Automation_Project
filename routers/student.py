
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from database import get_db
from models import Student, Job, Application, Notification
from schemas import StudentCreate, StudentPartialUpdate, JobResponse
from security import hash_password
from utils import (
    calculate_skill_match,
    get_match_category,
    get_recommendation
)


router = APIRouter(
    prefix="/student",
    tags=["Student"]
)

templates = Jinja2Templates(directory="templates")


# --------------------------------------------------
# Helper functions
# --------------------------------------------------

def get_authorized_student(
    student_id: int,
    request: Request,
    db: Session
):
    """
    Allow admins to access any student.
    Allow students to access only their own account.
    """
    is_admin = request.session.get("is_admin") is True

    if not is_admin:
        logged_in_student_id = request.session.get("student_id")

        if logged_in_student_id is None:
            raise HTTPException(
                status_code=401,
                detail="Please log in first"
            )

        if logged_in_student_id != student_id:
            raise HTTPException(
                status_code=403,
                detail="You cannot access another student's data"
            )

    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    if not is_admin and not student.is_active:
        request.session.clear()
        raise HTTPException(
            status_code=401,
            detail="Your account is inactive. Please contact the administrator"
        )

    return student


def get_logged_in_student(request: Request, db: Session):
    """
    Fetch the currently logged-in student for dashboard pages.
    Returns None when the session is invalid.
    """
    student_id = request.session.get("student_id")

    if not student_id:
        return None

    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student or not student.is_active:
        request.session.clear()
        return None

    return student


# --------------------------------------------------
# Student page routes
# --------------------------------------------------

@router.get("/register")
def register_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={}
    )


@router.get("/profile")
def profile_page(
    request: Request,
    db: Session = Depends(get_db)
):
    student = get_logged_in_student(request, db)

    if not student:
        return RedirectResponse("/login")

    return templates.TemplateResponse(
        request=request,
        name="profile.html",
        context={
            "student_id": student.id
        }
    )


@router.get("/applications")
def applications_page(
    request: Request,
    db: Session = Depends(get_db)
):
    student = get_logged_in_student(request, db)

    if not student:
        return RedirectResponse("/login")

    return templates.TemplateResponse(
        request=request,
        name="student_applications.html",
        context={
            "student_id": student.id
        }
    )


# --------------------------------------------------
# Student dashboard
# --------------------------------------------------

@router.get("/dashboard")
def dashboard(
    request: Request,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=5, ge=1, le=100),
    db: Session = Depends(get_db)
):
    student = get_logged_in_student(request, db)

    if not student:
        return RedirectResponse("/login")

    student_id = student.id

    # Count all active jobs
    total_active_jobs = db.query(Job).filter(
        Job.is_active.is_(True)
    ).count()

    # Calculate pagination
    skip = (page - 1) * limit

    active_jobs = db.query(Job).filter(
        Job.is_active.is_(True)
    ).order_by(
        Job.id.desc()
    ).offset(skip).limit(limit).all()

    total_pages = max(
        1,
        (total_active_jobs + limit - 1) // limit
    )

    # Prepare student skills once
    student_skills = {
        skill.strip().lower()
        for skill in (student.skills or "").split(",")
        if skill.strip()
    }

    # Check eligibility for each job
    for job in active_jobs:

        # CGPA eligibility
        cgpa_eligible = (
            job.required_cgpa is None
            or student.cgpa >= job.required_cgpa
        )

        # Backlog eligibility
        backlog_eligible = (
            job.max_active_backlogs is None
            or student.active_backlogs <= job.max_active_backlogs
        )

        # Skill eligibility
        required_skills = {
            skill.strip().lower()
            for skill in (job.skills or "").split(",")
            if skill.strip()
        }

        matched_skills = required_skills.intersection(student_skills)
        missing_skills = required_skills - student_skills

        skills_eligible = (
            len(matched_skills) > 0
            or len(required_skills) == 0
        )

        # Store skills for dashboard display
        job.matched_skills = sorted(matched_skills)
        job.missing_skills = sorted(missing_skills)

        # Final eligibility
        job.is_student_eligible = (
            cgpa_eligible
            and backlog_eligible
            and skills_eligible
        )

    # Total notifications
    total_notifications = db.query(Notification).filter(
        Notification.student_id == student_id
    ).count()

    # Unread notifications
    unread_count = db.query(Notification).filter(
        Notification.student_id == student_id,
        Notification.is_read.is_(False)
    ).count()

    # Latest five notifications
    latest_notifications = db.query(Notification).filter(
        Notification.student_id == student_id
    ).order_by(
        Notification.created_at.desc()
    ).limit(5).all()

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "student": student.name,
            "jobs": active_jobs,
            "total_notifications": total_notifications,
            "unread_count": unread_count,
            "student_id": student.id,
            "latest_notifications": latest_notifications,
            "total_active_jobs": total_active_jobs,
            "current_page": page,
            "total_pages": total_pages,
            "has_previous": page > 1,
            "has_next": page < total_pages
        }
    )


# --------------------------------------------------
# Student registration API
# --------------------------------------------------

@router.post("/students")
def register_student(
    student_data: StudentCreate,
    db: Session = Depends(get_db)
):
    # Check whether email already exists
    existing_student = db.query(Student).filter(
        Student.email == student_data.email
    ).first()

    if existing_student:
        raise HTTPException(
            status_code=400,
            detail="Student with this email already exists"
        )

    # Hash password before storing it
    hashed_password = hash_password(student_data.password)

    new_student = Student(
        name=student_data.name,
        email=student_data.email,
        password_hash=hashed_password,
        cgpa=student_data.cgpa,
        skills=student_data.skills,
        active_backlogs=student_data.active_backlogs
    )

    try:
        db.add(new_student)
        db.commit()
        db.refresh(new_student)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A student with this email may already exist"
        )

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to register student due to a database error"
        )

    return {
        "message": "Student registered successfully",
        "student": {
            "id": new_student.id,
            "name": new_student.name,
            "email": new_student.email,
            "cgpa": new_student.cgpa,
            "skills": new_student.skills,
            "active_backlogs": new_student.active_backlogs
        }
    }


# --------------------------------------------------
# Get student profile
# --------------------------------------------------

@router.get("/students/{student_id}")
def get_student(
    student_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    student = get_authorized_student(
        student_id,
        request,
        db
    )

    return {
        "id": student.id,
        "name": student.name,
        "email": student.email,
        "cgpa": student.cgpa,
        "skills": student.skills,
        "active_backlogs": student.active_backlogs
    }


# --------------------------------------------------
# Update student profile
# --------------------------------------------------

@router.patch("/students/{student_id}")
def update_student(
    student_id: int,
    request: Request,
    updated_data: StudentPartialUpdate,
    db: Session = Depends(get_db)
):
    student = get_authorized_student(
        student_id,
        request,
        db
    )

    # Get only fields supplied by the client
    update_data = updated_data.model_dump(
        exclude_unset=True
    )

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No fields provided for update"
        )

    # Check whether the new email belongs to another student
    if "email" in update_data:
        existing_student = db.query(Student).filter(
            Student.email == update_data["email"],
            Student.id != student_id
        ).first()

        if existing_student:
            raise HTTPException(
                status_code=400,
                detail="Email already registered"
            )

    # Apply updates
    for key, value in update_data.items():
        setattr(student, key, value)

    try:
        db.commit()
        db.refresh(student)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="The update conflicts with an existing record"
        )

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to update student due to a database error"
        )

    return {
        "message": "Student profile updated successfully",
        "student": {
            "id": student.id,
            "name": student.name,
            "email": student.email,
            "cgpa": student.cgpa,
            "skills": student.skills,
            "active_backlogs": student.active_backlogs
        }
    }


# --------------------------------------------------
# Get eligible jobs for a student
# --------------------------------------------------

@router.get("/students/{student_id}/eligible-jobs")
def get_student_eligible_jobs(
    student_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    student = get_authorized_student(
        student_id,
        request,
        db
    )

    # Prepare student skills
    student_skill_list = [
        skill.strip()
        for skill in (student.skills or "").split(",")
        if skill.strip()
    ]

    student_skills = {
        skill.lower()
        for skill in student_skill_list
    }

    # Fetch active jobs
    active_jobs = db.query(Job).filter(
        Job.is_active.is_(True)
    ).all()

    results = []

    for job in active_jobs:

        reasons = []

        # Check CGPA
        if (
            job.required_cgpa is not None
            and student.cgpa < job.required_cgpa
        ):
            reasons.append(
                f"Required CGPA is {job.required_cgpa}, "
                f"but your CGPA is {student.cgpa}"
            )

        # Check active backlogs
        if (
            job.max_active_backlogs is not None
            and student.active_backlogs > job.max_active_backlogs
        ):
            reasons.append(
                f"Maximum allowed active backlogs: "
                f"{job.max_active_backlogs}, "
                f"but you have {student.active_backlogs}"
            )

        # Check required skills
        required_skills = {
            skill.strip().lower()
            for skill in (job.skills or "").split(",")
            if skill.strip()
        }

        matched_skills = required_skills.intersection(
            student_skills
        )

        if required_skills and not matched_skills:
            reasons.append(
                "You do not have any of the required skills for this job"
            )

        eligibility_status = (
            "Not Eligible" if reasons else "Eligible"
        )

        # Calculate skill match percentage
        match_percentage = calculate_skill_match(
            student_skill_list,
            job.skills or ""
        )

        match_category = get_match_category(
            match_percentage
        )

        recommendation = get_recommendation(
            match_category
        )

        results.append({
            "job": JobResponse.model_validate(job),
            "eligibility": eligibility_status,
            "reasons": reasons,
            "skill_match": match_percentage,
            "match_category": match_category,
            "recommendation": recommendation
        })

    # Sort by skill match, highest first
    results.sort(
        key=lambda item: item["skill_match"],
        reverse=True
    )

    eligible_count = sum(
        1
        for item in results
        if item["eligibility"] == "Eligible"
    )

    return {
        "student_id": student.id,
        "student_name": student.name,
        "student_cgpa": student.cgpa,
        "student_skills": student_skill_list,
        "student_active_backlogs": student.active_backlogs,
        "total_active_jobs": len(active_jobs),
        "eligible_jobs_count": eligible_count,
        "not_eligible_jobs_count": len(results) - eligible_count,
        "jobs": results
    }


# --------------------------------------------------
# Student dashboard summary
# --------------------------------------------------

@router.get("/students/{student_id}/dashboard-summary")
def get_student_dashboard_summary(
    student_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    student = get_authorized_student(
        student_id,
        request,
        db
    )

    # Count applications by status
    total_applications = db.query(Application).filter(
        Application.student_id == student_id
    ).count()

    applied = db.query(Application).filter(
        Application.student_id == student_id,
        Application.status == "Applied"
    ).count()

    shortlisted = db.query(Application).filter(
        Application.student_id == student_id,
        Application.status == "Shortlisted"
    ).count()

    rejected = db.query(Application).filter(
        Application.student_id == student_id,
        Application.status == "Rejected"
    ).count()

    not_applied = db.query(Application).filter(
        Application.student_id == student_id,
        Application.status == "Not Applied"
    ).count()

    # Get month-wise submitted application counts
    monthly_results = db.query(
        func.strftime(
            "%Y-%m",
            Application.applied_at
        ).label("month"),
        func.count(Application.id).label("count")
    ).filter(
        Application.student_id == student_id,
        Application.status != "Not Applied"
    ).group_by(
        func.strftime(
            "%Y-%m",
            Application.applied_at
        )
    ).order_by(
        func.strftime(
            "%Y-%m",
            Application.applied_at
        )
    ).all()

    monthly_applications = [
        {
            "month": month,
            "count": count
        }
        for month, count in monthly_results
    ]

    return {
        "student_id": student.id,
        "student_name": student.name,
        "total_applications": total_applications,
        "applied": applied,
        "shortlisted": shortlisted,
        "rejected": rejected,
        "not_applied": not_applied,
        "monthly_applications": monthly_applications
    }
