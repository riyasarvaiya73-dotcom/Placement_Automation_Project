
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from database import get_db
from models import Notification, Student


router = APIRouter(
    tags=["Notifications"]
)


# Helper: verify logged-in student
def get_logged_in_student(
    request: Request,
    db: Session
):
    student_id = request.session.get("student_id")

    if not student_id:
        raise HTTPException(
            status_code=401,
            detail="Please login first"
        )

    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=401,
            detail="Invalid student session. Please login again"
        )

    return student


# 1. Get student notifications
@router.get("/students/{student_id}/notifications")
def get_student_notifications(
    student_id: int,
    request: Request,
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    unread_only: bool = Query(False),
    db: Session = Depends(get_db)
):
    student = get_logged_in_student(request, db)

    # Verify ownership
    if student_id != student.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot access another student's notifications"
        )

    # Base notification query
    query = db.query(Notification).filter(
        Notification.student_id == student.id
    )

    # Apply unread filter
    if unread_only:
        query = query.filter(
            Notification.is_read.is_(False)
        )

    # Count notifications matching the current filter
    total_notifications = query.count()

    # Count all unread notifications
    unread_count = db.query(Notification).filter(
        Notification.student_id == student.id,
        Notification.is_read.is_(False)
    ).count()

    # Fetch paginated notifications
    notifications = query.order_by(
        Notification.created_at.desc()
    ).offset(skip).limit(limit).all()

    return {
        "student_id": student.id,
        "total_notifications": total_notifications,
        "skip": skip,
        "limit": limit,
        "unread_count": unread_count,
        "notifications": notifications
    }


# 2. Mark notification as read
@router.patch("/notifications/{notification_id}/read")
def mark_notification_as_read(
    notification_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    student = get_logged_in_student(request, db)

    # Find notification belonging to this student
    notification = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.student_id == student.id
    ).first()

    if not notification:
        raise HTTPException(
            status_code=404,
            detail="Notification not found"
        )

    # Mark notification as read
    notification.is_read = True

    try:
        db.commit()
        db.refresh(notification)

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Failed to update notification"
        )

    return {
        "message": "Notification marked as read",
        "notification": notification
    }


# 3. Get unread notification count
@router.get("/students/{student_id}/notifications/unread-count")
def get_unread_notification_count(
    student_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    student = get_logged_in_student(request, db)

    # Verify ownership
    if student_id != student.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot access another student's notifications"
        )

    # Count unread notifications
    unread_count = db.query(Notification).filter(
        Notification.student_id == student.id,
        Notification.is_read.is_(False)
    ).count()

    return {
        "student_id": student.id,
        "unread_count": unread_count
    }
