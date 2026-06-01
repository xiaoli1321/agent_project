from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.tables import StandardVisionCase, ThresholdVersion, User

DEALER_ID = UUID("11111111-1111-1111-1111-111111111111")

DEFAULT_THRESHOLDS = {
    "inaccuracy": {
        "lowPersist": {"belowMmol": 2.8, "minHours": 4, "max24hMmol": 7.8},
        "noFluctuation": {"floorMmol": 4.5, "minHours": 8, "maxSwingMmol": 1.0},
        "jump": {"deltaMmol": 3.0, "consecutive": 3},
        "deviation": {"within48hDeviationMmol": 7.0, "within48hPairCount": 2, "within48hQualifiedPairCount": 2, "after48hDeviationRangePct": 20, "after48hPairCount": 2, "after48hQualifiedPairCount": 2, "after48hWearDays": 2},
    },
    "deviceAbnormal": {"wearDays": 0, "temporaryAbnormalHours": 3},
    "detachment": {"detachedStatusValue": 1, "wearDays": 14},
    "applicationFailure": {"photoCount": 2, "afterSalesScore": 8, "manualReviewScore": 5},
}


def seed_database(db: Session) -> None:
    user = db.scalar(select(User).where(User.username == "christest@sibionics.com"))
    if not user:
        user = User(
            dealer_id=DEALER_ID,
            username="christest@sibionics.com",
            password_hash="password123",
            display_name="Chris Test",
            dealer_name="Chris Overseas Dealer",
            organization_name="Chris Overseas Dealer",
            organization_type="Distributor",
            region="A Region",
        )
        db.add(user)
        db.flush()
    if not db.scalar(select(ThresholdVersion).where(ThresholdVersion.dealer_id == user.dealer_id, ThresholdVersion.is_active.is_(True))):
        db.add(ThresholdVersion(dealer_id=user.dealer_id, version_no=1, config=DEFAULT_THRESHOLDS, is_active=True, created_by=user.id))
    if not db.scalar(select(StandardVisionCase).where(StandardVisionCase.id == "AF_ASSEMBLY_001")):
        for case_id, subtype in [
            ("AF_ASSEMBLY_001", "Assembly failed"),
            ("AF_NEEDLE_001", "Guiding needle retention"),
            ("AF_EARLY_001", "Early launch"),
            ("AF_LAUNCHER_001", "Launcher fall off"),
            ("AF_REMOVED_001", "Sensor removed from skin"),
            ("AF_ELECTRODE_001", "Exposed Electrodes"),
        ]:
            db.add(StandardVisionCase(id=case_id, subtype=subtype, image_url=f"mock://standard-cases/{case_id}.jpg", description=f"Standard case for {subtype}.", version="case-v1", is_active=True))
    db.commit()

