from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_user_id
from app.schemas.user_profile_schema import UserProfileOut, UserProfileUpdate
from app.services.user_profile_service import UserProfileService
from app.storage.database import get_db


router = APIRouter(prefix="/api/me", tags=["me"])


@router.get("/profile", response_model=UserProfileOut)
def get_profile(
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    profile = UserProfileService().get_or_create(db, user_id=user_id)
    db.commit()
    db.refresh(profile)
    return profile


@router.patch("/profile", response_model=UserProfileOut)
def update_profile(
    payload: UserProfileUpdate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_id),
):
    profile = UserProfileService().update(
        db,
        user_id=user_id,
        **payload.model_dump(exclude_unset=True),
    )
    db.commit()
    db.refresh(profile)
    return profile
