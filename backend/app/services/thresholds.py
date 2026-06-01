from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.tables import ThresholdVersion, User
from app.services.seed import DEFAULT_THRESHOLDS


def get_active_threshold(db: Session, user: User) -> ThresholdVersion:
    threshold = db.scalar(select(ThresholdVersion).where(ThresholdVersion.dealer_id == user.dealer_id, ThresholdVersion.is_active.is_(True)))
    if threshold:
        return threshold
    threshold = ThresholdVersion(dealer_id=user.dealer_id, version_no=1, config=DEFAULT_THRESHOLDS, is_active=True, created_by=user.id)
    db.add(threshold)
    db.commit()
    db.refresh(threshold)
    return threshold


def save_threshold(db: Session, user: User, config: dict) -> ThresholdVersion:
    latest_version = db.scalar(select(func.max(ThresholdVersion.version_no)).where(ThresholdVersion.dealer_id == user.dealer_id)) or 0
    db.execute(update(ThresholdVersion).where(ThresholdVersion.dealer_id == user.dealer_id).values(is_active=False))
    threshold = ThresholdVersion(dealer_id=user.dealer_id, version_no=latest_version + 1, config=config, is_active=True, created_by=user.id)
    db.add(threshold)
    db.commit()
    db.refresh(threshold)
    return threshold


def reset_threshold(db: Session, user: User) -> ThresholdVersion:
    return save_threshold(db, user, DEFAULT_THRESHOLDS)

