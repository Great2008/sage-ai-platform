from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.models.identity import Institution, User

router = APIRouter()


class InstitutionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=200)
    institution_type: str = Field(min_length=2, max_length=50)
    country: str = Field(default="Nigeria", min_length=2, max_length=100)

    @field_validator("name", "institution_type", "country")
    @classmethod
    def trim_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value


class InstitutionUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=2, max_length=200)
    institution_type: str | None = Field(default=None, min_length=2, max_length=50)
    country: str | None = Field(default=None, min_length=2, max_length=100)
    is_active: bool | None = None

    @field_validator("name", "institution_type", "country")
    @classmethod
    def trim_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Text fields cannot be blank.")
        return value


def _actor(db: Session, allowed_roles: tuple[str, ...]) -> User:
    auth_user_id = UUID(str(db.info["sage_claims"]["sub"]))
    user = db.query(User).filter(User.auth_user_id == auth_user_id).one_or_none()
    if user is None or not user.is_active or user.role not in allowed_roles:
        raise HTTPException(status_code=403, detail="Your account is not authorised to manage institutions.")
    return user


def _serialize(institution: Institution) -> dict:
    return {
        "id": str(institution.id),
        "name": institution.name,
        "institution_type": institution.institution_type,
        "country": institution.country,
        "is_active": institution.is_active,
        "created_at": institution.created_at,
    }


@router.get("")
def list_institutions(db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin", "sage_superadmin"))
    query = db.query(Institution)
    if actor.role == "institution_admin":
        if actor.institution_id is None:
            raise HTTPException(status_code=403, detail="Your account is not linked to an institution.")
        query = query.filter(Institution.id == actor.institution_id)
    return {"institutions": [_serialize(item) for item in query.order_by(Institution.name).all()]}


@router.get("/me")
def get_my_institution(db: Session = Depends(get_authenticated_db)):
    actor = _actor(db, ("institution_admin",))
    if actor.institution_id is None:
        raise HTTPException(status_code=404, detail="No institution is linked to this account.")
    institution = db.query(Institution).filter(Institution.id == actor.institution_id).one_or_none()
    if institution is None:
        raise HTTPException(status_code=404, detail="Institution not found.")
    return {"institution": _serialize(institution)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_institution(
    request: InstitutionCreateRequest,
    db: Session = Depends(get_authenticated_db),
):
    _actor(db, ("sage_superadmin",))
    institution = Institution(
        name=request.name,
        institution_type=request.institution_type,
        country=request.country,
        is_active=True,
    )
    db.add(institution)
    db.commit()
    db.refresh(institution)
    return {"institution": _serialize(institution)}


@router.patch("/{institution_id}")
def update_institution(
    institution_id: UUID,
    request: InstitutionUpdateRequest,
    db: Session = Depends(get_authenticated_db),
):
    _actor(db, ("sage_superadmin",))
    institution = db.query(Institution).filter(Institution.id == institution_id).with_for_update().one_or_none()
    if institution is None:
        raise HTTPException(status_code=404, detail="Institution not found.")
    for field, value in request.model_dump(exclude_unset=True).items():
        setattr(institution, field, value)
    db.commit()
    db.refresh(institution)
    return {"institution": _serialize(institution)}
