
from fastapi import (
    APIRouter,
    Depends,
    Form,
    HTTPException,
    Query,
    Request
)
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from database import get_db
from models import Student, Job, Application, Notification
from security import verify_password
from schemas import (
    JobCreate,
    JobPartialUpdate,
    JobActivationUpdate
)


router = APIRouter(
    prefix="/admin",
    tags=["Admin"]
)

templates = Jinja2Templates(directory="templates")


# --------------------------------------------------
# ADMIN AUTHENTICATION
# --------------------------------------------------

def get_current_admin(
    request: Request,
    db: Session = Depends(get_db)
):
    admin_id = request.session.get("admin_id")

    if not admin_id or request.session.get("is_admin") is not True:
        raise HTTPException(
            status_code=401,
            detail="Admin login required"
        )

    admin = db.query(Student).filter(
        Student.id == admin_id,
        Student.is_admin.is_(True)
    ).first()

    if not admin or not admin.is_active:
        request.session.clear()

        raise HTTPException(
            status_code=403,
            detail="Admin access denied"
        )

    return admin


def get_admin_skill_sets(student: Student, job: Job):
    """Return normalized student and required skill sets."""

    student_skills = {
        skill.strip().lower()
        for skill in (student.skills or "").split(",")
        if skill.strip()
    }

    required_skills = {
        skill.strip().lower()
        for skill in (job.skills or "").split(",")
        if skill.strip()
    }

    return student_skills, required_skills


def check_student_job_eligibility(student: Student, job: Job):
    """
    Use the same eligibility rules as the student dashboard:
    CGPA, active backlogs, and at least one matching required skill.
    """

    reasons = []

    cgpa_eligible = (
        job.required_cgpa is None
        or student.cgpa >= job.required_cgpa
    )

    backlog_eligible = (
        job.max_active_backlogs is None
        or student.active_backlogs <= job.max_active_backlogs
    )

    student_skills, required_skills = get_admin_skill_sets(
        student,
        job
    )

    matched_skills = student_skills.intersection(
        required_skills
    )

    skills_eligible = (
        not required_skills
        or bool(matched_skills)
    )

    if not cgpa_eligible:
        reasons.append(
            f"Required CGPA is {job.required_cgpa}, "
            f"but student has {student.cgpa}"
        )

    if not backlog_eligible:
        reasons.append(
            f"Maximum allowed backlogs: {job.max_active_backlogs}, "
            f"but student has {student.active_backlogs}"
        )

    if not skills_eligible:
        reasons.append(
            "Student does not have any of the required skills"
        )

    return (
        cgpa_eligible and backlog_eligible and skills_eligible,
        reasons
    )


# --------------------------------------------------
# ADMIN PAGE ROUTES
# --------------------------------------------------

@router.get("/login-page")
def admin_login_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="admin_login.html",
        context={}
    )


@router.get("/students-page")
def admin_students_page(
    request: Request,
    admin: Student = Depends(get_current_admin)
):
    return templates.TemplateResponse(
        request=request,
        name="admin_students.html",
        context={}
    )


@router.get("/jobs-page")
def admin_jobs_page(
    request: Request,
    admin: Student = Depends(get_current_admin)
):
    return templates.TemplateResponse(
        request=request,
        name="admin_jobs.html",
        context={}
    )


@router.get("/applications-page")
def admin_applications_page(
    request: Request,
    admin: Student = Depends(get_current_admin)
):
    return templates.TemplateResponse(
        request=request,
        name="admin_applications.html",
        context={}
    )


@router.get("/dashboard-page")
def admin_dashboard_page(
    request: Request,
    admin: Student = Depends(get_current_admin)
):
    return templates.TemplateResponse(
        request=request,
        name="admin_dashboard.html",
        context={
            "admin": admin
        }
    )


@router.get("/automation-page")
def admin_automation_page(
    request: Request,
    admin: Student = Depends(get_current_admin)
):
    return templates.TemplateResponse(
        request=request,
        name="admin_automation.html",
        context={
            "admin": admin
        }
    )


# --------------------------------------------------
# ADMIN LOGIN
# --------------------------------------------------

@router.post("/login")
def admin_login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    admin = db.query(Student).filter(
        Student.email == email.strip()
    ).first()

    if (
        not admin
        or not admin.is_admin
        or not admin.password_hash
        or not admin.is_active
        or not verify_password(password, admin.password_hash)
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid admin email or password"
        )

    # Start a clean admin session
    request.session.clear()

    request.session["admin_id"] = admin.id
    request.session["admin_name"] = admin.name
    request.session["is_admin"] = True

    return RedirectResponse(
        url="/admin/dashboard-page",
        status_code=303
    )


