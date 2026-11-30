"""Password verification, revocable signed cookies, and backend-owned identity."""

import hashlib
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import HTTPException, Request, Response

from app.config import Settings
from app.database import PUBLIC_FIELDS, Database
from app.schemas import Employee

AUTH_COOKIE = "aster_auth"
GUEST_COOKIE = "aster_browser"
PASSWORD_HASHER = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
# Use a real hash for unknown accounts too, reducing account-enumeration timing differences.
DUMMY_HASH = PASSWORD_HASHER.hash("not-a-user-password")


def session_hash(session_id: str) -> str:
    return hashlib.sha256(session_id.encode()).hexdigest()


@dataclass(frozen=True)
class Identity:
    user: Employee | None
    owner: str


def resolve_identity(request: Request, response: Response, db: Database, settings: Settings) -> Identity:
    token = request.cookies.get(AUTH_COOKIE)
    if token:
        try:
            claims: dict[str, Any] = jwt.decode(
                token,
                settings.jwt_secret.get_secret_value(),
                algorithms=["HS256"],
                options={"require": ["sub", "jti", "exp"]},
            )
            hashed = session_hash(str(claims["jti"]))
            with db.connection() as connection:
                row = connection.execute(
                    "SELECT employee_id FROM auth_sessions WHERE session_hash=? AND expires_at>?",
                    (hashed, int(time.time())),
                ).fetchone()
            if row and row["employee_id"] == claims["sub"]:
                employee = db.public_employee(row["employee_id"])
                if employee:
                    return Identity(Employee.model_validate(employee), f"employee:{hashed}")
        except jwt.PyJWTError:
            pass
        # Never silently downgrade an invalid or expired employee login to a guest.
        raise HTTPException(status_code=401, detail="Your login has expired. Please log in again.")

    browser = request.cookies.get(GUEST_COOKIE)
    if not browser or len(browser) != 32 or any(c not in "0123456789abcdef" for c in browser):
        browser = uuid4().hex
        response.set_cookie(
            GUEST_COOKIE,
            browser,
            httponly=True,
            samesite="lax",
            secure=settings.cookie_secure,
            max_age=60 * 60 * 24 * 30,
            path="/",
        )
    return Identity(None, f"guest:{session_hash(browser)}")


def login(identifier: str, password: str, response: Response, db: Database, settings: Settings) -> Employee:
    with db.connection() as connection:
        row = connection.execute(
            f"SELECT {PUBLIC_FIELDS},password_hash FROM employees WHERE lower(email)=? OR upper(eid)=?",
            (identifier.strip().lower(), identifier.strip().upper()),
        ).fetchone()
    try:
        PASSWORD_HASHER.verify(row["password_hash"] if row else DUMMY_HASH, password)
    except VerificationError:
        raise HTTPException(status_code=401, detail="Invalid employee ID/email or password.") from None
    if row is None:
        raise HTTPException(status_code=401, detail="Invalid employee ID/email or password.")
    user = Employee.model_validate({key: row[key] for key in Employee.model_fields})
    session_id = uuid4().hex
    expiry = datetime.now(UTC) + timedelta(minutes=settings.jwt_expiry_minutes)
    token = jwt.encode(
        {"sub": user.eid, "jti": session_id, "exp": expiry},
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    with db.connection() as connection:
        connection.execute("DELETE FROM auth_sessions WHERE expires_at<=?", (int(time.time()),))
        connection.execute(
            "INSERT INTO auth_sessions VALUES (?,?,?)",
            (session_hash(session_id), user.eid, int(expiry.timestamp())),
        )
    response.set_cookie(
        AUTH_COOKIE,
        token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.jwt_expiry_minutes * 60,
        path="/",
    )
    return user


def logout(request: Request, response: Response, db: Database, settings: Settings) -> None:
    token = request.cookies.get(AUTH_COOKIE)
    if token:
        try:
            claims = jwt.decode(token, settings.jwt_secret.get_secret_value(), algorithms=["HS256"])
            with db.connection() as connection:
                connection.execute(
                    "DELETE FROM auth_sessions WHERE session_hash=?", (session_hash(str(claims["jti"])),)
                )
        except (jwt.PyJWTError, KeyError):
            pass
    response.delete_cookie(AUTH_COOKIE, path="/")
    response.delete_cookie(GUEST_COOKIE, path="/")
