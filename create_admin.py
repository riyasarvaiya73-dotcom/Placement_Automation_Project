
from getpass import getpass

from pwdlib import PasswordHash

from database import SessionLocal
from models import Student


password_hasher = PasswordHash.recommended()


def create_admin():

    db = SessionLocal()

    try:
        print("\n===== CREATE ADMIN ACCOUNT =====")

        name = input("Enter admin name: ").strip()
        email = input("Enter admin email: ").strip().lower()
        password = getpass("Enter admin password: ")
        confirm_password = getpass("Confirm admin password: ")

        if not name or not email or not password:
            print("All fields are required.")
            return

        if password != confirm_password:
            print("Passwords do not match.")
            return

        existing_admin = db.query(Student).filter(
            Student.email == email
        ).first()

        if existing_admin:
            print("An account with this email already exists.")
            return

        hashed_password = password_hasher.hash(password)

        admin = Student(
            name=name,
            email=email,
            cgpa=0.0,
            skills="",
            active_backlogs=0,
            password_hash=hashed_password,
            is_admin=True
        )

        db.add(admin)
        db.commit()

        print("\nAdmin account created successfully!")

    except Exception as e:
        db.rollback()
        print("Error creating admin:", e)

    finally:
        db.close()


if __name__ == "__main__":
    create_admin()
