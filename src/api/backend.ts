import { defaultThresholdProfile } from '@/composables/thresholdProfile';
import type { AccountProfile } from '@/types/account';
import type { AfterSalesResult, Device, DeviceStatus, FaultCategory } from '@/types/device';
import type { DetectRecord, DetectSession, VerdictAdoption } from '@/types/record';
import type { ThresholdProfile } from '@/types/threshold';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1';
const TOKEN_STORAGE_KEY = 'si-overseas-api-token';

interface BackendUser {
  id: string;
  email: string;
  displayName: string;
  dealerId: string;
  dealerName: string;
  organizationName: string;
  organizationType: AccountProfile['organizationType'];
  region: string;
}

interface BackendDevice {
  serial_no: string;
  device_type: Device['type'];
  device_status: DeviceStatus;
  raw_device_status: number;
  activated_at: string;
  wear_days: number;
  wear_hours: number;
  latest_upload_at: string;
  service_card_status: string;
  fall_off_status: string;
  expected_fault_category: FaultCategory;
  expected_fault_subtype: string;
  expected_after_sales: AfterSalesResult;
  notes: string;
}

interface BackendThreshold {
  id: string;
  version_no: number;
  config: ThresholdProfile['rules'];
  created_at: string;
}

interface BackendDetection {
  session_id: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  record_id: string | null;
  verdict: AfterSalesResult | null;
  fault_subtype: string | null;
  reasons: string[];
  progress: number;
  step_label: string;
  error_message: string | null;
}

interface BackendRecord {
  id: string;
  session_id: string;
  serial_no: string;
  device_type: Device['type'];
  fault_category: FaultCategory;
  fault_subtype: string;
  verdict: AfterSalesResult;
  issue_detected: boolean;
  reasons: string[];
  evidence: {
    device?: BackendDevice;
    [key: string]: unknown;
  };
  threshold_snapshot_id: string;
  feedback_status: 'none' | 'adopted' | 'rejected';
  reject_reason: string | null;
  created_at: string;
}

interface BackendRecordsPage {
  items: BackendRecord[];
  total: number;
}

interface BackendBatchTask {
  task_id: string;
  status: string;
  total_count: number;
  success_count: number;
  failed_count: number;
  sessions: BackendDetection[];
}

interface BackendStats {
  total: number;
  allowed: number;
  not_allowed: number;
  pending: number;
}

