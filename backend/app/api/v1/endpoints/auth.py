from typing import Any

from fastapi import APIRouter, Depends

from app.core.security import get_current_claims

router = APIRouter()


@router.get("/me")
def read_authenticated_user(
    claims: dict[str, Any] = Depends(get_current_claims),
):
    """
    Return the identity represented by the verified Supabase access token.

    Application roles are read only from Supabase app_metadata, which is
    controlled by trusted server-side processes rather than the user.
    """
    app_metadata = claims.get("app_metadata") or {}

    return {
        "id": claims["sub"],
        "email": claims.get("email"),
        "email_verified": claims.get("email_confirmed_at") is not None,
        "role": app_metadata.get("role"),
        "authenticated": True,
    }
