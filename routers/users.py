
import os
import secrets
import hashlib
import smtplib

from pathlib import Path
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from urllib.parse import urlencode

import jwt

from authlib.integrations.starlette_client import OAuth
from dotenv import load_dotenv

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import get_db
from models import User, Student, AuthToken
from schemas import (
    UserRegister,
    UserLogin,
    UserResponse,
    TokenResponse,
    RefreshRequest,
    LogoutRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    GoogleExchangeRequest
)
from auth import hash_password, verify_password, create_access_token


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"

# Load environment variables from the project's .env file
load_dotenv(dotenv_path=ENV_FILE)

FRONTEND_URL = os.getenv(
    "FRONTEND_URL",
    "http://localhost:8501"
).strip()

REFRESH_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

RESET_MINUTES = 15
GOOGLE_CODE_MINUTES = 2

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()

GOOGLE_REDIRECT_URI = os.getenv(
    "GOOGLE_REDIRECT_URI",
    "http://127.0.0.1:8000/auth/google/callback"
).strip()

router = APIRouter(tags=["Authentication"])


# --------------------------------------------------
# GOOGLE OAUTH CONFIGURATION
# --------------------------------------------------

oauth = OAuth()

oauth.register(
    name="google",
    client_id=GOOGLE_CLIENT_ID or None,
    client_secret=GOOGLE_CLIENT_SECRET or None,
    server_metadata_url=(
        "https://accounts.google.com/.well-known/openid-configuration"
    ),
    client_kwargs={
        "scope": "openid email profile"
    }
)

# --------------------------------------------------
# TOKEN HELPERS
# --------------------------------------------------

def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_random_token() -> str:
    return secrets.token_urlsafe(48)


def save_auth_token(
    db: Session,
    user_id: int,
    raw_token: str,
    token_type: str,
    expires_at: datetime
):
    record = AuthToken(
        user_id=user_id,
        token_hash=hash_token(raw_token),
        token_type=token_type,
        expires_at=expires_at,
        revoked=False
    )

    db.add(record)
    return record


def issue_tokens(db: Session, user: User):
    now = datetime.now(timezone.utc)

    refresh_token = create_random_token()

    refresh_expiry = now + timedelta(days=REFRESH_DAYS)

    save_auth_token(
        db=db,
        user_id=user.id,
        raw_token=refresh_token,
        token_type="refresh",
        expires_at=refresh_expiry
    )

    access_token = create_access_token(user.id)

    db.commit()
    db.refresh(user)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": user
    }



def send_reset_email(email: str, reset_link: str):
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_email = os.getenv("SMTP_EMAIL")
    smtp_password = os.getenv("SMTP_PASSWORD")

    if not smtp_email or not smtp_password:
        raise RuntimeError(
            "SMTP_EMAIL or SMTP_PASSWORD is missing from .env"
        )

    message = EmailMessage()
    message["Subject"] = "Student Management System - Password Reset"
    message["From"] = smtp_email
    message["To"] = email

    message.set_content(
        f"""Hello,

We received a request to reset your password.

Click the link below to reset your password:

{reset_link}

This link expires in 15 minutes.

If you did not request this change, ignore this email.

Regards,
Student Management System
"""
    )

    with smtplib.SMTP(
        smtp_host,
        smtp_port,
        timeout=20
    ) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(smtp_email, smtp_password)
        server.send_message(message)



def revoke_all_refresh_tokens(db: Session, user_id: int):
    db.query(AuthToken).filter(
        AuthToken.user_id == user_id,
        AuthToken.token_type == "refresh",
        AuthToken.revoked.is_(False)
    ).update(
        {"revoked": True},
        synchronize_session=False
    )


# --------------------------------------------------
# REGISTER
# --------------------------------------------------

@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def register_user(
    user_data: UserRegister,
    db: Session = Depends(get_db)
):
    email = str(user_data.email).lower()

    if existing_user := db.query(User).filter(
        User.email == email
    ).first():
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    new_user = User(
        username=user_data.username,
        email=email,
        hashed_password=hash_password(user_data.password),
        role="student"
    )

    new_student = Student(
        full_name=user_data.full_name,
        phone=user_data.phone,
        course=user_data.course
    )

    new_user.student = new_student

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return new_user

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Could not register this account"
        )


