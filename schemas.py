from pydantic import BaseModel, ConfigDict, Field, EmailStr, field_validator
from typing import Literal

class JobResponse(BaseModel):
    id: int
    company: str
    role: str
    package: str
    location: str
    skills: str
    eligibility: str
    required_cgpa: float | None = None
    is_active: bool | None = None
    max_active_backlogs: int | None = None

    model_config = ConfigDict(from_attributes=True)

class JobCreate(BaseModel):
    company: str = Field(min_length=1)
    role: str = Field(min_length=1)
    package: str = Field(min_length=1)
    location: str = Field(min_length=1)
    skills: str = Field(min_length=1)
    eligibility: str = Field(min_length=1)
    required_cgpa: float = Field(ge=0, le=10)
    max_active_backlogs: int | None = Field(default=None, ge=0)

    @field_validator(
        "company", "role", "package",
        "location", "skills", "eligibility"
    )
    @classmethod
    def validate_not_blank(cls, value):
        if not value.strip():
            raise ValueError("This field cannot be empty or contain only spaces")
        return value.strip()  

class JobUpdate(BaseModel):
    company: str = Field(min_length=1)
    role: str = Field(min_length=1)
    package: str = Field(min_length=1)
    location: str = Field(min_length=1)
    skills: str = Field(min_length=1)
    eligibility: str = Field(min_length=1)
    required_cgpa: float = Field(ge=0, le=10)
    max_active_backlogs: int | None = Field(default=None, ge=0)

    @field_validator(
        "company", "role", "package",
        "location", "skills", "eligibility"
    )
    @classmethod
    def validate_not_blank(cls, value):
        if not value.strip():
            raise ValueError("This field cannot be empty or contain only spaces")
        return value.strip()

class JobPartialUpdate(BaseModel):
    company: str | None = Field(default=None, min_length=1)
    role: str | None = Field(default=None, min_length=1)
    package: str | None = Field(default=None, min_length=1)
    location: str | None = Field(default=None, min_length=1)
    skills: str | None = Field(default=None, min_length=1)
    eligibility: str | None = Field(default=None, min_length=1)
    required_cgpa: float | None = Field(default=None, ge=0, le=10)
    max_active_backlogs: int | None = Field(default=None, ge=0)

    @field_validator(
        "company", "role", "package",
        "location", "skills", "eligibility",
        "required_cgpa", "max_active_backlogs",
        mode="before"
    )
    @classmethod
    def reject_null_values(cls, value):
        if value is None:
            raise ValueError("Null values are not allowed")
        return value

    @field_validator(
        "company", "role", "package",
        "location", "skills", "eligibility",
        mode="before"
    )
    @classmethod
    def validate_not_blank(cls, value):
        if isinstance(value, str):
            value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty or contain only spaces")

        return value

class ApplicationStatusUpdate(BaseModel):
    status: Literal[
        "Not Applied",
        "Applied",
        "Shortlisted",
        "Rejected"
    ]       

class JobActivationUpdate(BaseModel):
    is_active: bool    


class StudentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8)
    cgpa: float = Field(ge=0, le=10)
    skills: str = Field(min_length=1)
    active_backlogs: int = Field(default=0, ge=0)

    @field_validator("name", "skills")
    @classmethod
    def validate_not_blank(cls, value):
        if not value.strip():
            raise ValueError("This field cannot be empty or contain only spaces")
        return value.strip()



class StudentPartialUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    email: EmailStr | None = None
    cgpa: float | None = Field(default=None, ge=0, le=10)
    skills: str | None = Field(default=None, min_length=1)
    active_backlogs: int | None = Field(default=None, ge=0)

    @field_validator(
        "name", "email", "cgpa", "skills", "active_backlogs",
        mode="before"
    )
    @classmethod
    def reject_null_values(cls, value):
        if value is None:
            raise ValueError("Null values are not allowed")
        return value

    @field_validator("name", "skills", mode="before")
    @classmethod
    def validate_not_blank(cls, value):
        if isinstance(value, str):
            value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty or contain only spaces")

        return value
