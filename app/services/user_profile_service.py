from typing import Any

from sqlalchemy.orm import Session

from app.storage.models import UserProfile


class UserProfileService:
    def get_or_create(self, db: Session, *, user_id: str) -> UserProfile:
        profile = db.query(UserProfile).filter(UserProfile.user_id == user_id).first()
        if profile:
            self._normalize_json_fields(profile)
            return profile

        profile = UserProfile(
            user_id=user_id,
            preferences_json={},
            memory_json={},
        )
        db.add(profile)
        db.flush()
        return profile

    def update(self, db: Session, *, user_id: str, **updates: Any) -> UserProfile:
        profile = self.get_or_create(db, user_id=user_id)
        allowed_fields = {
            "display_name",
            "role",
            "company_name",
            "default_industry",
            "preferences_json",
            "memory_json",
        }
        for key, value in updates.items():
            if key in allowed_fields:
                if key in {"preferences_json", "memory_json"}:
                    setattr(profile, key, value if isinstance(value, dict) else {})
                else:
                    setattr(profile, key, value)
        self._normalize_json_fields(profile)
        db.flush()
        return profile

    @staticmethod
    def _normalize_json_fields(profile: UserProfile) -> None:
        profile.preferences_json = profile.preferences_json or {}
        profile.memory_json = profile.memory_json or {}
