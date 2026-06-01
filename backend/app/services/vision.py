from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.tables import User, VisionAnalysisResult

APPLICATION_FAILURE_ORDER = ["Assembly failed", "Guiding needle retention", "Early launch", "Launcher fall off", "Sensor removed from skin", "Exposed Electrodes"]


def analyze_application_failure(db: Session, user: User, file_ids: list[UUID], session_id: UUID | None = None) -> VisionAnalysisResult:
    subtype = APPLICATION_FAILURE_ORDER[len(file_ids) % len(APPLICATION_FAILURE_ORDER)]
    result = {
        "category": "application_failure",
        "subtype": subtype,
        "score": 8 if len(file_ids) >= 2 else 5,
        "evidence": ["Mock visual comparison used until the real vision model is configured.", "Standard case prompt flow is preserved."],
        "reason": f"The uploaded photos are closest to the standard case: {subtype}.",
        "matched_case_id": "AF_ASSEMBLY_001",
        "need_manual_review": len(file_ids) < 2,
    }
    row = VisionAnalysisResult(dealer_id=user.dealer_id, session_id=session_id, model_name=settings.vision_model_name, prompt_version=settings.prompt_version, case_version=settings.case_version, input_file_ids=[str(file_id) for file_id in file_ids], result=result)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row

