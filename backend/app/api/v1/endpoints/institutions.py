from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.models.identity import Institution, User
from app.models.institution_academics import InstitutionAdminProvisioningEvent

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



class InstitutionMemberProvisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=5, max_length=255)
    role: str

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str) -> str:
        value = value.strip().lower()
        if "@" not in value or value.startswith("@") or value.endswith("@"):
            raise ValueError("Enter a valid existing SAGE account email.")
        return value

    @field_validator("role")
    @classmethod
    def valid_member_role(cls, value: str) -> str:
        if value not in ("student", "teacher"):
            raise ValueError("Institution members must be students or teachers.")
        return value


class InstitutionAdminProvisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=5, max_length=255)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str) -> str:
        value = value.strip().lower()
        if "@" not in value or value.startswith("@") or value.endswith("@"):
            raise ValueError("Enter a valid existing SAGE account email.")
        return value


@router.get("/{institution_id}/admins")
def list_institution_admins(
    institution_id: UUID,
    db: Session = Depends(get_authenticated_db),
):
    _actor(db, ("sage_superadmin",))
    institution = db.query(Institution).filter(Institution.id == institution_id).one_or_none()
    if institution is None:
        raise HTTPException(status_code=404, detail="Institution not found.")
    admins = db.query(User).filter(
        User.institution_id == institution_id,
        User.role == "institution_admin",
        User.is_active.is_(True),
    ).order_by(User.full_name).all()
    return {"admins": [
        {"id": str(item.id), "full_name": item.full_name, "email": item.email}
        for item in admins
    ]}


@router.post("/{institution_id}/admins", status_code=status.HTTP_201_CREATED)
def provision_institution_admin(
    institution_id: UUID,
    request: InstitutionAdminProvisionRequest,
    db: Session = Depends(get_authenticated_db),
):
    actor = _actor(db, ("sage_superadmin",))
    institution = db.query(Institution).filter(
        Institution.id == institution_id,
    ).with_for_update().one_or_none()
    if institution is None:
        raise HTTPException(status_code=404, detail="Institution not found.")
    if not institution.is_active:
        raise HTTPException(status_code=409, detail="Reactivate this institution before assigning an administrator.")

    matches = db.query(User).filter(
        func.lower(User.email) == request.email,
    ).with_for_update().all()
    if len(matches) != 1:
        raise HTTPException(
            status_code=404 if not matches else 409,
            detail="A unique existing SAGE account with this email was not found.",
        )
    target = matches[0]
    if not target.is_active:
        raise HTTPException(status_code=409, detail="The SAGE account is inactive.")
    if target.role == "sage_superadmin":
        raise HTTPException(status_code=409, detail="A SAGE Superadmin cannot be assigned as an Institution Admin.")
    if target.institution_id is not None:
        raise HTTPException(status_code=409, detail="This account is already linked to an institution.")
    if target.role not in ("student", "teacher"):
        raise HTTPException(status_code=409, detail="Only an existing independent student or teacher account can be provisioned.")

    target.institution_id = institution.id
    target.role = "institution_admin"
    db.add(InstitutionAdminProvisioningEvent(
        institution_id=institution.id,
        target_user_id=target.id,
        actor_user_id=actor.id,
        action="provisioned",
    ))
    db.commit()
    db.refresh(target)
    return {
        "admin": {
            "id": str(target.id),
            "full_name": target.full_name,
            "email": target.email,
            "role": target.role,
            "institution_id": str(institution.id),
        }
    }


@router.get("/{institution_id}/members")
def list_institution_members(institution_id: UUID, role: str, db: Session = Depends(get_authenticated_db)):
    _actor(db, ("sage_superadmin",))
    if role not in ("student", "teacher"):
        raise HTTPException(status_code=422, detail="Role must be student or teacher.")
    institution = db.query(Institution).filter(Institution.id == institution_id).one_or_none()
    if institution is None:
        raise HTTPException(status_code=404, detail="Institution not found.")
    members = db.query(User).filter(
        User.institution_id == institution_id, User.role == role, User.is_active.is_(True),
    ).order_by(User.full_name).all()
    return {"members": [
        {"id": str(item.id), "full_name": item.full_name, "email": item.email, "role": item.role}
        for item in members
    ]}


@router.post("/{institution_id}/members", status_code=status.HTTP_201_CREATED)
def provision_institution_member(
    institution_id: UUID,
    request: InstitutionMemberProvisionRequest,
    db: Session = Depends(get_authenticated_db),
):
    actor = _actor(db, ("sage_superadmin",))
    institution = db.query(Institution).filter(
        Institution.id == institution_id,
    ).with_for_update().one_or_none()
    if institution is None:
        raise HTTPException(status_code=404, detail="Institution not found.")
    if not institution.is_active:
        raise HTTPException(status_code=409, detail="Reactivate this institution before adding members.")
    matches = db.query(User).filter(
        func.lower(User.email) == request.email,
    ).with_for_update().all()
    if len(matches) != 1:
        raise HTTPException(
            status_code=404 if not matches else 409,
            detail="A unique existing SAGE account with this email was not found.",
        )
    target = matches[0]
    if not target.is_active:
        raise HTTPException(status_code=409, detail="The SAGE account is inactive.")
    if target.role != request.role:
        raise HTTPException(status_code=409, detail=f"This account is not an independent {request.role} account.")
    if target.institution_id is not None:
        raise HTTPException(status_code=409, detail="This account is already linked to an institution.")
    target.institution_id = institution.id
    db.add(InstitutionAdminProvisioningEvent(
        institution_id=institution.id, target_user_id=target.id,
        actor_user_id=actor.id, action=f"{request.role}_provisioned",
    ))
    db.commit()
    return {"member": {
        "id": str(target.id), "full_name": target.full_name,
        "email": target.email, "role": target.role,
        "institution_id": str(institution.id),
    }}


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
    # Keep the authenticated transaction-local RLS identity active while
    # PostgreSQL-generated fields are loaded. A refresh after commit starts a
    # new transaction where sage.auth_user_id is no longer set.
    db.flush()
    db.refresh(institution)
    db.commit()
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