# --------------------------------------------------
# ADMIN PROFILE
# --------------------------------------------------

@router.get("/profile")
def admin_profile(
    admin: Student = Depends(get_current_admin)
):
    return {
        "message": "Protected admin profile",
        "id": admin.id,
        "name": admin.name,
        "email": admin.email,
        "is_admin": admin.is_admin
    }


# --------------------------------------------------
# ADMIN DASHBOARD ANALYTICS
# --------------------------------------------------

@router.get("/dashboard")
def admin_dashboard(
    admin: Student = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    # ----------------------------------------------
    # BASIC COUNTS
    # ----------------------------------------------

    total_students = db.query(Student).filter(
        Student.is_admin.is_(False)
    ).count()

    students_applied = db.query(
        Application.student_id
    ).distinct().count()

    students_shortlisted = db.query(
        Application.student_id
    ).filter(
        Application.status == "Shortlisted"
    ).distinct().count()

    students_rejected = db.query(
        Application.student_id
    ).filter(
        Application.status == "Rejected"
    ).distinct().count()

    students_not_applied = max(
        total_students - students_applied,
        0
    )

    student_success_percentage = (
        round(
            (students_shortlisted / students_applied) * 100,
            2
        )
        if students_applied > 0
        else 0
    )

    total_jobs = db.query(Job).count()

    active_jobs = db.query(Job).filter(
        Job.is_active.is_(True)
    ).count()

    total_applications = db.query(Application).count()

    shortlisted_applications = db.query(
        Application
    ).filter(
        Application.status == "Shortlisted"
    ).count()

    rejected_applications = db.query(
        Application
    ).filter(
        Application.status == "Rejected"
    ).count()

    applied_applications = db.query(
        Application
    ).filter(
        Application.status == "Applied"
    ).count()

    total_notifications = db.query(Notification).count()

    # ----------------------------------------------
    # JOB-WISE APPLICATION ANALYTICS
    # ----------------------------------------------

    job_wise_applications = db.query(
        Job.id,
        Job.company,
        Job.role,
        func.count(Application.id).label("total_applications")
    ).outerjoin(
        Application,
        Application.job_id == Job.id
    ).group_by(
        Job.id,
        Job.company,
        Job.role
    ).all()

    job_status_data = db.query(
        Application.job_id,
        Application.status,
        func.count(Application.id).label("count")
    ).group_by(
        Application.job_id,
        Application.status
    ).all()

    job_status_lookup = {}

    for job_id, status, count in job_status_data:
        if job_id not in job_status_lookup:
            job_status_lookup[job_id] = {
                "shortlisted": 0,
                "rejected": 0,
                "applied": 0
            }

        if status == "Shortlisted":
            job_status_lookup[job_id]["shortlisted"] = count

        elif status == "Rejected":
            job_status_lookup[job_id]["rejected"] = count

        elif status == "Applied":
            job_status_lookup[job_id]["applied"] = count

    job_analytics = []

    for job_id, company, role, total in job_wise_applications:
        status_counts = job_status_lookup.get(
            job_id,
            {
                "shortlisted": 0,
                "rejected": 0,
                "applied": 0
            }
        )

        shortlisted = status_counts["shortlisted"]
        rejected = status_counts["rejected"]
        applied = status_counts["applied"]

        shortlisted_percentage = (
            round((shortlisted / total) * 100, 2)
            if total > 0
            else 0
        )

        job_analytics.append({
            "job_id": job_id,
            "company": company,
            "role": role,
            "total_applications": total,
            "shortlisted": shortlisted,
            "rejected": rejected,
            "applied": applied,
            "shortlisted_percentage": shortlisted_percentage
        })

    # ----------------------------------------------
    # COMPANY-WISE APPLICATION ANALYTICS
    # ----------------------------------------------

    company_status_data = db.query(
        Job.company,
        Application.status,
        func.count(Application.id).label("count")
    ).outerjoin(
        Application,
        Application.job_id == Job.id
    ).group_by(
        Job.company,
        Application.status
    ).all()

    company_performance_lookup = {}

    for company, status, count in company_status_data:
        if company not in company_performance_lookup:
            company_performance_lookup[company] = {
                "company": company,
                "total_applications": 0,
                "shortlisted": 0,
                "rejected": 0,
                "applied": 0
            }

        if status is not None:
            data = company_performance_lookup[company]
            data["total_applications"] += count

            if status == "Shortlisted":
                data["shortlisted"] += count

            elif status == "Rejected":
                data["rejected"] += count

            elif status == "Applied":
                data["applied"] += count

    company_performance = []

    for company_data in company_performance_lookup.values():
        total = company_data["total_applications"]
        shortlisted = company_data["shortlisted"]

        company_data["shortlisting_percentage"] = (
            round((shortlisted / total) * 100, 2)
            if total > 0
            else 0
        )

        company_performance.append(company_data)

    company_analytics = [
        {
            "company": company["company"],
            "total_applications": company["total_applications"]
        }
        for company in company_performance
    ]

    # ----------------------------------------------
    # APPLICATION STATUS PERCENTAGES
    # ----------------------------------------------

    if total_applications > 0:
        shortlisted_percentage = round(
            (shortlisted_applications / total_applications) * 100,
            2
        )

        rejected_percentage = round(
            (rejected_applications / total_applications) * 100,
            2
        )

        applied_percentage = round(
            (applied_applications / total_applications) * 100,
            2
        )

    else:
        shortlisted_percentage = 0
        rejected_percentage = 0
        applied_percentage = 0

    # ----------------------------------------------
    # DATE-WISE APPLICATION ANALYTICS
    # ----------------------------------------------

    date_wise_data = db.query(
        func.date(Application.applied_at).label("application_date"),
        func.count(Application.id).label("total")
    ).filter(
        Application.applied_at.isnot(None)
    ).group_by(
        func.date(Application.applied_at)
    ).order_by(
        func.date(Application.applied_at)
    ).all()

    date_wise_applications = [
        {
            "date": str(application_date),
            "total_applications": total
        }
        for application_date, total in date_wise_data
    ]

    # ----------------------------------------------
    # MONTHLY APPLICATION ANALYTICS
    # ----------------------------------------------

    monthly_data = db.query(
        func.strftime(
            "%Y-%m",
            Application.applied_at
        ).label("application_month"),
        func.count(Application.id).label("total")
    ).filter(
        Application.applied_at.isnot(None)
    ).group_by(
        func.strftime("%Y-%m", Application.applied_at)
    ).order_by(
        func.strftime("%Y-%m", Application.applied_at)
    ).all()

    monthly_applications = [
        {
            "month": application_month,
            "total_applications": total
        }
        for application_month, total in monthly_data
    ]

    # ----------------------------------------------
    # STUDENT ELIGIBILITY ANALYTICS
    # ----------------------------------------------

    students = db.query(Student).filter(
        Student.is_admin.is_(False),
        Student.is_active.is_(True)
    ).all()

    active_jobs_list = db.query(Job).filter(
        Job.is_active.is_(True)
    ).all()

    student_eligibility_details = []

    eligible_students_count = 0
    not_eligible_students_count = 0

    for student in students:
        eligible_jobs = []
        not_eligible_jobs = []

        for job in active_jobs_list:
            is_eligible, reasons = check_student_job_eligibility(
                student,
                job
            )

            if is_eligible:
                eligible_jobs.append({
                    "job_id": job.id,
                    "company": job.company,
                    "role": job.role
                })

            else:
                not_eligible_jobs.append({
                    "job_id": job.id,
                    "company": job.company,
                    "role": job.role,
                    "reasons": reasons
                })

        student_is_eligible = len(eligible_jobs) > 0

        if student_is_eligible:
            eligible_students_count += 1
        else:
            not_eligible_students_count += 1

        student_eligibility_details.append({
            "student_id": student.id,
            "student_name": student.name,
            "cgpa": student.cgpa,
            "active_backlogs": student.active_backlogs,
            "eligibility": (
                "Eligible" if student_is_eligible else "Not Eligible"
            ),
            "eligible_jobs": eligible_jobs,
            "not_eligible_jobs": not_eligible_jobs
        })

    # ----------------------------------------------
    # FINAL DASHBOARD RESPONSE
    # ----------------------------------------------

    return {
        "message": "Admin dashboard statistics",
        "total_students": total_students,
        "total_jobs": total_jobs,
        "active_jobs": active_jobs,
        "total_applications": total_applications,
        "total_notifications": total_notifications,
        "shortlisted_applications": shortlisted_applications,
        "rejected_applications": rejected_applications,
        "applied_applications": applied_applications,
        "company_analytics": company_analytics,
        "company_performance": company_performance,
        "job_analytics": job_analytics,
        "date_wise_applications": date_wise_applications,
        "monthly_applications": monthly_applications,
        "shortlisted_percentage": shortlisted_percentage,
        "rejected_percentage": rejected_percentage,
        "applied_percentage": applied_percentage,
        "eligible_students_count": eligible_students_count,
        "not_eligible_students_count": not_eligible_students_count,
        "student_eligibility_details": student_eligibility_details,
        "students_applied": students_applied,
        "students_shortlisted": students_shortlisted,
        "students_rejected": students_rejected,
        "students_not_applied": students_not_applied,
        "student_success_percentage": student_success_percentage
    }


# --------------------------------------------------
# ADMIN APPLICATION MANAGEMENT
# --------------------------------------------------

@router.get("/applications")
def get_all_applications(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=5, ge=1, le=100),
    search: str = "",
    status: str = "All",
    company: str = "All",
    admin: Student = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    allowed_statuses = {
        "All",
        "Applied",
        "Shortlisted",
        "Rejected",
        "Not Applied"
    }

    if status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail="Invalid application status filter"
        )

    search = search.strip()

    query = db.query(Application).join(
        Student,
        Application.student_id == Student.id
    ).join(
        Job,
        Application.job_id == Job.id
    )

    # Global statistics before applying filters
    total_all = query.count()

    applied_count = query.filter(
        Application.status == "Applied"
    ).count()

    shortlisted_count = query.filter(
        Application.status == "Shortlisted"
    ).count()

    rejected_count = query.filter(
        Application.status == "Rejected"
    ).count()

    # Companies available in application records
    companies = [
        item[0]
        for item in db.query(Job.company).join(
            Application,
            Application.job_id == Job.id
        ).distinct().order_by(Job.company).all()
    ]

    # Search by student name or company
    if search:
        search_value = f"%{search}%"

        query = query.filter(
            Student.name.ilike(search_value)
            | Job.company.ilike(search_value)
        )

    # Status filter
    if status != "All":
        query = query.filter(
            Application.status == status
        )

    # Company filter
    if company != "All":
        query = query.filter(
            Job.company == company
        )

    total_applications = query.count()

    applications = query.options(
        joinedload(Application.student),
        joinedload(Application.job)
    ).order_by(
        Application.id.desc()
    ).offset(skip).limit(limit).all()

    return {
        "total_applications": total_applications,
        "statistics": {
            "total": total_all,
            "applied": applied_count,
            "shortlisted": shortlisted_count,
            "rejected": rejected_count
        },
        "companies": companies,
        "applications": [
            {
                "application_id": application.id,
                "student_id": application.student_id,
                "student_name": application.student.name,
                "student_email": application.student.email,
                "job_id": application.job_id,
                "company": application.job.company,
                "role": application.job.role,
                "status": application.status,
                "applied_at": application.applied_at
            }
            for application in applications
        ]
    }


