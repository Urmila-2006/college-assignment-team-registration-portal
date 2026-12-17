from fastapi import Cookie, Depends, Header, HTTPException, status
import jwt
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Admin, Student
from app.security import ACCESS_COOKIE_NAME, decode_access_token
from app.services.server_management_service import ensure_student_portal_available


def _extract_token(
    cookie_token: str | None = Cookie(default=None, alias=ACCESS_COOKIE_NAME),
    authorization: str | None = Header(default=None),
) -> str:
    if authorization:
        parts = authorization.strip().split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            bearer_val = parts[1].strip()
            if bearer_val and bearer_val.lower() not in ("null", "undefined", "none"):
                return bearer_val
    if cookie_token and cookie_token.strip():
        return cookie_token.strip()
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required. Please log in.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_token_payload(token: str = Depends(_extract_token)) -> dict:
    try:
        return decode_access_token(token)
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication session.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_student(
    payload: dict = Depends(get_token_payload),
    db: Session = Depends(get_db),
) -> Student:
    if payload.get("role") != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student access required.",
        )
    reg_no = payload.get("sub")
    student = (
        db.query(Student)
        .filter(Student.registration_number == reg_no)
        .first()
    )
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Student account not found.",
        )
    ensure_student_portal_available(db)
    return student


def get_current_admin(
    payload: dict = Depends(get_token_payload),
    db: Session = Depends(get_db),
) -> Admin:
    if payload.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required.",
        )
    username = payload.get("sub")
    admin = (
        db.query(Admin)
        .filter(Admin.username == username, Admin.is_active.is_(True))
        .first()
    )
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Administrator account not found or inactive.",
        )
    return admin
