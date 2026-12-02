
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import User, Student
from schemas import StudentResponse, StudentUpdate
from auth import get_current_user, require_role

router = APIRouter(
    prefix="/students",
    tags=["Students"]
)


# Get logged-in student's profile
@router.get("/me", response_model=StudentResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    if not current_user.student:
        raise HTTPException(
            status_code=404,
            detail="Student profile not found"
        )

    return current_user.student


# Update logged-in student's profile
@router.put("/me", response_model=StudentResponse)
def update_my_profile(
    updated_data: StudentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    student = current_user.student

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student profile not found"
        )

    data = updated_data.model_dump(exclude_unset=True)

    for key, value in data.items():
        setattr(student, key, value)

    db.commit()
    db.refresh(student)

    return student


# Admin: Get all students
@router.get("/", response_model=list[StudentResponse])
def get_all_students(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin"))
):
    return db.query(Student).all()


# Admin: Delete a student
@router.delete("/{student_id}")
def delete_student(
    student_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role("admin"))
):
    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    db.delete(student)
    db.commit()

    return {"message": "Student deleted successfully"}
