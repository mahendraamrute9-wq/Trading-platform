"""Admin management router for viewing accounts and managing user access."""

from __future__ import annotations

from typing import Union

from fastapi import APIRouter, Depends, HTTPException, status

from app.database import repo
from app.models.schemas import (
    AdminUpdateRoleRequest,
    AdminUpdateStatusRequest,
    AdminUserItem,
)
from app.services.auth_service import require_admin

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _to_admin_item(row: dict) -> AdminUserItem:
    return AdminUserItem(
        id=row["id"],
        full_name=row["full_name"],
        username=row.get("username") or "",
        role=row.get("role", "user"),
        status=row.get("status", "active"),
        virtual_balance=round(float(row["virtual_balance"]), 2),
        realised_pnl=round(float(row["realised_pnl"]), 2),
        last_login_at=row.get("last_login_at"),
        created_at=row["created_at"],
    )


@router.get("/users", response_model=list[AdminUserItem])
def list_registered_users(_admin: dict = Depends(require_admin)) -> list[AdminUserItem]:
    """List registered accounts without ever exposing password hashes or tokens."""
    return [_to_admin_item(row) for row in repo.list_users()]


@router.patch("/users/{user_id}/status", response_model=AdminUserItem)
def update_user_access_status(
    user_id: Union[int, str],
    payload: AdminUpdateStatusRequest,
    admin: dict = Depends(require_admin),
) -> AdminUserItem:
    if str(admin["id"]) == str(user_id) and payload.status == "suspended":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot suspend their own account.",
        )
    updated = repo.update_user_status(user_id, payload.status)
    if not updated:
        raise HTTPException(status_code=404, detail="User account not found.")
    return _to_admin_item(updated)


@router.patch("/users/{user_id}/role", response_model=AdminUserItem)
def update_user_role(
    user_id: Union[int, str],
    payload: AdminUpdateRoleRequest,
    admin: dict = Depends(require_admin),
) -> AdminUserItem:
    if str(admin["id"]) == str(user_id) and payload.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot revoke their own admin role.",
        )
    updated = repo.update_user_role(user_id, payload.role)
    if not updated:
        raise HTTPException(status_code=404, detail="User account not found.")
    return _to_admin_item(updated)
