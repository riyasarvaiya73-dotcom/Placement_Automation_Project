
from fastapi import APIRouter, Request, Form, Depends
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from database import get_db
from models import Student
from security import verify_password


router = APIRouter(tags=["Authentication"])

templates = Jinja2Templates(directory="templates")


# 1. Home page
@router.get("/")
def home():
    return RedirectResponse(
        url="/login",
        status_code=303
    )


# 2. Login page
@router.get("/login")
def login_page(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={}
    )


# 3. Student login functionality
@router.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    # Normalize email
    email = username.strip().lower()

    # Find student using email
    student = db.query(Student).filter(
        Student.email == email,
        Student.is_admin.is_(False)
    ).first()

    # Validate student credentials and account status
    if (
        not student
        or not student.password_hash
        or not student.is_active
        or not verify_password(password, student.password_hash)
    ):
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={
                "error": "Invalid email or password"
            }
        )

    # Clear any previous session data
    request.session.clear()

    # Store logged-in student details
    request.session["student_id"] = student.id
    request.session["student"] = student.name

    # Redirect to student dashboard
    return RedirectResponse(
        url="/student/dashboard",
        status_code=303
    )


# 4. Logout
@router.get("/logout")
def logout(request: Request):

    # Clear session
    request.session.clear()

    return RedirectResponse(
        url="/login",
        status_code=303
    )
