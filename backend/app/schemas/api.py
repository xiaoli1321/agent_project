from datetime import datetime
from uuid import UUID

from pydantic import AliasChoices, BaseModel, Field


class LoginRequest(BaseModel):
    email: str = Field(validation_alias=AliasChoices("email", "username"))
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class AgentClassifyRequest(BaseModel):
    message: str


class AgentClassifyResponse(BaseModel):
    fault_category: str | None
    confidence: float
    message: str
    manual_review: bool = False


class DeviceResponse(BaseModel):
    serial_no: str
    device_type: str
    device_status: str
    raw_device_status: int
    activation_status: str
    activated_at: str
    wear_days: float
    wear_hours: int
    latest_upload_at: str
    service_card_status: str
    fall_off_status: str
    expected_fault_category: str
    expected_fault_subtype: str
    expected_after_sales: str
    notes: str


class BatchDeviceQueryRequest(BaseModel):
    serial_nos: list[str] = Field(min_length=1)


class DetectionCreateRequest(BaseModel):
    serial_no: str
    fault_category: str
    file_ids: list[UUID] = []


class BatchDetectionCreateRequest(BaseModel):
    serial_nos: list[str] = Field(min_length=1)
    fault_category: str


class DetectionResponse(BaseModel):
    session_id: UUID
    status: str
    record_id: UUID | None = None
    verdict: str | None = None
    fault_subtype: str | None = None
    reasons: list[str] = []
    progress: int = 0
    step_label: str = "Created"
    error_message: str | None = None


class BatchTaskResponse(BaseModel):
    task_id: UUID
    status: str
    total_count: int
    success_count: int
    failed_count: int
    sessions: list[DetectionResponse] = []


class ThresholdSaveRequest(BaseModel):
    config: dict


class ThresholdResponse(BaseModel):
    id: UUID
    version_no: int
    config: dict
    is_active: bool
    created_at: datetime


class FeedbackRequest(BaseModel):
    feedback_status: str
    reject_reason: str | None = None


class DetectRecordResponse(BaseModel):
    id: UUID
    session_id: UUID
    serial_no: str
    device_type: str
    fault_category: str
    fault_subtype: str
    verdict: str
    issue_detected: bool
    reasons: list
    evidence: dict
    threshold_snapshot_id: UUID
    feedback_status: str
    reject_reason: str | None
    created_at: datetime


class RecordsPageResponse(BaseModel):
    items: list[DetectRecordResponse]
    total: int


class DashboardStatsResponse(BaseModel):
    total: int
    allowed: int
    not_allowed: int
    pending: int


class FileUploadResponse(BaseModel):
    id: UUID
    file_name: str
    file_url: str
    file_type: str


class VisionAnalyzeRequest(BaseModel):
    file_ids: list[UUID] = Field(min_length=1)
    session_id: UUID | None = None


class VisionAnalyzeResponse(BaseModel):
    id: UUID
    result: dict
