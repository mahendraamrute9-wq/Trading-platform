"""Authentication, session management, password reset, and user preferences router."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials

from app.config import DEFAULT_TRADING_PREFERENCES, settings
from app.database import repo
from app.models.schemas import (
    AuthResponse,
    ForgotPasswordRequest,
    MessageResponse,
    ResetPasswordRequest,
    TradingPreferences,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.auth_service import (
    create_access_token,
    decode_access_token,
    get_current_user,
    hash_password,
    hash_token,
    security,
    send_reset_email_smtp,
    supabase_auth,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _to_user_response(row: dict) -> UserResponse:
    prefs_dict = dict(DEFAULT_TRADING_PREFERENCES)
    if isinstance(row.get("preferences"), dict):
        prefs_dict.update(row["preferences"])
    return UserResponse(
        id=row["id"],
        full_name=row["full_name"],
        email=row["email"],
        role=row.get("role", "user"),
        status=row.get("status", "active"),
        virtual_balance=round(float(row["virtual_balance"]), 2),
        realised_pnl=round(float(row["realised_pnl"]), 2),
        preferences=TradingPreferences(**prefs_dict),
        last_login_at=row.get("last_login_at"),
        created_at=row["created_at"],
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest) -> AuthResponse:
    full_name = payload.full_name.strip()
    role = "admin" if payload.email in settings.ADMIN_EMAILS else "user"

    if settings.AUTH_PROVIDER == "supabase":
        existing = repo.get_user_by_email(payload.email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists. Please log in.",
            )
        supa_data = supabase_auth.sign_up(full_name, payload.email, payload.password)
        supa_user = supa_data.get("user") or (supa_data if supa_data.get("id") else {})
        access_token = supa_data.get("access_token") or (supa_data.get("session") or {}).get("access_token") or ""
        ext_id = supa_user.get("id")
        user = repo.create_user(
            full_name=full_name,
            email=payload.email,
            password_hash="supabase-managed",
            initial_balance=settings.INITIAL_VIRTUAL_BALANCE,
            role=role,
            external_id=str(ext_id) if ext_id else None,
        )
        requires_conf = not bool(access_token)
        msg = (
            "Registration successful. Please verify your email before logging in."
            if requires_conf
            else "Account created successfully with ₹1,00,000 virtual capital."
        )
        return AuthResponse(
            access_token=access_token,
            requires_email_confirmation=requires_conf,
            message=msg,
            user=_to_user_response(user),
        )

    existing = repo.get_user_by_email(payload.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Please log in.",
        )
    pw_hash = hash_password(payload.password)
    user = repo.create_user(
        full_name=full_name,
        email=payload.email,
        password_hash=pw_hash,
        initial_balance=settings.INITIAL_VIRTUAL_BALANCE,
        role=role,
    )
    token = create_access_token(user["id"], user["email"], role=user.get("role", "user"))
    return AuthResponse(
        access_token=token,
        message="Account created successfully with ₹1,00,000 virtual capital.",
        user=_to_user_response(user),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: UserLoginRequest) -> AuthResponse:
    if settings.AUTH_PROVIDER == "supabase":
        supa_data = supabase_auth.sign_in(payload.email, payload.password)
        supa_user = supa_data.get("user") or {}
        access_token = supa_data.get("access_token") or ""
        user = repo.get_user_by_email(payload.email)
        if not user:
            meta = supa_user.get("user_metadata") or {}
            role = "admin" if payload.email in settings.ADMIN_EMAILS else "user"
            user = repo.create_user(
                full_name=meta.get("full_name") or payload.email.split("@")[0],
                email=payload.email,
                password_hash="supabase-managed",
                initial_balance=settings.INITIAL_VIRTUAL_BALANCE,
                role=role,
                external_id=str(supa_user.get("id")) if supa_user.get("id") else None,
            )
        if user.get("status", "active") != "active":
            supabase_auth.logout(access_token)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your account has been suspended. Please contact an administrator.",
            )
        repo.update_user_last_login(user["id"])
        refreshed = repo.get_user_by_id(user["id"]) or user
        return AuthResponse(access_token=access_token, user=_to_user_response(refreshed))

    user = repo.get_user_by_email(payload.email)
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if user.get("status", "active") != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been suspended. Please contact an administrator.",
        )
    repo.update_user_last_login(user["id"])
    refreshed = repo.get_user_by_id(user["id"]) or user
    token = create_access_token(
        refreshed["id"], refreshed["email"], role=refreshed.get("role", "user")
    )
    return AuthResponse(access_token=token, user=_to_user_response(refreshed))


@router.post("/logout", response_model=MessageResponse)
def logout(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    _current_user: dict = Depends(get_current_user),
) -> MessageResponse:
    if credentials and credentials.credentials:
        token = credentials.credentials
        if settings.AUTH_PROVIDER == "supabase":
            supabase_auth.logout(token)
        decoded = decode_access_token(token)
        exp_ts = (
            datetime.fromtimestamp(int(decoded["exp"]), tz=timezone.utc).isoformat()
            if decoded and "exp" in decoded
            else (datetime.now(timezone.utc) + timedelta(hours=settings.JWT_EXPIRY_HOURS)).isoformat()
        )
        repo.revoke_token(hash_token(token), exp_ts)
    return MessageResponse(message="Logged out successfully.")


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(payload: ForgotPasswordRequest) -> MessageResponse:
    generic_msg = (
        "If an account with that email exists, password reset instructions have been sent."
    )
    if settings.AUTH_PROVIDER == "supabase":
        supabase_auth.recover_password(payload.email)
        return MessageResponse(message=generic_msg)

    user = repo.get_user_by_email(payload.email)
    if user and user.get("status", "active") == "active":
        raw_token = secrets.token_urlsafe(32)
        expires_at = (
            datetime.now(timezone.utc) + timedelta(minutes=settings.PASSWORD_RESET_EXPIRY_MINUTES)
        ).isoformat()
        repo.create_password_reset_token(user["id"], hash_token(raw_token), expires_at)
        reset_link = f"{settings.PASSWORD_RESET_REDIRECT_URL}&token={raw_token}"
        send_reset_email_smtp(payload.email, reset_link)
    return MessageResponse(message=generic_msg)


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest) -> MessageResponse:
    if settings.AUTH_PROVIDER == "supabase":
        supabase_auth.reset_password_with_token(payload.token, payload.new_password)
        return MessageResponse(message="Password updated successfully. You may now log in.")

    user_id = repo.consume_password_reset_token(hash_token(payload.token))
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )
    repo.update_user_password(user_id, hash_password(payload.new_password))
    return MessageResponse(message="Password updated successfully. You may now log in.")


@router.get("/me", response_model=UserResponse)
def me(current_user: dict = Depends(get_current_user)) -> UserResponse:
    return _to_user_response(current_user)


@router.get("/preferences", response_model=TradingPreferences)
def get_preferences(current_user: dict = Depends(get_current_user)) -> TradingPreferences:
    prefs = dict(DEFAULT_TRADING_PREFERENCES)
    if isinstance(current_user.get("preferences"), dict):
        prefs.update(current_user["preferences"])
    return TradingPreferences(**prefs)


@router.put("/preferences", response_model=TradingPreferences)
def update_preferences(
    payload: TradingPreferences,
    current_user: dict = Depends(get_current_user),
) -> TradingPreferences:
    updated = repo.update_user_preferences(current_user["id"], payload.model_dump())
    return TradingPreferences(**updated["preferences"])
