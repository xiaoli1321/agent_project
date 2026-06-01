from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.classifier import classify_fault
from app.core.database import get_db
from app.core.security import create_access_token, get_current_user, verify_password
from app.integrations.mock_cgm import cgm_client
from app.models.tables import BatchTask, DetectRecord, DetectSession, UploadedFile, User
from app.schemas.api import (
    AgentClassifyRequest,
    AgentClassifyResponse,
    BatchDetectionCreateRequest,
    BatchDeviceQueryRequest,
    BatchTaskResponse,
    DashboardStatsResponse,
    DetectionCreateRequest,
    DetectionResponse,
    DeviceResponse,
    FeedbackRequest,
    FileUploadResponse,
    LoginRequest,
    RecordsPageResponse,
    ThresholdResponse,
    ThresholdSaveRequest,
    TokenResponse,
    VisionAnalyzeRequest,
    VisionAnalyzeResponse,
)
from app.services.detections import create_batch_detection, create_detection, session_response
from app.services.thresholds import get_active_threshold, reset_threshold, save_threshold
from app.services.vision import analyze_application_failure

router = APIRouter()


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.username == payload.username, User.status == "active"))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return TokenResponse(access_token=create_access_token(user), user=_user_payload(user))


@router.get("/auth/me")
def me(user: User = Depends(get_current_user)) -> dict:
    return _user_payload(user)


@router.post("/agent/classify", response_model=AgentClassifyResponse)
def classify(payload: AgentClassifyRequest, _: User = Depends(get_current_user)) -> dict:
    return classify_fault(payload.message)


@router.get("/devices/{serial_no}", response_model=DeviceResponse)
def get_device(serial_no: str, _: User = Depends(get_current_user)) -> dict:
    device = cgm_client.get_device(serial_no)
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    return device


@router.get("/devices/search", response_model=list[DeviceResponse])
def search_devices(keyword: str = Query(min_length=1), _: User = Depends(get_current_user)) -> list[dict]:
    return cgm_client.search_devices(keyword)


@router.post("/devices/batch-query", response_model=list[DeviceResponse])
def batch_query_devices(payload: BatchDeviceQueryRequest, _: User = Depends(get_current_user)) -> list[dict]:
    return cgm_client.batch_get_devices(payload.serial_nos)


