
import os
import tempfile
from pathlib import Path

#import pytesseract
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile
)
from sqlalchemy.orm import Session

from database import get_db
from models import Job, Student, Notification, AutomationLog

# Import the Playwright scanner from the ROOT automation.py
from automation import track_placement_jobs

from OCR_SERVICE import (
    extract_text_from_image,
    extract_text_from_pdf
)

from JOB_EXTRACTOR import (
    extract_job_details,
    validate_job_details
)

from utils import calculate_skill_match

from routers.admin import get_current_admin


# Tesseract configuration
#pytesseract.pytesseract.tesseract_cmd = (
    #r"C:\Program Files\Tesseract-OCR\tesseract.exe"
#)


router = APIRouter(tags=["Automation"])


# --------------------------------------------------
# AUTOMATION LOG HELPER
# --------------------------------------------------

def add_automation_log(db, activity_type, message, status):

    log = AutomationLog(
        activity_type=activity_type,
        message=message,
        status=status
    )

    db.add(log)
    return log


# --------------------------------------------------
# 1. PLAYWRIGHT JOB SCANNER
# --------------------------------------------------

@router.get("/scan-jobs")
async def scan_jobs(db: Session = Depends(get_db),
                    admin: Student = Depends(get_current_admin)):

    try:
        jobs = await track_placement_jobs()

        saved_count = 0
        skipped_count = 0

        for job in jobs:

            existing_job = db.query(Job).filter(
                Job.company == job["company"],
                Job.role == job["role"]
            ).first()

            if existing_job:
                skipped_count += 1
                continue

            new_job = Job(
                company=job["company"],
                role=job["role"],
                package=job["package"],
                location=job["location"],
                skills=job["skills"],
                eligibility=job["eligibility"],
                required_cgpa=job["required_cgpa"],
                is_active=True
            )

            db.add(new_job)
            saved_count += 1

        add_automation_log(
            db=db,
            activity_type="Job Scanner",
            message=(
                f"Scanner completed. "
                f"Total extracted: {len(jobs)}, "
                f"New jobs saved: {saved_count}, "
                f"Duplicates skipped: {skipped_count}"
            ),
            status="Success"
        )

        db.commit()

        return {
            "message": "Job scanning completed",
            "total_extracted": len(jobs),
            "saved": saved_count,
            "skipped": skipped_count
        }

    except Exception as e:

        db.rollback()

        try:
            add_automation_log(
                db=db,
                activity_type="Job Scanner",
                message=f"Scanner failed: {str(e)}",
                status="Failed"
            )
            db.commit()

        except Exception:
            db.rollback()

        raise HTTPException(
            status_code=500,
            detail=f"Job scanning failed: {str(e)}"
        )


# --------------------------------------------------
# 2. OCR PLACEMENT NOTICE EXTRACTION
# --------------------------------------------------


