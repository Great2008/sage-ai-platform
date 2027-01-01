from functools import lru_cache
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientError, PyJWTError
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db

bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache(maxsize=1)
def get_jwks_client() -> PyJWKClient:
    settings = get_settings()
    if not settings.SUPABASE_URL:
        raise RuntimeError("SUPABASE_URL has not been configured.")

    supabase_url = settings.SUPABASE_URL.rstrip("/")
    jwks_url = f"{supabase_url}/auth/v1/.well-known/jwks.json"
    return PyJWKClient(jwks_url, cache_keys=True)


def verify_supabase_token(token: str) -> dict:
    settings = get_settings()
    if not settings.SUPABASE_URL:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured on this server.",
        )

    issuer = f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1"

    try:
        signing_key = get_jwks_client().get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256"],
            audience="authenticated",
            issuer=issuer,
            options={"require": ["exp", "iat", "sub"]},
        )
    except (PyJWTError, PyJWKClientError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials are required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return verify_supabase_token(credentials.credentials)



@event.listens_for(Session, "after_begin")
def _bind_sage_auth_context(session: Session, transaction, connection) -> None:
    """Rebind the verified identity to every root transaction for RLS.

    The setting is transaction-local so it cannot leak through pooled
    connections. Reapplying it after commits keeps later ORM refreshes and
    queries in the same authenticated Session correctly scoped.
    """
    if transaction.parent is not None:
        return
    auth_user_id = session.info.get("sage_auth_user_id")
    if auth_user_id is None:
        return
    connection.execute(
        text("SELECT set_config('sage.auth_user_id', :auth_user_id, true)"),
        {"auth_user_id": auth_user_id},
    )


def get_authenticated_db(
    claims: dict = Depends(get_current_claims),
    db: Session = Depends(get_db),
) -> Session:
    """Bind the verified Supabase identity to this transaction for RLS."""
    try:
        auth_user_id = str(UUID(str(claims["sub"])))
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The authenticated account identifier is invalid.",
        ) from exc

    db.info["sage_auth_user_id"] = auth_user_id
    db.info["sage_claims"] = claims
    return db
