"""Authentication & security service (Supabase Auth when configured, PBKDF2+JWT locally)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any, Optional, Union

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings
from app.database import repo

logger = logging.getLogger(__name__)
security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, hex_digest = stored_hash.split("$", 1)
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return hmac.compare_digest(dk.hex(), hex_digest)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + padding).encode("ascii"))


def create_access_token(user_id: Union[int, str], email: str, role: str = "user") -> str:
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    exp = datetime.now(timezone.utc) + timedelta(hours=settings.JWT_EXPIRY_HOURS)
    payload = _b64url_encode(
        json.dumps(
            {
                "sub": str(user_id),
                "email": email,
                "role": role,
                "exp": int(exp.timestamp()),
            }
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(settings.JWT_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> Optional[dict[str, Any]]:
    try:
        header_b64, payload_b64, sig_b64 = token.split(".")
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(
            settings.JWT_SECRET.encode("utf-8"), signing_input, hashlib.sha256
        ).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
            return None
        return payload
    except Exception:
        return None


class SupabaseAuthClient:
    """HTTP client for Supabase GoTrue Auth REST endpoints (Publishable/Anon + Bearer user JWT)."""

    @property
    def base_url(self) -> str:
        return settings.SUPABASE_URL.rstrip("/")

    @property
    def publishable_key(self) -> str:
        return settings.SUPABASE_PUBLISHABLE_KEY

    def _headers(self, bearer: Optional[str] = None) -> dict[str, str]:
        headers = {
            "apikey": self.publishable_key,
            "Content-Type": "application/json",
        }
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        return headers

    def sign_up(self, full_name: str, email: str, password: str) -> dict[str, Any]:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                f"{self.base_url}/auth/v1/signup",
                headers=self._headers(),
                json={
                    "email": email,
                    "password": password,
                    "data": {"full_name": full_name},
                },
            )
            data = resp.json() if resp.text else {}
            if resp.status_code >= 400:
                msg = data.get("msg") or data.get("error_description") or data.get("message") or "Registration failed."
                if "already registered" in msg.lower() or "already exists" in msg.lower():
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="An account with this email already exists. Please log in.",
                    )
                raise HTTPException(status_code=resp.status_code, detail=msg)
            # When email confirmation is enabled, Supabase returns 200 with empty identities for duplicate emails
            user_obj = data.get("user") if isinstance(data.get("user"), dict) else data
            if isinstance(user_obj, dict) and user_obj.get("identities") == []:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An account with this email already exists. Please log in.",
                )
            return data

    def sign_in(self, email: str, password: str) -> dict[str, Any]:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                f"{self.base_url}/auth/v1/token?grant_type=password",
                headers=self._headers(),
                json={"email": email, "password": password},
            )
            data = resp.json() if resp.text else {}
            if resp.status_code >= 400:
                msg = data.get("error_description") or data.get("msg") or "Invalid email or password."
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=msg)
            return data

    def get_user(self, access_token: str) -> Optional[dict[str, Any]]:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(
                f"{self.base_url}/auth/v1/user",
                headers=self._headers(bearer=access_token),
            )
            if resp.status_code != 200:
                return None
            return resp.json()

    def recover_password(self, email: str) -> None:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                f"{self.base_url}/auth/v1/recover",
                headers=self._headers(),
                json={
                    "email": email,
                    "redirect_to": settings.PASSWORD_RESET_REDIRECT_URL,
                },
            )
            if resp.status_code >= 500:
                logger.warning("Supabase password recovery failed: %s", resp.text)

    def reset_password_with_token(self, recovery_access_token: str, new_password: str) -> None:
        with httpx.Client(timeout=15.0) as client:
            resp = client.put(
                f"{self.base_url}/auth/v1/user",
                headers=self._headers(bearer=recovery_access_token),
                json={"password": new_password},
            )
            if resp.status_code >= 400:
                data = resp.json() if resp.text else {}
                msg = data.get("msg") or data.get("message") or "Invalid or expired recovery link."
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)

    def logout(self, access_token: str) -> None:
        try:
            with httpx.Client(timeout=10.0) as client:
                client.post(
                    f"{self.base_url}/auth/v1/logout",
                    headers=self._headers(bearer=access_token),
                )
        except Exception:
            pass


supabase_auth = SupabaseAuthClient()


def send_reset_email_smtp(to_email: str, reset_url: str) -> bool:
    """Send password reset email over SMTP when configured (never logs tokens)."""
    if not settings.SMTP_HOST:
        return False
    msg = EmailMessage()
    msg["Subject"] = "TradeMind AI — Password Reset Request"
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to_email
    msg.set_content(
        "Hello,\n\n"
        "You requested a password reset for your TradeMind AI paper trading account.\n"
        f"Open the link below within {settings.PASSWORD_RESET_EXPIRY_MINUTES} minutes to set a new password:\n\n"
        f"{reset_url}\n\n"
        "If you did not request this, you can safely ignore this email.\n"
    )
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except Exception as exc:
        logger.warning("Failed sending SMTP reset email: %s", exc)
        return False


def _resolve_user_from_token(token: str) -> dict[str, Any]:
    if repo.is_token_revoked(hash_token(token)):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been logged out. Please sign in again.",
        )

    if settings.AUTH_PROVIDER == "supabase":
        supa_user = supabase_auth.get_user(token)
        if not supa_user or not supa_user.get("id"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired Supabase session token.",
            )
        user = repo.get_user_by_id(supa_user["id"]) or repo.get_user_by_email(
            (supa_user.get("email") or "").lower()
        )
        if not user:
            meta = supa_user.get("user_metadata") or {}
            email = (supa_user.get("email") or "").lower()
            role = "admin" if email in settings.ADMIN_EMAILS else "user"
            user = repo.create_user(
                full_name=meta.get("full_name") or email.split("@")[0],
                email=email,
                password_hash="supabase-managed",
                initial_balance=settings.INITIAL_VIRTUAL_BALANCE,
                role=role,
                external_id=str(supa_user["id"]),
            )
    else:
        payload = decode_access_token(token)
        if not payload or "sub" not in payload:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired session token.",
            )
        user = repo.get_user_by_id(payload["sub"])
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account not found.",
            )

    if user.get("status", "active") != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is suspended. Contact an administrator.",
        )
    return user


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> dict[str, Any]:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )
    return _resolve_user_from_token(credentials.credentials)


def get_optional_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> Optional[dict[str, Any]]:
    if credentials is None or not credentials.credentials:
        return None
    try:
        return _resolve_user_from_token(credentials.credentials)
    except HTTPException:
        return None


def require_admin(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required.",
        )
    return current_user