function getToken() {
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

function setToken(token: string) {
  window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
}

export function clearBackendToken() {
  window.localStorage.removeItem(TOKEN_STORAGE_KEY);
}

export function isBackendAuthenticated() {
  return Boolean(getToken());
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
  });
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `Request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}

function mapUser(user: BackendUser): AccountProfile {
  return {
    email: user.email,
    password: '',
    displayName: user.displayName,
    role: 'manager',
    dealerId: user.dealerId,
    dealerName: user.dealerName,
    organizationName: user.organizationName,
    organizationType: user.organizationType,
    region: user.region,
  };
}

export function mapBackendDevice(device: BackendDevice, email = 'christest@sibionics.com'): Device {
  return {
    email,
    sn: device.serial_no,
    type: device.device_type,
    status: device.device_status,
    activatedAt: device.activated_at,
    wearDays: Math.floor(device.wear_days),
    wearHours: device.wear_hours,
    lastDataAt: device.latest_upload_at,
    hasServiceCard: device.service_card_status === 'valid',
    fault: {
      faultCategory: device.expected_fault_category,
      faultSubtype: device.expected_fault_subtype,
      expectedAfterSales: device.expected_after_sales,
      notes: device.notes,
    },
  };
}

function verdictAdoption(status: BackendRecord['feedback_status']): VerdictAdoption {
  if (status === 'adopted') return 'Yes';
  if (status === 'rejected') return 'No';
  return 'Not recorded';
}

export function mapBackendRecord(record: BackendRecord, account: AccountProfile): DetectRecord {
  const device = record.evidence.device;
  return {
    id: record.id,
    sn: record.serial_no,
    email: account.email,
    initiatorEmail: account.email,
    initiatorName: account.displayName,
    dealerId: account.dealerId,
    dealerName: account.dealerName,
    organizationName: account.organizationName,
    organizationType: account.organizationType,
    region: account.region,
    deviceType: record.device_type,
    faultCategory: record.fault_category,
    faultSubtype: record.fault_subtype,
    conclusion: record.issue_detected ? 'Issue Detected' : 'No Issue',
    afterSales: record.verdict,
    timestamp: record.created_at,
    thresholdProfileVersion: defaultThresholdProfile.version,
    thresholdSnapshot: defaultThresholdProfile,
    reasonSummary: record.reasons.join(' '),
    verdictAdoption: verdictAdoption(record.feedback_status),
    verdictRejectionReason: record.reject_reason ?? '',
    ...(device ? { email: account.email } : {}),
  };
}

export function mapBackendSession(session: BackendDetection, sn: string, faultCategory: FaultCategory): DetectSession {
  return {
    id: session.session_id,
    sn,
    faultCategory,
    status: session.status === 'completed' ? 'complete' : 'processing',
    startedAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
    recordId: session.record_id ?? undefined,
    stepLabel: session.step_label,
    progress: session.progress,
  };
}

function mapThreshold(row: BackendThreshold): ThresholdProfile {
  return {
    version: row.version_no,
    savedAt: row.created_at,
    rules: row.config,
  };
}

export const backendApi = {
  async login(username: string, password: string) {
    const response = await request<{ access_token: string; user: BackendUser }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    });
    setToken(response.access_token);
    return mapUser(response.user);
  },

  async me() {
    return mapUser(await request<BackendUser>('/auth/me'));
  },

  async classify(message: string) {
    return request<{ fault_category: FaultCategory | null; confidence: number; message: string; manual_review: boolean }>('/agent/classify', {
      method: 'POST',
      body: JSON.stringify({ message }),
    });
  },

  async searchDevices(keyword: string, email: string) {
    const rows = await request<BackendDevice[]>(`/devices/search?keyword=${encodeURIComponent(keyword)}`);
    return rows.map(row => mapBackendDevice(row, email));
  },

  async getDevice(serialNo: string, email: string) {
    return mapBackendDevice(await request<BackendDevice>(`/devices/${encodeURIComponent(serialNo)}`), email);
  },

  async batchQueryDevices(serialNos: string[], email: string) {
    const rows = await request<BackendDevice[]>('/devices/batch-query', {
      method: 'POST',
      body: JSON.stringify({ serial_nos: serialNos }),
    });
    return rows.map(row => mapBackendDevice(row, email));
  },

  async createDetection(serialNo: string, faultCategory: FaultCategory, fileIds: string[] = []) {
    return request<BackendDetection>('/detections', {
      method: 'POST',
      body: JSON.stringify({ serial_no: serialNo, fault_category: faultCategory, file_ids: fileIds }),
    });
  },

  async createBatchDetection(serialNos: string[], faultCategory: FaultCategory) {
    return request<BackendBatchTask>('/detections/batch', {
      method: 'POST',
      body: JSON.stringify({ serial_nos: serialNos, fault_category: faultCategory }),
    });
  },

  async getRecords(account: AccountProfile) {
    const page = await request<BackendRecordsPage>('/records?limit=200');
    return page.items.map(row => mapBackendRecord(row, account));
  },

  async getStats() {
    const stats = await request<BackendStats>('/records/stats');
    return {
      total: stats.total,
      allowed: stats.allowed,
      notAllowed: stats.not_allowed,
      pending: stats.pending,
    };
  },

  async currentThreshold() {
    return mapThreshold(await request<BackendThreshold>('/thresholds/current'));
  },

  async saveThreshold(profile: ThresholdProfile) {
    return mapThreshold(await request<BackendThreshold>('/thresholds', {
      method: 'POST',
      body: JSON.stringify({ config: profile.rules }),
    }));
  },

  async resetThreshold() {
    return mapThreshold(await request<BackendThreshold>('/thresholds/reset', { method: 'POST' }));
  },

  async updateFeedback(recordId: string, adoption: VerdictAdoption, reason = '') {
    const feedback_status = adoption === 'Yes' ? 'adopted' : adoption === 'No' ? 'rejected' : 'none';
    return request<BackendRecord>(`/records/${recordId}/feedback`, {
      method: 'POST',
      body: JSON.stringify({ feedback_status, reject_reason: reason }),
    });
  },

  async uploadMockImage(fileName: string) {
    const form = new FormData();
    form.append('image', new Blob(['mock image'], { type: 'image/jpeg' }), fileName);
    return request<{ id: string }>('/files/images', {
      method: 'POST',
      body: form,
    });
  },
};