# --------------------------------------------------
# EMAIL AND PASSWORD LOGIN
# --------------------------------------------------

@router.post("/login", response_model=TokenResponse)
def login_user(
    login_data: UserLogin,
    db: Session = Depends(get_db)
):
    email = str(login_data.email).lower()

    user = db.query(User).filter(
        User.email == email
    ).first()

    if not user or not verify_password(
        login_data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    return issue_tokens(db, user)


# --------------------------------------------------
# REFRESH ACCESS TOKEN
# --------------------------------------------------

@router.post("/refresh", response_model=TokenResponse)
def refresh_access_token(
    request_data: RefreshRequest,
    db: Session = Depends(get_db)
):
    token_hash = hash_token(request_data.refresh_token)

    record = db.query(AuthToken).filter(
        AuthToken.token_hash == token_hash,
        AuthToken.token_type == "refresh",
        AuthToken.revoked.is_(False)
    ).first()

    now = datetime.now(timezone.utc)

    if not record or record.expires_at <= now:
        raise HTTPException(
            status_code=401,
            detail="Refresh token is invalid or expired"
        )

    user = db.query(User).filter(
        User.id == record.user_id
    ).first()

    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    # Rotate refresh token: old token cannot be reused.
    record.revoked = True

    return issue_tokens(db, user)


# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

@router.post("/logout")
def logout_user(
    request_data: LogoutRequest,
    db: Session = Depends(get_db)
):
    token_hash = hash_token(request_data.refresh_token)

    if record := db.query(AuthToken).filter(
        AuthToken.token_hash == token_hash,
        AuthToken.token_type == "refresh",
        AuthToken.revoked.is_(False)
    ).first():
        record.revoked = True
        db.commit()

    return {"message": "Logged out successfully"}


# --------------------------------------------------
# FORGOT PASSWORD
# --------------------------------------------------

@router.post("/forgot-password")
def forgot_password(
    request_data: ForgotPasswordRequest,
    db: Session = Depends(get_db)
):
    email = str(request_data.email).lower()

    user = db.query(User).filter(
        User.email == email
    ).first()

    # Do not reveal whether an email exists.
    response = {
        "message": "If the account exists, a password reset email will be sent."
    }

    if not user:
        return response

    raw_token = secrets.token_urlsafe(48)

    expiry = datetime.now(timezone.utc) + timedelta(
        minutes=RESET_MINUTES
    )

    # Revoke earlier outstanding reset links for this user.
    db.query(AuthToken).filter(
        AuthToken.user_id == user.id,
        AuthToken.token_type == "reset",
        AuthToken.revoked.is_(False)
    ).update(
        {"revoked": True},
        synchronize_session=False
    )

    save_auth_token(
        db=db,
        user_id=user.id,
        raw_token=raw_token,
        token_type="reset",
        expires_at=expiry
    )

    db.commit()

    reset_link = (
        f"{FRONTEND_URL}/?reset_token={raw_token}"
    )

    try:
        send_reset_email(email, reset_link)

    except Exception:
        # Do not expose SMTP credentials or server details.
        raise HTTPException(
            status_code=503,
            detail="Unable to send the reset email. Please try again later."
        )

    return response


# --------------------------------------------------
# RESET PASSWORD
# --------------------------------------------------

@router.post("/reset-password")
def reset_password(
    request_data: ResetPasswordRequest,
    db: Session = Depends(get_db)
):
    token_hash = hash_token(request_data.token)

    record = db.query(AuthToken).filter(
        AuthToken.token_hash == token_hash,
        AuthToken.token_type == "reset",
        AuthToken.revoked.is_(False)
    ).first()

    now = datetime.now(timezone.utc)

    if not record or record.expires_at <= now:
        raise HTTPException(
            status_code=400,
            detail="Reset link is invalid or expired"
        )

    user = db.query(User).filter(
        User.id == record.user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=400,
            detail="Invalid reset request"
        )

    user.hashed_password = hash_password(
        request_data.new_password
    )

    # A reset link can only be used once.
    record.revoked = True

    # Revoke existing sessions.
    revoke_all_refresh_tokens(db, user.id)

    db.commit()

    return {
        "message": "Password reset successfully. Please log in again."
    }


# --------------------------------------------------
# GOOGLE LOGIN - STEP 1
# --------------------------------------------------

@router.get("/auth/google/login")
async def google_login(request: Request):

    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        raise HTTPException(
            status_code=500,
            detail="Google OAuth credentials are missing from .env"
        )

    if not GOOGLE_REDIRECT_URI:
        raise HTTPException(
            status_code=500,
            detail="Google redirect URI is missing"
        )

    return await oauth.google.authorize_redirect(
        request,
        GOOGLE_REDIRECT_URI
    )


# --------------------------------------------------
# GOOGLE LOGIN - STEP 2
# --------------------------------------------------

@router.get("/auth/google/callback")
async def google_callback(
    request: Request,
    db: Session = Depends(get_db)
):
    try:
        token = await oauth.google.authorize_access_token(request)

        google_user = token.get("userinfo") or await oauth.google.userinfo(token=token)

        google_sub = google_user.get("sub")
        email = str(google_user.get("email", "")).lower()
        verified = google_user.get("email_verified") is True

        if not google_sub or not email or not verified:
            raise HTTPException(
                status_code=400,
                detail="Google account email is not verified"
            )

        full_name = google_user.get("name") or email.split("@")[0]

        user = db.query(User).filter(
            User.google_sub == google_sub
        ).first()

        if not user:
            user = db.query(User).filter(
                User.email == email
            ).first()

            if user:
                # Link the Google account to the existing email account.
                if user.google_sub and user.google_sub != google_sub:
                    raise HTTPException(
                        status_code=409,
                        detail="Google account is already linked elsewhere"
                    )

                user.google_sub = google_sub

            else:
                # Create a new student account.
                user = User(
                    username=email.split("@")[0],
                    email=email,
                    hashed_password=hash_password(
                        secrets.token_urlsafe(32)
                    ),
                    role="student",
                    google_sub=google_sub
                )

                user.student = Student(
                    full_name=full_name
                )

                db.add(user)

        elif user.email != email:
            raise HTTPException(
                status_code=400,
                detail="Google account email does not match"
            )

        db.commit()
        db.refresh(user)

        # Generate a short-lived, one-time exchange code.
        exchange_code = secrets.token_urlsafe(32)

        save_auth_token(
            db=db,
            user_id=user.id,
            raw_token=exchange_code,
            token_type="google_exchange",
            expires_at=datetime.now(timezone.utc) + timedelta(
                minutes=GOOGLE_CODE_MINUTES
            )
        )

        db.commit()

        # Send only the one-time code to the frontend.
        query = urlencode({"google_code": exchange_code})

        return RedirectResponse(
            url=f"{FRONTEND_URL}/?{query}",
            status_code=302
        )

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Google authentication failed"
        )


# --------------------------------------------------
# GOOGLE LOGIN - STEP 3
# EXCHANGE ONE-TIME CODE FOR JWT TOKENS
# --------------------------------------------------

@router.post("/auth/google/exchange", response_model=TokenResponse)
def google_exchange(
    request_data: GoogleExchangeRequest,
    db: Session = Depends(get_db)
):
    token_hash = hash_token(request_data.code)

    record = db.query(AuthToken).filter(
        AuthToken.token_hash == token_hash,
        AuthToken.token_type == "google_exchange",
        AuthToken.revoked.is_(False)
    ).first()

    now = datetime.now(timezone.utc)

    if not record or record.expires_at <= now:
        raise HTTPException(
            status_code=401,
            detail="Google login code is invalid or expired"
        )

    user = db.query(User).filter(
        User.id == record.user_id
    ).first()

    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    # One-time code cannot be exchanged again.
    record.revoked = True
    db.flush()

    return issue_tokens(db, user)
