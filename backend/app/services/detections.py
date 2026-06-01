from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.integrations.mock_cgm import cgm_client
from app.models.tables import BatchTask, DetectRecord, DetectSession, User
from app.rules.engine import run_rules
from app.services.thresholds import get_active_threshold
from app.services.vision import analyze_application_failure


def create_detection(
    db: Session,
    user: User,
    serial_no: str,
    fault_category: str,
    file_ids: list[UUID] | None = None,
    batch_task_id: UUID | None = None,
) -> DetectSession:
    session = DetectSession(
        dealer_id=user.dealer_id,
        batch_task_id=batch_task_id,
        serial_no=serial_no,
        fault_category=fault_category,
        status="processing",
        step_label="Fetching device data",
        progress=20,
        created_by=user.id,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return process_detection(db, user, session.id, file_ids or [])


def process_detection(db: Session, user: User, session_id: UUID, file_ids: list[UUID]) -> DetectSession:
    session = db.get(DetectSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Detection session not found")
    try:
        device = cgm_client.get_device(session.serial_no)
        if not device:
            raise ValueError("Device not found")

        session.step_label = "Fetching CGM series"
        session.progress = 45
        glucose = cgm_client.get_glucose_series(session.serial_no)
        abnormal = cgm_client.get_abnormal_info(session.serial_no)
        threshold = get_active_threshold(db, user)

        vision_result = None
        if session.fault_category == "Application failure":
            vision_result = analyze_application_failure(db, user, file_ids, session.id).result

        session.step_label = "Running rules"
        session.progress = 75
        result = run_rules(session.fault_category, device, glucose, abnormal, threshold.config, vision_result)
        record = DetectRecord(
            session_id=session.id,
            dealer_id=user.dealer_id,
            serial_no=session.serial_no,
            device_type=device["device_type"],
            fault_category=result.fault_category,
            fault_subtype=result.fault_subtype,
            verdict=result.verdict,
            issue_detected=result.issue_detected,
            reasons=result.reasons,
            evidence=result.evidence,
            threshold_snapshot_id=threshold.id,
            created_by=user.id,
        )
        db.add(record)
        session.status = "completed"
        session.step_label = "Completed"
        session.progress = 100
        db.commit()
        db.refresh(session)
        return session
    except Exception as exc:
        session.status = "failed"
        session.step_label = "Failed"
        session.error_message = str(exc)
        session.progress = 100
        db.commit()
        db.refresh(session)
        return session


def create_batch_detection(db: Session, user: User, serial_nos: list[str], fault_category: str) -> BatchTask:
    task = BatchTask(
        dealer_id=user.dealer_id,
        fault_category=fault_category,
        total_count=len(serial_nos),
        status="processing",
        created_by=user.id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    for serial_no in serial_nos:
        create_detection(db, user, serial_no, fault_category, batch_task_id=task.id)

    task.success_count = db.scalar(
        select(func.count()).select_from(DetectSession).where(
            DetectSession.batch_task_id == task.id,
            DetectSession.status == "completed",
        )
    )
    task.failed_count = db.scalar(
        select(func.count()).select_from(DetectSession).where(
            DetectSession.batch_task_id == task.id,
            DetectSession.status == "failed",
        )
    )
    task.status = "completed" if task.failed_count == 0 else "failed"
    db.commit()
    db.refresh(task)
    return task


def session_response(db: Session, session: DetectSession) -> dict:
    record = db.scalar(select(DetectRecord).where(DetectRecord.session_id == session.id))
    return {
        "session_id": session.id,
        "status": session.status,
        "record_id": record.id if record else None,
        "verdict": record.verdict if record else None,
        "fault_subtype": record.fault_subtype if record else None,
        "reasons": record.reasons if record else [],
        "progress": session.progress,
        "step_label": session.step_label,
        "error_message": session.error_message,
    }