@router.patch("/applications/{application_id}/status")
def update_application_status(
    application_id: int,
    status: str,
    admin: Student = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    allowed_statuses = [
        "Applied",
        "Shortlisted",
        "Rejected"
    ]

    if status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail="Invalid application status"
        )

    application = db.query(Application).filter(
        Application.id == application_id
    ).first()

    if not application:
        raise HTTPException(
            status_code=404,
            detail="Application not found"
        )

    if (
        application.status == "Rejected"
        and status == "Shortlisted"
    ):
        raise HTTPException(
            status_code=400,
            detail="Rejected applications cannot be shortlisted."
        )

    if application.status == status:
        return {
            "message": "Application already has this status",
            "application_id": application.id,
            "status": application.status
        }

    job = db.query(Job).filter(
        Job.id == application.job_id
    ).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Related job not found"
        )

    application.status = status

    # Create or update notification
    if status in ["Shortlisted", "Rejected"]:
        notification_message = (
            f"Your application for {job.role} at "
            f"{job.company} has been {status.lower()}."
        )

        existing_notification = db.query(Notification).filter(
            Notification.student_id == application.student_id,
            Notification.job_id == application.job_id
        ).first()

        if existing_notification:
            existing_notification.message = notification_message
            existing_notification.is_read = False

        else:
            new_notification = Notification(
                student_id=application.student_id,
                job_id=application.job_id,
                message=notification_message
            )

            db.add(new_notification)

    try:
        db.commit()
        db.refresh(application)

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to update application status"
        )

    return {
        "message": "Application status updated successfully",
        "application_id": application.id,
        "student_id": application.student_id,
        "status": application.status
    }