@router.post("/detections", response_model=DetectionResponse)
def create_single_detection(payload: DetectionCreateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    session = create_detection(db, user, payload.serial_no, payload.fault_category, payload.file_ids)
    return session_response(db, session)


@router.get("/detections/{session_id}", response_model=DetectionResponse)
def get_detection(session_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    session = db.scalar(select(DetectSession).where(DetectSession.id == session_id, DetectSession.dealer_id == user.dealer_id))
    if not session:
        raise HTTPException(status_code=404, detail="Detection session not found")
    return session_response(db, session)


@router.post("/detections/batch", response_model=BatchTaskResponse)
def create_batch(payload: BatchDetectionCreateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    task = create_batch_detection(db, user, payload.serial_nos, payload.fault_category)
    return _batch_response(db, task)


@router.get("/batch-tasks/{task_id}", response_model=BatchTaskResponse)
def get_batch_task(task_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    task = db.scalar(select(BatchTask).where(BatchTask.id == task_id, BatchTask.dealer_id == user.dealer_id))
    if not task:
        raise HTTPException(status_code=404, detail="Batch task not found")
    return _batch_response(db, task)


@router.get("/thresholds/current", response_model=ThresholdResponse)
def current_threshold(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_active_threshold(db, user)


@router.post("/thresholds", response_model=ThresholdResponse)
def save_current_threshold(payload: ThresholdSaveRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return save_threshold(db, user, payload.config)


@router.post("/thresholds/reset", response_model=ThresholdResponse)
def reset_current_threshold(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return reset_threshold(db, user)


@router.post("/files/images", response_model=FileUploadResponse)
def upload_image(image: UploadFile = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = UploadedFile(dealer_id=user.dealer_id, file_name=image.filename or "upload.jpg", file_url=f"mock://uploads/{image.filename or 'upload.jpg'}", file_type=image.content_type or "application/octet-stream", created_by=user.id)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.post("/vision/application-failure/analyze", response_model=VisionAnalyzeResponse)
def analyze_vision(payload: VisionAnalyzeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = analyze_application_failure(db, user, payload.file_ids, payload.session_id)
    return {"id": result.id, "result": result.result}


@router.get("/records", response_model=RecordsPageResponse)
def list_records(user: User = Depends(get_current_user), db: Session = Depends(get_db), fault_category: str | None = None, verdict: str | None = None, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)) -> dict:
    stmt = select(DetectRecord).where(DetectRecord.dealer_id == user.dealer_id)
    if fault_category:
        stmt = stmt.where(DetectRecord.fault_category == fault_category)
    if verdict:
        stmt = stmt.where(DetectRecord.verdict == verdict)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(DetectRecord.created_at.desc()).limit(limit).offset(offset)).all()
    return {"items": items, "total": total}


@router.get("/records/stats", response_model=DashboardStatsResponse)
def record_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    total = db.scalar(select(func.count()).select_from(DetectRecord).where(DetectRecord.dealer_id == user.dealer_id))
    allowed = db.scalar(select(func.count()).select_from(DetectRecord).where(DetectRecord.dealer_id == user.dealer_id, DetectRecord.verdict == "Replacement Eligible"))
    not_allowed = db.scalar(select(func.count()).select_from(DetectRecord).where(DetectRecord.dealer_id == user.dealer_id, DetectRecord.verdict == "Not Eligible"))
    pending = db.scalar(select(func.count()).select_from(DetectRecord).where(DetectRecord.dealer_id == user.dealer_id, DetectRecord.verdict == "Under Review"))
    return {"total": total, "allowed": allowed, "not_allowed": not_allowed, "pending": pending}


@router.get("/records/export")
def export_records(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(DetectRecord).where(DetectRecord.dealer_id == user.dealer_id)).all()
    return {"file_name": "detect-records.csv", "rows": [{"sn": row.serial_no, "fault_category": row.fault_category, "fault_subtype": row.fault_subtype, "verdict": row.verdict, "created_at": row.created_at.isoformat()} for row in rows]}


@router.get("/records/{record_id}")
def get_record(record_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    record = db.scalar(select(DetectRecord).where(DetectRecord.id == record_id, DetectRecord.dealer_id == user.dealer_id))
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    return record


@router.post("/records/{record_id}/feedback")
def feedback(record_id: UUID, payload: FeedbackRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    record = db.scalar(select(DetectRecord).where(DetectRecord.id == record_id, DetectRecord.dealer_id == user.dealer_id))
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    if payload.feedback_status not in {"adopted", "rejected", "none"}:
        raise HTTPException(status_code=422, detail="feedback_status must be adopted, rejected, or none")
    record.feedback_status = payload.feedback_status
    record.reject_reason = payload.reject_reason if payload.feedback_status == "rejected" else None
    db.commit()
    db.refresh(record)
    return record


def _batch_response(db: Session, task: BatchTask) -> dict:
    sessions = db.scalars(select(DetectSession).where(DetectSession.batch_task_id == task.id).order_by(DetectSession.created_at.asc())).all()
    return {"task_id": task.id, "status": task.status, "total_count": task.total_count, "success_count": task.success_count, "failed_count": task.failed_count, "sessions": [session_response(db, session) for session in sessions]}


def _user_payload(user: User) -> dict:
    return {"id": str(user.id), "email": user.username, "displayName": user.display_name, "dealerId": str(user.dealer_id), "dealerName": user.dealer_name, "organizationName": user.organization_name, "organizationType": user.organization_type, "region": user.region}