@router.post("/extract-placement-notice")
async def extract_placement_notice(
    file: UploadFile | None = File(None),
    save: bool = Form(False),

    # Admin-reviewed job details
    company: str | None = Form(None),
    role: str | None = Form(None),
    package: str | None = Form(None),
    location: str | None = Form(None),
    skills: str | None = Form(None),
    required_cgpa: float | None = Form(None),
    max_active_backlogs: int | None = Form(None),
    eligibility_percentage: float | None = Form(None),

    db: Session = Depends(get_db),
    admin: Student = Depends(get_current_admin)
):

    temp_path = None

    try:

        # ==========================================
        # PART 1: EXTRACT AND PREVIEW
        # ==========================================

        if not save:

            if file is None:
                raise HTTPException(
                    status_code=400,
                    detail="Please upload a placement notice."
                )

            # Validate file extension
            allowed_extensions = {
                ".pdf", ".png", ".jpg", ".jpeg"
            }

            file_extension = Path(
                file.filename or ""
            ).suffix.lower()

            if file_extension not in allowed_extensions:
                raise HTTPException(
                    status_code=400,
                    detail="Only PDF, PNG, JPG and JPEG files are allowed"
                )

            # Read uploaded file
            file_content = await file.read()

            if not file_content:
                raise HTTPException(
                    status_code=400,
                    detail="Uploaded file is empty"
                )

            # Maximum file size: 10 MB
            if len(file_content) > 10 * 1024 * 1024:
                raise HTTPException(
                    status_code=413,
                    detail="File size must be 10 MB or less"
                )

            # Temporarily save uploaded file
            with tempfile.NamedTemporaryFile(
                delete=False,
                suffix=file_extension
            ) as temp_file:

                temp_file.write(file_content)
                temp_path = temp_file.name

            # Extract text
            if file_extension == ".pdf":
                extracted_text = extract_text_from_pdf(temp_path)
            else:
                extracted_text = extract_text_from_image(temp_path)

            print("\n===== OCR EXTRACTED TEXT =====")
            print(repr(extracted_text))
            print("==============================\n")

            # Extract job details
            job_details = extract_job_details(extracted_text)

            validation_errors = validate_job_details(job_details)

            # Log preview
            add_automation_log(
                db=db,
                activity_type="OCR Extraction",
                message=(
                    f"OCR extracted placement notice. "
                    f"Company: {job_details.get('company') or 'Not detected'}, "
                    f"Role: {job_details.get('role') or 'Not detected'}. "
                    "Waiting for admin review."
                ),
                status="Needs Review" if validation_errors else "Preview"
            )

            db.commit()

            # Always show preview so admin can correct missing details
            return {
                "message": "Extraction completed. Please review the details.",
                "is_valid": True,
                "preview": True,
                "saved": False,
                "errors": validation_errors,
                "job_details": job_details
            }

        # ==========================================
        # PART 2: SAVE ADMIN-REVIEWED DETAILS
        # ==========================================

        job_details = {
            "company": (company or "").strip(),
            "role": (role or "").strip(),
            "package": (package or "").strip(),
            "location": (location or "").strip(),
            "skills": (skills or "").strip(),
            "required_cgpa": required_cgpa,
            "max_active_backlogs": max_active_backlogs,
            "eligibility_percentage": eligibility_percentage
        }

        # Required fields
        required_fields = [
            "company",
            "role",
            "package",
            "location",
            "skills"
        ]

        missing_fields = [
            field for field in required_fields
            if not job_details[field]
        ]

        if missing_fields:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Please provide all required fields: "
                    + ", ".join(missing_fields)
                )
            )

        # Validate numeric requirements
        validation_errors = validate_job_details(job_details)

        if validation_errors:
            raise HTTPException(
                status_code=400,
                detail="; ".join(validation_errors)
            )

        # ==========================================
        # PART 3: DUPLICATE CHECK
        # ==========================================

        existing_job = db.query(Job).filter(
            Job.company == job_details["company"],
            Job.role == job_details["role"],
            Job.location == job_details["location"]
        ).first()

        if existing_job:

            add_automation_log(
                db=db,
                activity_type="OCR Extraction",
                message=(
                    f"Duplicate placement notice detected: "
                    f"{job_details['company']} - "
                    f"{job_details['role']}. "
                    f"Existing Job ID: {existing_job.id}"
                ),
                status="Skipped"
            )

            db.commit()

            return {
                "message": "This placement job already exists",
                "is_valid": True,
                "saved": False,
                "job_id": existing_job.id
            }

        # ==========================================
        # PART 4: GENERATE ELIGIBILITY DESCRIPTION
        # ==========================================

        eligibility_parts = []

        if job_details["eligibility_percentage"] is not None:
            eligibility_parts.append(
                f"Minimum aggregate: "
                f"{job_details['eligibility_percentage']}%"
            )

        if job_details["required_cgpa"] is not None:
            eligibility_parts.append(
                f"Minimum CGPA: {job_details['required_cgpa']}"
            )

        if job_details["max_active_backlogs"] is not None:
            eligibility_parts.append(
                f"Maximum Backlogs: "
                f"{job_details['max_active_backlogs']}"
            )

        eligibility = (
            ", ".join(eligibility_parts)
            if eligibility_parts
            else "Eligibility not specified"
        )

        # ==========================================
        # PART 5: CREATE JOB
        # ==========================================

        new_job = Job(
            company=job_details["company"],
            role=job_details["role"],
            package=job_details["package"],
            location=job_details["location"],
            skills=job_details["skills"],
            eligibility=eligibility,
            required_cgpa=job_details["required_cgpa"],
            max_active_backlogs=job_details["max_active_backlogs"],
            is_active=True
        )

        db.add(new_job)

        # Generate job ID
        db.flush()

        # ==========================================
        # PART 6: GENERATE STUDENT NOTIFICATIONS
        # ==========================================

        students = db.query(Student).all()

        notifications_created = 0

        for student in students:

            # If CGPA is not specified, don't filter by CGPA
            is_cgpa_eligible = (
                new_job.required_cgpa is None
                or student.cgpa >= new_job.required_cgpa
            )

            # If backlog requirement is not specified,
            # don't filter by backlogs
            is_backlog_eligible = (
                new_job.max_active_backlogs is None
                or (student.active_backlogs or 0)
                <= new_job.max_active_backlogs
            )

            if is_cgpa_eligible and is_backlog_eligible:

                skill_match = calculate_skill_match(
                    (student.skills or "").split(","),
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
                notifications_created += 1

        # ==========================================
        # PART 7: AUTOMATION LOG AND COMMIT
        # ==========================================

        add_automation_log(
            db=db,
            activity_type="OCR Extraction",
            message=(
                f"Placement job saved successfully: "
                f"{new_job.company} - {new_job.role}. "
                f"Job ID: {new_job.id}. "
                f"Notifications generated: {notifications_created}"
            ),
            status="Success"
        )

        db.commit()
        db.refresh(new_job)

        return {
            "message": "Placement notice processed successfully",
            "is_valid": True,
            "saved": True,
            "job_id": new_job.id,
            "errors": [],
            "notifications_created": notifications_created,
            "job_details": job_details
        }

    except Exception:
        db.rollback()
        raise

    finally:

        # Remove temporary file
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)

        if file is not None:
            await file.close()

# --------------------------------------------------
# 3. AUTOMATION LOGS
# --------------------------------------------------

@router.get("/automation-logs")
def get_automation_logs(
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db),
    admin: Student = Depends(get_current_admin)
):

    logs = (
        db.query(AutomationLog)
        .order_by(AutomationLog.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    return {
        "total": db.query(AutomationLog).count(),
        "logs": [
            {
                "id": log.id,
                "activity_type": log.activity_type,
                "message": log.message,
                "status": log.status,
                "created_at": log.created_at
            }
            for log in logs
        ]
    }
