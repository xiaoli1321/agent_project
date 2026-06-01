from copy import deepcopy
from datetime import datetime, timedelta

CUSTOMER_EMAIL = "christest@sibionics.com"

MOCK_DEVICES: list[dict] = [
    ("P2251212806JND44", "abnormal", 1, 6, 5, True, "not_fallen_off", 0, 0, "persistent_low", "Data accuracy", "Persistent Low Glucose Detected", "Replacement Eligible"),
    ("P2251212807KPD52", "abnormal", 1, 8, 2, True, "not_fallen_off", 0, 0, "no_fluctuation", "Data accuracy", "No Fluctuation Detected", "Replacement Eligible"),
    ("P2251212816UYN48", "abnormal", 1, 6, 18, True, "not_fallen_off", 0, 0, "jump", "Data accuracy", "Glucose Jump Pattern Detected", "Replacement Eligible"),
    ("P2251212823BFV10", "wearing", 1, 0, 6, True, "not_fallen_off", 0, 0, "deviation", "Data accuracy", "Data Deviation Detected", "Replacement Eligible"),
    ("P2251212809MRF71", "abnormal", 1, 7, 4, True, "fallen_off", 0, 0, "normal", "Sensor falling off", "Fall-out detected", "Replacement Eligible"),
    ("P2251212810NSG88", "abnormal", 4, 0, 1, True, "not_fallen_off", 0, 45, "normal", "Sensor Abnormal", "Initialization abnormality", "Replacement Eligible"),
    ("P2251212820YCS85", "abnormal", 6, 0, 11, True, "not_fallen_off", 2, 260, "normal", "Sensor Abnormal", "Temporary sensor abnormality", "Replacement Eligible"),
    ("P2251212813RVK19", "wearing", 1, 0, 0, True, "not_fallen_off", 0, 0, "normal", "Application failure", "Application failure", "Replacement Eligible"),
]


def _build_devices() -> dict[str, dict]:
    devices = {}
    for sn, status, raw_status, wear_days, wear_hours, service_card, fall_status, alarm, abnormal_minutes, pattern, category, subtype, verdict in MOCK_DEVICES:
        devices[sn] = {
            "email": CUSTOMER_EMAIL,
            "sn": sn,
            "type": "GS1",
            "status": status,
            "raw_device_status": raw_status,
            "activatedAt": "2026-04-18 07:40",
            "wearDays": wear_days,
            "wearHours": wear_hours,
            "lastDataAt": "2026-04-18 08:41",
            "hasServiceCard": service_card,
            "fallOffStatus": fall_status,
            "latestAlarmStatus": alarm,
            "abnormalDurationMinutes": abnormal_minutes,
            "glucosePattern": pattern,
            "fault": {
                "faultCategory": category,
                "faultSubtype": subtype,
                "expectedAfterSales": verdict,
                "notes": f"Mock device seeded for {category} / {subtype}.",
            },
        }
    return devices


class MockCgmClient:
    def __init__(self) -> None:
        self.devices = _build_devices()

    def get_device(self, serial_no: str) -> dict | None:
        device = self.devices.get(serial_no)
        return self._to_api_device(device) if device else None

    def search_devices(self, keyword: str) -> list[dict]:
        needle = keyword.strip().upper()
        return [self._to_api_device(device) for sn, device in self.devices.items() if needle in sn.upper()]

    def batch_get_devices(self, serial_nos: list[str]) -> list[dict]:
        return [device for sn in serial_nos if (device := self.get_device(sn))]

    def get_glucose_series(self, serial_no: str) -> dict:
        pattern = self.devices[serial_no].get("glucosePattern", "normal")
        return {"serial_no": serial_no, "points": self._pattern_points(pattern)}

    def get_abnormal_info(self, serial_no: str) -> dict:
        device = self.devices[serial_no]
        return {
            "serial_no": serial_no,
            "latest_alarm_status": device["latestAlarmStatus"],
            "abnormal_started_at": "2026-04-18T05:00:00+08:00",
            "abnormal_duration_minutes": device["abnormalDurationMinutes"],
            "raw_device_status": device["raw_device_status"],
        }

    def _to_api_device(self, device: dict) -> dict:
        raw = deepcopy(device)
        return {
            "serial_no": raw["sn"],
            "device_type": raw["type"],
            "device_status": raw["status"],
            "raw_device_status": raw["raw_device_status"],
            "activation_status": "activated",
            "activated_at": raw["activatedAt"],
            "wear_days": raw["wearDays"],
            "wear_hours": raw["wearHours"],
            "latest_upload_at": raw["lastDataAt"],
            "service_card_status": "valid" if raw["hasServiceCard"] else "missing",
            "fall_off_status": raw["fallOffStatus"],
            "expected_fault_category": raw["fault"]["faultCategory"],
            "expected_fault_subtype": raw["fault"]["faultSubtype"],
            "expected_after_sales": raw["fault"]["expectedAfterSales"],
            "notes": raw["fault"]["notes"],
        }

    def _pattern_points(self, pattern: str) -> list[dict]:
        start = datetime(2026, 4, 18, 0, 0)
        patterns = {
            "persistent_low": [2.6] * 10 + [3.2, 3.5],
            "no_fluctuation": [4.1, 4.1, 4.2, 4.1, 4.0, 4.1, 4.1, 4.2, 4.1, 4.1, 4.2, 4.1, 4.1, 4.2, 4.1, 4.1, 4.2],
            "jump": [5.0, 8.4, 4.8, 8.2, 4.6, 8.0],
            "normal": [5.2, 5.6, 6.1, 5.8, 6.0, 6.3],
            "deviation": [5.2, 5.6, 6.1, 5.8, 6.0, 6.3],
        }
        return [
            {"timestamp": (start + timedelta(minutes=30 * idx)).isoformat() + "+08:00", "glucose": value, "unit": "mmol/L", "alarm_status": 0}
            for idx, value in enumerate(patterns.get(pattern, patterns["normal"]))
        ]


cgm_client = MockCgmClient()

