from typing import TypedDict

from langgraph.graph import END, StateGraph


class ClassifierState(TypedDict):
    message: str
    result: dict


def classify_fault(message: str) -> dict:
    graph = _build_graph()
    state = graph.invoke({"message": message, "result": {}})
    return state["result"]


def _build_graph():
    workflow = StateGraph(ClassifierState)
    workflow.add_node("keyword_classifier", _keyword_classifier)
    workflow.set_entry_point("keyword_classifier")
    workflow.add_edge("keyword_classifier", END)
    return workflow.compile()


def _keyword_classifier(state: ClassifierState) -> ClassifierState:
    message = state["message"]
    text = message.lower()
    if any(word in text for word in ["fall off", "fallen", "detached", "drop", "脱落"]):
        state["result"] = _hit("Sensor falling off", 0.9)
        return state
    if any(word in text for word in ["abnormal", "warm", "error", "replace", "初始化", "异常"]):
        state["result"] = _hit("Sensor Abnormal", 0.86)
        return state
    if any(word in text for word in ["needle", "launcher", "assembly", "application", "photo", "植入", "针"]):
        state["result"] = _hit("Application failure", 0.84)
        return state
    if any(word in text for word in ["glucose", "bgm", "low", "fluctuation", "jump", "data", "血糖", "偏差"]):
        state["result"] = _hit("Data accuracy", 0.82)
        return state
    state["result"] = {"fault_category": None, "confidence": 0.1, "message": "Sorry, the issue you describe is not related to CGM for the time being.", "manual_review": True}
    return state


def _hit(category: str, confidence: float) -> dict:
    return {"fault_category": category, "confidence": confidence, "message": f"According to our AI Agent's judgment, the current issue may be {category}.", "manual_review": False}
