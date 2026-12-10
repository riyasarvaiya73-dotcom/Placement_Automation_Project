
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from database import get_db
from models import Job, Student, Notification
from schemas import (
    JobResponse,
    JobCreate,
    JobUpdate,
    JobPartialUpdate
)

from utils import (
    calculate_skill_match,
    get_match_category,
    get_recommendation
)


router = APIRouter(
    tags=["Jobs"]
)


@router.get("/jobs")
def get_all_jobs(
    company: str | None = Query(default=None),
    location: str | None = Query(default=None),
    role: str | None = Query(default=None),
    is_active: bool | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db)
):
    # Validate search filters
    if company is not None and not company.strip():
        raise HTTPException(
            status_code=422,
            detail="Company search cannot be empty"
        )

    if location is not None and not location.strip():
        raise HTTPException(
            status_code=422,
            detail="Location search cannot be empty"
        )

    if role is not None and not role.strip():
        raise HTTPException(
            status_code=422,
            detail="Role search cannot be empty"
        )

    # Remove unnecessary spaces
    if company is not None:
        company = company.strip()

    if location is not None:
        location = location.strip()

    if role is not None:
        role = role.strip()

    # Build query
    query = db.query(Job)

    if company:
        query = query.filter(
            Job.company.ilike(f"%{company}%")
        )

    if location:
        query = query.filter(
            Job.location.ilike(f"%{location}%")
        )

    if role:
        query = query.filter(
            Job.role.ilike(f"%{role}%")
        )

    if is_active is not None:
        query = query.filter(
            Job.is_active == is_active
        )

    # Count matching jobs
    total = query.count()

    # Apply pagination
    jobs = (
        query
        .order_by(Job.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    return {
        "total_jobs": total,
        "skip": skip,
        "limit": limit,
        "jobs": [
            JobResponse.model_validate(job)
            for job in jobs
        ]
    }
@router.post("/jobs")
def create_job(
    request: Request,
    job: JobCreate,
    db: Session = Depends(get_db)
):
    if request.session.get("is_admin") is not True:
        raise HTTPException(
            status_code=403,
            detail="Only admins can create jobs"
        )

    new_job = Job(
        company=job.company,
        role=job.role,
        package=job.package,
        location=job.location,
        skills=job.skills,
        eligibility=job.eligibility,
        required_cgpa=job.required_cgpa,
        max_active_backlogs=job.max_active_backlogs,
        is_active=True
    )

    try:
        db.add(new_job)
        db.flush()

        students = db.query(Student).all()

        for student in students:
            is_cgpa_eligible = (
                student.cgpa >= new_job.required_cgpa
            )

            is_backlog_eligible = (
                new_job.max_active_backlogs is None
                or student.active_backlogs <= new_job.max_active_backlogs
            )

            if is_cgpa_eligible and is_backlog_eligible:
                skill_match = calculate_skill_match(
                    student.skills.split(","),
                    new_job.skills
                )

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

        db.commit()
        db.refresh(new_job)

        return new_job

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Database error while creating job"
        )

    
#updating job
@router.put("/jobs/{job_id}")
def update_job(
    job_id: int,
    request: Request,
    updated_data: JobUpdate,
    db: Session = Depends(get_db)
):
    # Check admin authorization
    if request.session.get("is_admin") is not True:
        raise HTTPException(
            status_code=403,
            detail="Only admins can update jobs"
        )

    # Find job
    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    try:
        # Update job fields
        job.company = updated_data.company
        job.role = updated_data.role
        job.package = updated_data.package
        job.location = updated_data.location
        job.skills = updated_data.skills
        job.eligibility = updated_data.eligibility
        job.required_cgpa = updated_data.required_cgpa
        job.max_active_backlogs = updated_data.max_active_backlogs

        # Save changes
        db.commit()
        db.refresh(job)

        return {
            "message": "Job updated successfully",
            "job": JobResponse.model_validate(job)
        }

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Database error while updating job"
        )

