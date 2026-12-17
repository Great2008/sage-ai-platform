from typing import Any

from fastapi import APIRouter, Depends

from app.core.security import get_current_claims

router = APIRouter()


@router.get("/me")
def read_authenticated_user(
    claims: dict[str, Any] = Depends(get_current_claims),
):
    """Return a minimal identity profile from a verified Supabase token."""
    app_metadata = claims.get("app_metadata") or {}

    return {
        "id": claims["sub"],
        "email": claims.get("email"),
        # Roles are trusted only when issued in server-managed app_metadata.
        "role": app_metadata.get("role"),
        "authenticated": True,
    }
