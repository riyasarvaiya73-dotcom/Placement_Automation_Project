
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.exc import SQLAlchemyError

from database import get_db
from models import Application, Student, Job
from schemas import ApplicationStatusUpdate


router = APIRouter(
    tags=["Applications"]
)


# --------------------------------------------------
# 1. APPLY FOR A JOB
# --------------------------------------------------

@router.post("/student/applications/{job_id}")
def apply_for_job(
    request: Request,
    job_id: int,
    db: Session = Depends(get_db)
):
    # Check student login
    student_id = request.session.get("student_id")

    if not student_id:
        raise HTTPException(
            status_code=401,
            detail="Please log in first"
        )

    # Check student exists
    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    # Check job exists
    job = db.query(Job).filter(
        Job.id == job_id
    ).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    # Check whether job is active
    if not job.is_active:
        raise HTTPException(
            status_code=400,
            detail="This job is no longer active"
        )

    # Check CGPA eligibility
    if student.cgpa < job.required_cgpa:
        raise HTTPException(
            status_code=400,
            detail=f"Minimum CGPA required is {job.required_cgpa}"
        )

    # Check active backlogs
    if (
        job.max_active_backlogs is not None
        and student.active_backlogs > job.max_active_backlogs
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Maximum allowed active backlogs is "
                f"{job.max_active_backlogs}"
            )
        )

    # Check duplicate application
    existing_application = db.query(Application).filter(
        Application.student_id == student_id,
        Application.job_id == job_id
    ).first()

    if existing_application:
        raise HTTPException(
            status_code=400,
            detail="Already applied for this job"
        )

    # Create application
    new_application = Application(
        student_id=student_id,
        job_id=job_id,
        status="Applied"
    )

    try:
        db.add(new_application)
        db.commit()
        db.refresh(new_application)

        return {
            "message": "Application submitted successfully",
            "application_id": new_application.id,
            "student_id": new_application.student_id,
            "job_id": new_application.job_id,
            "status": new_application.status
        }

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Database error while submitting application"
        )


# --------------------------------------------------
# 2. GET ALL APPLICATIONS (ADMIN ONLY)
# --------------------------------------------------

@router.get("/applications")
def get_applications(
    request: Request,
    db: Session = Depends(get_db)
):
    # Admin authorization
    if request.session.get("is_admin") is not True:
        raise HTTPException(
            status_code=403,
            detail="Only admins can view all applications"
        )

    # Fetch all applications
    applications = db.query(Application).order_by(
        Application.id.desc()
    ).all()

    # Collect related IDs
    student_ids = {
        application.student_id
        for application in applications
    }

    job_ids = {
        application.job_id
        for application in applications
    }

    # Fetch students in one query
    students = db.query(Student).filter(
        Student.id.in_(student_ids)
    ).all()

    # Fetch jobs in one query
    jobs = db.query(Job).filter(
        Job.id.in_(job_ids)
    ).all()

    # Create lookup dictionaries
    student_map = {
        student.id: student
        for student in students
    }

    job_map = {
        job.id: job
        for job in jobs
    }

    result = []

    # Build response
    for application in applications:

        student = student_map.get(application.student_id)
        job = job_map.get(application.job_id)

        result.append({
            "application_id": application.id,
            "student_id": application.student_id,
            "student_name": student.name if student else None,
            "student_email": student.email if student else None,
            "job_id": application.job_id,
            "company": job.company if job else None,
            "role": job.role if job else None,
            "package": job.package if job else None,
            "status": application.status,
            "applied_at": application.applied_at
        })

    return {
        "total_applications": len(result),
        "applications": result
    }


# --------------------------------------------------
# 3. GET STUDENT APPLICATIONS
# --------------------------------------------------

@router.get("/students/{student_id}/applications")
def get_student_applications(
    student_id: int,
    request: Request,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=5, ge=1, le=100),
    db: Session = Depends(get_db)
):

    # Check authorization
    is_admin = request.session.get("is_admin") is True
    logged_in_student_id = request.session.get("student_id")

    if not is_admin and not logged_in_student_id:
        raise HTTPException(
            status_code=401,
            detail="Please log in first"
        )

    if not is_admin and logged_in_student_id != student_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot access another student's applications"
        )

    # Check student exists
    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    # Count total applications
    total_applications = db.query(Application).filter(
        Application.student_id == student_id
    ).count()

    # Calculate pagination
    skip = (page - 1) * limit

    # Fetch paginated applications with related jobs
    applications = db.query(Application).options(
        selectinload(Application.job)
    ).filter(
        Application.student_id == student_id
    ).order_by(
        Application.id.desc()
    ).offset(skip).limit(limit).all()

    result = []

    for application in applications:

        job = application.job

        result.append({
            "application_id": application.id,
            "job_id": job.id if job else application.job_id,
            "company": job.company if job else None,
            "role": job.role if job else None,
            "package": job.package if job else None,
            "status": application.status,
            "applied_at": application.applied_at
        })

    # Calculate total pages
    total_pages = max(
        1,
        (total_applications + limit - 1) // limit
    )

    return {
        "student_id": student.id,
        "student_name": student.name,
        "total_applications": total_applications,
        "current_page": page,
        "limit": limit,
        "total_pages": total_pages,
        "has_previous": page > 1,
        "has_next": page < total_pages,
        "applications": result
    }


# --------------------------------------------------
# 4. UPDATE APPLICATION STATUS (ADMIN ONLY)
# --------------------------------------------------

@router.patch("/applications/{application_id}")
def update_application_status(
    application_id: int,
    updated_data: ApplicationStatusUpdate,
    request: Request,
    db: Session = Depends(get_db)
):

    # Admin authorization
    if request.session.get("is_admin") is not True:
        raise HTTPException(
            status_code=403,
            detail="Only admins can update application status"
        )

    # Find application
    application = db.query(Application).filter(
        Application.id == application_id
    ).first()

    if not application:
        raise HTTPException(
            status_code=404,
            detail="Application not found"
        )

    try:
        # Update status
        application.status = updated_data.status

        db.commit()
        db.refresh(application)

        return {
            "message": "Application status updated successfully",
            "application_id": application.id,
            "status": application.status
        }

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Database error while updating application status"
        )