#deleting job
@router.delete("/jobs/{job_id}")
def delete_job(
    request: Request,
    job_id: int,
    db: Session = Depends(get_db)
):
    # Admin authorization
    if request.session.get("is_admin") is not True:
        raise HTTPException(
            status_code=403,
            detail="Only admins can delete jobs"
        )

    # Find job
    job = db.query(Job).filter(
        Job.id == job_id
    ).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    try:
        # Delete job
        db.delete(job)

        # Save changes
        db.commit()

        return {
            "message": "Job deleted successfully"
        }

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Database error while deleting job"
        )

#Partial Update Job
@router.patch("/jobs/{job_id}")
def partial_update_job(
    request: Request,
    job_id: int,
    updated_data: JobPartialUpdate,
    db: Session = Depends(get_db)
):
    # Admin authorization
    if request.session.get("is_admin") is not True:
        raise HTTPException(
            status_code=403,
            detail="Only admins can partially update jobs"
        )

    # Find job
    job = db.query(Job).filter(
        Job.id == job_id
    ).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    # Get only provided fields
    update_data = updated_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No fields provided for update"
        )

    try:
        # Apply partial updates
        for key, value in update_data.items():
            setattr(job, key, value)

        # Save changes
        db.commit()
        db.refresh(job)

        return {
            "message": "Job updated successfully",
            "job": JobResponse.model_validate(job)
        }

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Database error while partially updating job"
        )

@router.get("/eligible-jobs")
def get_eligible_jobs(
    cgpa: float = Query(..., ge=0, le=10),
    skills: str = Query(..., min_length=1),
    active_backlogs: int = Query(..., ge=0),
    db: Session = Depends(get_db)
):
    # Validate skills
    if not skills.strip():
        raise HTTPException(
            status_code=422,
            detail="Skills cannot be empty or contain only spaces"
        )


    student_skills = [
    skill.strip()
    for skill in skills.split(",")
    if skill.strip()
   ]

    if not student_skills:
        raise HTTPException(
            status_code=422,
            detail="Please provide at least one valid skill"
        )

    # Step 1: Fetch all active jobs
    active_jobs = db.query(Job).filter(
        Job.is_active.is_(True)
    ).all()

    results = []

    # Step 2: Check every active job
    for job in active_jobs:
        reasons = []

        # Step 3: Check CGPA
        if cgpa < job.required_cgpa:
            reasons.append(
                f"Required CGPA is {job.required_cgpa}, "
                f"but your CGPA is {cgpa}"
            )

        # Step 4: Check active backlogs
        if (
            job.max_active_backlogs is not None
            and active_backlogs > job.max_active_backlogs
        ):
            reasons.append(
                f"Maximum allowed active backlogs: "
                f"{job.max_active_backlogs}, "
                f"but you have {active_backlogs}"
            )

        # Step 5: Decide eligibility
        if reasons:
            eligibility_status = "Not Eligible"
        else:
            eligibility_status = "Eligible"

        # Step 6: Calculate skill match
        student_skills = [
            skill.strip()
            for skill in skills.split(",")
            if skill.strip()
        ]

        match_percentage = calculate_skill_match(
            student_skills,
            job.skills
        )

        match_category = get_match_category(match_percentage)
        recommendation = get_recommendation(match_category)

        results.append({
            "job": JobResponse.model_validate(job),
            "eligibility": eligibility_status,
            "reasons": reasons,
            "skill_match": match_percentage,
            "match_category": match_category,
            "recommendation": recommendation
        })

    # Step 7: Sort by skill match
    results.sort(
        key=lambda item: item["skill_match"],
        reverse=True
    )

    eligible_count = sum(
        1 for item in results
        if item["eligibility"] == "Eligible"
    )

    return {
        "student_cgpa": cgpa,
        "student_skills": student_skills,
        "student_active_backlogs": active_backlogs,
        "total_active_jobs": len(active_jobs),
        "eligible_jobs_count": eligible_count,
        "not_eligible_jobs_count": len(results) - eligible_count,
        "jobs": results
    }