# --------------------------------------------------
# ADMIN STUDENT MANAGEMENT
# --------------------------------------------------

@router.get("/students")
def get_all_students(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=5, ge=1, le=100),
    search: str = "",
    cgpa: str = "all",
    backlog: str = "all",
    status: str = "all",
    admin: Student = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    # Validate CGPA filter
    cgpa_threshold = None

    if cgpa != "all":
        try:
            cgpa_threshold = float(cgpa)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=400,
                detail="CGPA filter must be a valid number"
            )

        if not 0 <= cgpa_threshold <= 10:
            raise HTTPException(
                status_code=400,
                detail="CGPA filter must be between 0 and 10"
            )

    if backlog not in {"all", "0", "1"}:
        raise HTTPException(
            status_code=400,
            detail="Invalid backlog filter"
        )

    if status not in {"all", "active", "inactive"}:
        raise HTTPException(
            status_code=400,
            detail="Invalid student status filter"
        )

    query = db.query(Student).filter(
        Student.is_admin.is_(False)
    )

    # Global statistics before filters
    total_all_students = query.count()

    eligible_students = query.filter(
        Student.cgpa >= 7,
        Student.active_backlogs == 0,
        Student.is_active.is_(True)
    ).count()

    zero_backlog_students = query.filter(
        Student.active_backlogs == 0
    ).count()

    high_cgpa_students = query.filter(
        Student.cgpa >= 8
    ).count()

    # Search by name or email
    search = search.strip()

    if search:
        search_value = f"%{search}%"

        query = query.filter(
            Student.name.ilike(search_value)
            | Student.email.ilike(search_value)
        )

    # CGPA filter
    if cgpa_threshold is not None:
        query = query.filter(
            Student.cgpa >= cgpa_threshold
        )

    # Backlog filter
    if backlog == "0":
        query = query.filter(
            Student.active_backlogs == 0
        )

    elif backlog == "1":
        query = query.filter(
            Student.active_backlogs > 0
        )

    # Account status filter
    if status == "active":
        query = query.filter(
            Student.is_active.is_(True)
        )

    elif status == "inactive":
        query = query.filter(
            Student.is_active.is_(False)
        )

    total_students = query.count()

    students = query.order_by(
        Student.id.desc()
    ).offset(skip).limit(limit).all()

    return {
        "total_students": total_students,
        "statistics": {
            "total": total_all_students,
            "eligible": eligible_students,
            "zero_backlogs": zero_backlog_students,
            "high_cgpa": high_cgpa_students
        },
        "students": [
            {
                "id": student.id,
                "name": student.name,
                "email": student.email,
                "cgpa": student.cgpa,
                "skills": student.skills,
                "active_backlogs": student.active_backlogs,
                "is_active": student.is_active
            }
            for student in students
        ]
    }


