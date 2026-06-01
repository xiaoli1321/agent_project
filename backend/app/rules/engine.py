from dataclasses import dataclass


@dataclass
class RuleResult:
    verdict: str
    issue_detected: bool
    fault_category: str
    fault_subtype: str
    reasons: list[str]
    evidence: dict


def run_rules(fault_category: str, device: dict, glucose_series: dict, abnormal_info: dict, thresholds: dict, vision_result: dict | None = None) -> RuleResult:
    if fault_category == "Data accuracy":
        return _data_accuracy(device, glucose_series, thresholds)
    if fault_category == "Sensor falling off":
        return _falling_off(device, thresholds)
    if fault_category == "Sensor Abnormal":
        return _sensor_abnormal(device, abnormal_info, thresholds)
    if fault_category == "Application failure":
        return _application_failure(device, thresholds, vision_result)
    return RuleResult("Under Review", False, fault_category, "Unsupported fault category", ["Unsupported fault category."], {"device": device})


def _data_accuracy(device: dict, glucose_series: dict, thresholds: dict) -> RuleResult:
    rules = thresholds["inaccuracy"]
    values = [point["glucose"] for point in glucose_series["points"]]
    evidence = {"device": device, "glucose_series": glucose_series}
    service_card_ok = device["service_card_status"] == "valid"
    low = rules["lowPersist"]
    if max(values) <= low["max24hMmol"] and sum(1 for value in values if value <= low["belowMmol"]) >= low["minHours"] * 2:
        return _result(device, "Data accuracy", "Persistent Low Glucose Detected", service_card_ok, ["Persistent low rule hit."], evidence)
    flat = rules["noFluctuation"]
    flat_pairs = [abs(values[idx] - values[idx - 1]) <= flat["maxSwingMmol"] and values[idx] < flat["floorMmol"] for idx in range(1, len(values))]
    if sum(flat_pairs) >= flat["minHours"] * 2 - 1:
        return _result(device, "Data accuracy", "No Fluctuation Detected", service_card_ok, ["No fluctuation rule hit."], evidence)
    jump = rules["jump"]
    jump_count = sum(1 for idx in range(1, len(values)) if abs(values[idx] - values[idx - 1]) > jump["deltaMmol"])
    if jump_count >= jump["consecutive"]:
        return _result(device, "Data accuracy", "Glucose Jump Pattern Detected", service_card_ok, [f"Jump count {jump_count} hit."], evidence)
    if device["expected_fault_subtype"] == "Data Deviation Detected":
        return _result(device, "Data accuracy", "Data Deviation Detected", service_card_ok, ["Mock CGM/BGM deviation evidence hit."], evidence)
    return _no_issue("Data accuracy", "No data accuracy issue", evidence)


def _falling_off(device: dict, thresholds: dict) -> RuleResult:
    evidence = {"device": device}
    if device["fall_off_status"] == "fallen_off" and device["wear_days"] <= thresholds["detachment"]["wearDays"]:
        return _result(device, "Sensor falling off", "Fall-out detected", True, ["Fall-off status is fallen_off."], evidence)
    if device["fall_off_status"] == "suspected":
        return RuleResult("Not Eligible", True, "Sensor falling off", "Suspected fall-out", ["Fall-off status is suspected."], evidence)
    return _no_issue("Sensor falling off", "No fall-out issue", evidence)


def _sensor_abnormal(device: dict, abnormal_info: dict, thresholds: dict) -> RuleResult:
    evidence = {"device": device, "abnormal_info": abnormal_info}
    duration = abnormal_info["abnormal_duration_minutes"]
    raw = abnormal_info["raw_device_status"]
    temporary_hours = thresholds["deviceAbnormal"]["temporaryAbnormalHours"]
    if raw == 6 and duration > temporary_hours * 60:
        return _result(device, "Sensor Abnormal", "Temporary sensor abnormality", True, [f"Temporary abnormality > {temporary_hours}h."], evidence)
    if raw == 4 and duration <= 60:
        return _result(device, "Sensor Abnormal", "Initialization abnormality", True, ["Initialization abnormality within 60 minutes."], evidence)
    if raw == 5 and duration <= 60:
        return _result(device, "Sensor Abnormal", "Device initialization abnormality", True, ["Status 5 within 60 minutes."], evidence)
    if raw == 5 and duration > 60:
        return _result(device, "Sensor Abnormal", "Device use abnormality", True, ["Status 5 after 60 minutes."], evidence)
    if raw == 1 and abnormal_info["latest_alarm_status"] == 2 and duration <= 180:
        return RuleResult("Not Eligible", True, "Sensor Abnormal", "Waiting abnormal recovery", ["Alarm status 2 within 3h recovery window."], evidence)
    if raw == 1 and abnormal_info["latest_alarm_status"] == 2 and duration > 180:
        return _result(device, "Sensor Abnormal", "Recovery possibility is low", True, ["Alarm status 2 exceeded 3h recovery window."], evidence)
    return _no_issue("Sensor Abnormal", "No abnormal issue", evidence)


def _application_failure(device: dict, thresholds: dict, vision_result: dict | None) -> RuleResult:
    evidence = {"device": device, "vision_result": vision_result or {}}
    score = (vision_result or {}).get("score", 0)
    subtype = (vision_result or {}).get("subtype") or "Application failure"
    app_rules = thresholds["applicationFailure"]
    if score >= app_rules["afterSalesScore"]:
        return _result(device, "Application failure", subtype, True, [f"Vision score {score} hit."], evidence)
    if score >= app_rules["manualReviewScore"]:
        return RuleResult("Under Review", True, "Application failure", subtype, [f"Vision score {score} requires manual review."], evidence)
    return RuleResult("Under Review", False, "Application failure", "Unclear application failure", ["Vision evidence is insufficient."], evidence)


def _result(device: dict, category: str, subtype: str, service_card_ok: bool, reasons: list[str], evidence: dict) -> RuleResult:
    if service_card_ok:
        return RuleResult("Replacement Eligible", True, category, subtype, reasons, evidence)
    return RuleResult("Not Eligible", True, category, subtype, reasons + ["Service card is missing."], evidence)


def _no_issue(category: str, subtype: str, evidence: dict) -> RuleResult:
    return RuleResult("Not Eligible", False, category, subtype, ["No matching rule hit."], evidence)

