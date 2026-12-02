
from pathlib import Path
import os

from dotenv import load_dotenv
from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from database import engine, Base
import models

from routers import users, students

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is missing from .env")


# Create database tables
Base.metadata.create_all(bind=engine)


app = FastAPI(
    title="Student Management System",
    description=(
        "Student Registration, JWT Authentication, "
        "Google OAuth and Password Recovery API"
    ),
    version="2.0"
)


# Required for Authlib OAuth state/session handling
app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    same_site="lax",
    https_only=False  # Local development only
)


# Register routers
app.include_router(users.router)
app.include_router(students.router)


@app.get("/")
def home():
    return {
        "message": "Student Management System API is running"
    }
