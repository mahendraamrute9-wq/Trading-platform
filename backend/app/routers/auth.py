"""Username-based authentication, password change, account recovery, and preferences router."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials

from app.config import DEFAULT_TRADING_PREFERENCES, settings
from app.database import repo
from app.models.schemas import (
    AuthResponse,
    ChangePasswordRequest,
    MessageResponse,
    RecoverAccountRequest,
    RecoveryResponse,
    RegenerateRecoveryRequest,
    TradingPreferences,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.auth_service import (
    create_access_token,
    decode_access_token,
    generate_recovery_code,
    get_current_user,
    hash_password,
    hash_recovery_code,
    hash_token,
    make_internal_auth_email,
    security,
    supabase_auth,
    verify_password,
    verify_recovery_code,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _to_user_response(row: dict) -> UserResponse:
    prefs_dict = dict(DEFAULT_TRADING_PREFERENCES)
    if isinstance(row.get("preferences"), dict):
        prefs_dict.update(row["preferences"])
    return UserResponse(
        id=row["id"],
        full_name=row["full_name"],
        username=row.get("username") or "",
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
    username = payload.username
    role = "admin" if username in settings.ADMIN_USERNAMES else "user"

    existing = repo.get_user_by_username(username)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This username is already taken. Please choose another.",
        )

    recovery_code = generate_recovery_code()
    recovery_hash = hash_recovery_code(recovery_code)
    internal_email = make_internal_auth_email()

    if settings.AUTH_PROVIDER == "supabase":
        supa_user = supabase_auth.admin_create_user(
            full_name=full_name,
            username=username,
            internal_email=internal_email,
            password=payload.password,
        )
        ext_id = supa_user.get("id")
        session_data = supabase_auth.sign_in(internal_email, payload.password)
        access_token = session_data.get("access_token") or ""
        user = repo.create_user(
            full_name=full_name,
            email=internal_email,
            password_hash="supabase-managed",
            initial_balance=settings.INITIAL_VIRTUAL_BALANCE,
            username=username,
            recovery_code_hash=recovery_hash,
            role=role,
            external_id=str(ext_id) if ext_id else None,
        )
        return AuthResponse(
            access_token=access_token,
            recovery_code=recovery_code,
            message="Account created with ₹1,00,000 virtual capital. Save your recovery code securely!",
            user=_to_user_response(user),
        )

    pw_hash = hash_password(payload.password)
    user = repo.create_user(
        full_name=full_name,
        email=internal_email,
        password_hash=pw_hash,
        initial_balance=settings.INITIAL_VIRTUAL_BALANCE,
        username=username,
        recovery_code_hash=recovery_hash,
        role=role,
    )
    token = create_access_token(user["id"], username, role=user.get("role", "user"))
    return AuthResponse(
        access_token=token,
        recovery_code=recovery_code,
        message="Account created with ₹1,00,000 virtual capital. Save your recovery code securely!",
        user=_to_user_response(user),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: UserLoginRequest) -> AuthResponse:
    user = repo.get_user_by_username(payload.username)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    if user.get("status", "active") != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been suspended. Please contact an administrator.",
        )

    if settings.AUTH_PROVIDER == "supabase":
        internal_email = user.get("auth_email") or user.get("email")
        if not internal_email:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username or password.",
            )
        session_data = supabase_auth.sign_in(internal_email, payload.password)
        access_token = session_data.get("access_token") or ""
        repo.update_user_last_login(user["id"])
        refreshed = repo.get_user_by_id(user["id"]) or user
        return AuthResponse(access_token=access_token, user=_to_user_response(refreshed))

    if not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    repo.update_user_last_login(user["id"])
    refreshed = repo.get_user_by_id(user["id"]) or user
    token = create_access_token(
        refreshed["id"], refreshed["username"], role=refreshed.get("role", "user")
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


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    current_user: dict = Depends(get_current_user),
) -> MessageResponse:
    if settings.AUTH_PROVIDER == "supabase":
        internal_email = current_user.get("auth_email") or current_user.get("email")
        # Verify current password against Supabase Auth before changing
        supabase_auth.sign_in(internal_email, payload.current_password)
        supabase_auth.admin_update_password(str(current_user["id"]), payload.new_password)
        return MessageResponse(message="Password changed successfully.")

    if not verify_password(payload.current_password, current_user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )
    repo.update_user_password(current_user["id"], hash_password(payload.new_password))
    return MessageResponse(message="Password changed successfully.")


@router.post("/recover-account", response_model=RecoveryResponse)
def recover_account(payload: RecoverAccountRequest) -> RecoveryResponse:
    user = repo.get_user_by_username(payload.username)
    if not user or not verify_recovery_code(payload.recovery_code, user.get("recovery_code_hash")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or recovery code.",
        )
    if user.get("status", "active") != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is suspended. Contact an administrator.",
        )

    if settings.AUTH_PROVIDER == "supabase":
        supabase_auth.admin_update_password(str(user["id"]), payload.new_password)
    else:
        repo.update_user_password(user["id"], hash_password(payload.new_password))

    # Rotate recovery code immediately so used recovery code cannot be replayed
    new_code = generate_recovery_code()
    repo.update_user_recovery_hash(user["id"], hash_recovery_code(new_code))
    return RecoveryResponse(
        message="Password reset successfully. Save your new recovery code and sign in.",
        new_recovery_code=new_code,
    )


@router.post("/recovery-code/regenerate", response_model=RecoveryResponse)
def regenerate_recovery_code(
    payload: RegenerateRecoveryRequest,
    current_user: dict = Depends(get_current_user),
) -> RecoveryResponse:
    if settings.AUTH_PROVIDER == "supabase":
        internal_email = current_user.get("auth_email") or current_user.get("email")
        supabase_auth.sign_in(internal_email, payload.current_password)
    elif not verify_password(payload.current_password, current_user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )

    new_code = generate_recovery_code()
    repo.update_user_recovery_hash(current_user["id"], hash_recovery_code(new_code))
    return RecoveryResponse(
        message="New recovery code generated. Previous recovery codes are now invalid.",
        new_recovery_code=new_code,
    )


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