@router.patch("/students/{student_id}/status")
def update_student_status(
    student_id: int,
    is_active: bool,
    admin: Student = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    student = db.query(Student).filter(
        Student.id == student_id,
        Student.is_admin.is_(False)
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    student.is_active = is_active

    try:
        db.commit()
        db.refresh(student)

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to update student status"
        )

    return {
        "message": "Student status updated successfully",
        "student_id": student.id,
        "name": student.name,
        "is_active": student.is_active
    }


# --------------------------------------------------
# ADMIN LOGOUT
# --------------------------------------------------

@router.post("/logout")
def admin_logout(request: Request):
    request.session.clear()

    return {
        "message": "Admin logged out successfully"
    }


# --------------------------------------------------
# ADMIN JOB MANAGEMENT
# --------------------------------------------------

@router.post("/jobs")
def create_job(
    job_data: JobCreate,
    db: Session = Depends(get_db),
    admin: Student = Depends(get_current_admin)
):
    new_job = Job(
        company=job_data.company,
        role=job_data.role,
        package=job_data.package,
        location=job_data.location,
        skills=job_data.skills,
        eligibility=job_data.eligibility,
        required_cgpa=job_data.required_cgpa,
        max_active_backlogs=job_data.max_active_backlogs
    )

    try:
        db.add(new_job)
        db.commit()
        db.refresh(new_job)

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to create job"
        )

    return {
        "message": "Job created successfully",
        "job": {
            "id": new_job.id,
            "company": new_job.company,
            "role": new_job.role,
            "package": new_job.package,
            "location": new_job.location,
            "skills": new_job.skills,
            "eligibility": new_job.eligibility,
            "required_cgpa": new_job.required_cgpa,
            "max_active_backlogs": new_job.max_active_backlogs
        }
    }


