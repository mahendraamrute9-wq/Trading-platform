"""Authentication & security service (username-based auth via Supabase Auth or PBKDF2+JWT locally)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Optional, Union

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings
from app.database import repo

logger = logging.getLogger(__name__)
security = HTTPBearer(auto_error=False)

RECOVERY_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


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


def generate_recovery_code() -> str:
    """Generate a high-entropy, human-readable 12-char backup recovery code."""
    chars = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(12))
    return f"TMND-{chars[0:4]}-{chars[4:8]}-{chars[8:12]}"


def normalize_recovery_code(code: str) -> str:
    return "".join(ch for ch in code.strip().upper() if ch.isalnum())


def hash_recovery_code(code: str) -> str:
    return hash_password(normalize_recovery_code(code))


def verify_recovery_code(code: str, stored_hash: Optional[str]) -> bool:
    if not stored_hash:
        return False
    return verify_password(normalize_recovery_code(code), stored_hash)


def make_internal_auth_email() -> str:
    """Internal non-routable identifier required by Supabase Auth (never exposed to users)."""
    return f"tm_{secrets.token_hex(12)}@users.trademind.internal"


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + padding).encode("ascii"))


def create_access_token(user_id: Union[int, str], username: str, role: str = "user") -> str:
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    exp = datetime.now(timezone.utc) + timedelta(hours=settings.JWT_EXPIRY_HOURS)
    payload = _b64url_encode(
        json.dumps(
            {
                "sub": str(user_id),
                "username": username,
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
    """Backend-only client for Supabase GoTrue Auth REST API (supports Publishable + Secret keys)."""

    @property
    def base_url(self) -> str:
        return settings.SUPABASE_URL.rstrip("/")

    @property
    def publishable_key(self) -> str:
        return settings.SUPABASE_PUBLISHABLE_KEY

    @property
    def secret_key(self) -> str:
        return settings.SUPABASE_SECRET_KEY

    @staticmethod
    def _is_legacy_jwt(key: str) -> bool:
        return key.count(".") == 2 and not key.startswith(("sb_secret_", "sb_publishable_"))

    def _public_headers(self, bearer: Optional[str] = None) -> dict[str, str]:
        headers = {
            "apikey": self.publishable_key,
            "Content-Type": "application/json",
        }
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        return headers

    def _admin_headers(self) -> dict[str, str]:
        headers = {
            "apikey": self.secret_key,
            "Content-Type": "application/json",
        }
        if self._is_legacy_jwt(self.secret_key):
            headers["Authorization"] = f"Bearer {self.secret_key}"
        return headers

    def admin_create_user(
        self, full_name: str, username: str, internal_email: str, password: str
    ) -> dict[str, Any]:
        """Create a confirmed auth.users identity via Supabase Admin API (no email sent)."""
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                f"{self.base_url}/auth/v1/admin/users",
                headers=self._admin_headers(),
                json={
                    "email": internal_email,
                    "password": password,
                    "email_confirm": True,
                    "user_metadata": {"full_name": full_name, "username": username},
                },
            )
            data = resp.json() if resp.text else {}
            if resp.status_code >= 400:
                msg = data.get("msg") or data.get("message") or "Supabase registration failed."
                raise HTTPException(status_code=resp.status_code, detail=msg)
            return data

    def admin_update_password(self, user_id: str, new_password: str) -> None:
        with httpx.Client(timeout=15.0) as client:
            resp = client.put(
                f"{self.base_url}/auth/v1/admin/users/{user_id}",
                headers=self._admin_headers(),
                json={"password": new_password},
            )
            if resp.status_code >= 400:
                data = resp.json() if resp.text else {}
                msg = data.get("msg") or data.get("message") or "Could not update password."
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)

    def sign_in(self, internal_email: str, password: str) -> dict[str, Any]:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                f"{self.base_url}/auth/v1/token?grant_type=password",
                headers=self._public_headers(),
                json={"email": internal_email, "password": password},
            )
            data = resp.json() if resp.text else {}
            if resp.status_code >= 400:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid username or password.",
                )
            return data

    def get_user(self, access_token: str) -> Optional[dict[str, Any]]:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(
                f"{self.base_url}/auth/v1/user",
                headers=self._public_headers(bearer=access_token),
            )
            if resp.status_code != 200:
                return None
            return resp.json()

    def logout(self, access_token: str) -> None:
        try:
            with httpx.Client(timeout=10.0) as client:
                client.post(
                    f"{self.base_url}/auth/v1/logout",
                    headers=self._public_headers(bearer=access_token),
                )
        except Exception:
            pass


supabase_auth = SupabaseAuthClient()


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
        user = repo.get_user_by_id(supa_user["id"])
        if not user:
            meta = supa_user.get("user_metadata") or {}
            uname = (meta.get("username") or f"trader_{str(supa_user['id'])[:8]}").lower()
            role = "admin" if uname in settings.ADMIN_USERNAMES else "user"
            user = repo.create_user(
                full_name=meta.get("full_name") or uname,
                email=supa_user.get("email") or make_internal_auth_email(),
                password_hash="supabase-managed",
                initial_balance=settings.INITIAL_VIRTUAL_BALANCE,
                username=uname,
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