@router.get("/jobs")
def get_all_jobs(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=5, ge=1, le=100),
    search: str = "",
    status: str = "all",
    db: Session = Depends(get_db),
    admin: Student = Depends(get_current_admin)
):
    if status not in {"all", "active", "inactive"}:
        raise HTTPException(
            status_code=400,
            detail="Invalid job status filter"
        )

    query = db.query(Job)

    # Search by company or role
    search = search.strip()

    if search:
        search_value = f"%{search}%"

        query = query.filter(
            Job.company.ilike(search_value)
            | Job.role.ilike(search_value)
        )

    # Filter by job status
    if status == "active":
        query = query.filter(
            Job.is_active.is_(True)
        )

    elif status == "inactive":
        query = query.filter(
            Job.is_active.is_(False)
        )

    total_jobs = query.count()

    # Global statistics
    total_all_jobs = db.query(Job).count()

    active_jobs = db.query(Job).filter(
        Job.is_active.is_(True)
    ).count()

    inactive_jobs = db.query(Job).filter(
        Job.is_active.is_(False)
    ).count()

    jobs = query.order_by(
        Job.id.desc()
    ).offset(skip).limit(limit).all()

    return {
        "total_jobs": total_jobs,
        "total_all_jobs": total_all_jobs,
        "active_jobs": active_jobs,
        "inactive_jobs": inactive_jobs,
        "jobs": [
            {
                "id": job.id,
                "company": job.company,
                "role": job.role,
                "package": job.package,
                "location": job.location,
                "skills": job.skills,
                "eligibility": job.eligibility,
                "required_cgpa": job.required_cgpa,
                "max_active_backlogs": job.max_active_backlogs,
                "is_active": job.is_active
            }
            for job in jobs
        ]
    }


@router.patch("/jobs/{job_id}")
def update_job(
    job_id: int,
    job_data: JobPartialUpdate,
    db: Session = Depends(get_db),
    admin: Student = Depends(get_current_admin)
):
    job = db.query(Job).filter(
        Job.id == job_id
    ).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    update_data = job_data.model_dump(
        exclude_unset=True
    )

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No fields provided for update"
        )

    for field, value in update_data.items():
        setattr(job, field, value)

    try:
        db.commit()
        db.refresh(job)

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to update job"
        )

    return {
        "message": "Job updated successfully",
        "job_id": job.id,
        "company": job.company,
        "role": job.role,
        "package": job.package,
        "location": job.location,
        "skills": job.skills,
        "eligibility": job.eligibility,
        "required_cgpa": job.required_cgpa,
        "max_active_backlogs": job.max_active_backlogs
    }


@router.patch("/jobs/{job_id}/status")
def update_job_status(
    job_id: int,
    activation_data: JobActivationUpdate,
    db: Session = Depends(get_db),
    admin: Student = Depends(get_current_admin)
):
    job = db.query(Job).filter(
        Job.id == job_id
    ).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    job.is_active = activation_data.is_active

    try:
        db.commit()
        db.refresh(job)

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to update job activation status"
        )

    return {
        "message": "Job activation status updated successfully",
        "job_id": job.id,
        "company": job.company,
        "role": job.role,
        "is_active": job.is_active
    }


@router.delete("/jobs/{job_id}")
def delete_job(
    job_id: int,
    db: Session = Depends(get_db),
    admin: Student = Depends(get_current_admin)
):
    job = db.query(Job).filter(
        Job.id == job_id
    ).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    applications_count = db.query(Application).filter(
        Application.job_id == job_id
    ).count()

    if applications_count > 0:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete job because applications exist"
        )

    notifications_count = db.query(Notification).filter(
        Notification.job_id == job_id
    ).count()

    if notifications_count > 0:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete job because notifications exist"
        )

    try:
        db.delete(job)
        db.commit()

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to delete job"
        )

    return {
        "message": "Job deleted successfully"
    }
