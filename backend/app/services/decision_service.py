from datetime import datetime, timezone
from bson import ObjectId

from app.database import (
    evidence,
    conflicts,
    decisions,
    audit_logs,
    feedback,
    prediction_history,
)


def _utc_now():
    return datetime.now(timezone.utc)


def _serialize_id(value):
    return str(value) if isinstance(value, ObjectId) else value


def calculate_trust_score(customer_id: str):
    all_evidence = list(evidence.find({"customer_id": customer_id}))
    verified = [x for x in all_evidence if x.get("status") == "Verified"]
    pending = [x for x in all_evidence if x.get("status") == "Pending"]
    rejected = [x for x in all_evidence if x.get("status") == "Rejected"]

    avg_reliability = (
        sum(float(x.get("reliability_score", 0.5)) for x in verified) / len(verified)
        if verified else 0.0
    )
    base_score = avg_reliability * 100

    open_conflicts = list(conflicts.find({"customer_id": customer_id, "status": "Open"}))
    penalty_map = {"High": 25, "Medium": 15, "Low": 5}
    conflict_penalty = sum(penalty_map.get(x.get("severity"), 5) for x in open_conflicts)
    pending_penalty = min(len(pending) * 3, 15)
    rejected_penalty = min(len(rejected) * 5, 20)

    final_score = max(0.0, min(100.0, base_score - conflict_penalty - pending_penalty - rejected_penalty))
    level = "High" if final_score >= 75 else "Medium" if final_score >= 40 else "Low"

    return {
        "customer_id": customer_id,
        "trust_score": round(final_score, 2),
        "trust_level": level,
        "verified_evidence": len(verified),
        "pending_evidence": len(pending),
        "rejected_evidence": len(rejected),
        "open_conflicts": len(open_conflicts),
        "conflict_penalty": conflict_penalty,
        "pending_penalty": pending_penalty,
        "rejected_penalty": rejected_penalty,
        "message": "Trust score calculated from current evidence and open conflicts.",
    }


def _latest_prediction(customer_id):
    return prediction_history.find_one(
        {"customer_id": customer_id}, sort=[("created_at", -1)]
    )


def _customer_feedback(customer_id):
    """Use customer_id when present; support older feedback via prediction lookup."""
    rows = list(feedback.find({"customer_id": customer_id}).sort("submitted_at", -1).limit(100))
    if rows:
        return rows

    # Backward compatibility for feedback created before customer_id was stored.
    prediction_ids = [
        str(row.get("_id"))
        for row in prediction_history.find({"customer_id": customer_id}, {"_id": 1})
    ]
    if not prediction_ids:
        return []
    return list(feedback.find({"prediction_id": {"$in": prediction_ids}}).sort("submitted_at", -1).limit(100))


def _build_evidence_graph(evidence_summary, conflict_summary):
    nodes, edges = [], []
    customer_nodes = set()
    for item in evidence_summary:
        eid = item["evidence_id"]
        nodes.append({"id": f"evidence:{eid}", "type": "evidence", "label": item.get("evidence_type") or "Evidence", "source": item.get("source"), "status": item.get("status")})
        if item.get("claim_key"):
            claim_id = f"claim:{str(item['claim_key']).strip().casefold()}"
            if claim_id not in customer_nodes:
                nodes.append({"id": claim_id, "type": "claim", "label": item["claim_key"]})
                customer_nodes.add(claim_id)
            edges.append({"from": f"evidence:{eid}", "to": claim_id, "relationship": "supports_claim", "claim_value": item.get("claim_value")})
    for item in conflict_summary:
        cid = f"conflict:{item['conflict_id']}"
        nodes.append({"id": cid, "type": "conflict", "label": item.get("claim_key"), "severity": item.get("severity"), "status": item.get("status")})
        for value in item.get("conflicting_values", []):
            if value.get("evidence_id"):
                edges.append({"from": f"evidence:{value['evidence_id']}", "to": cid, "relationship": "contributes_to_conflict", "claim_value": value.get("value")})
    return {"nodes": nodes, "edges": edges}


def generate_decision_trace(customer_id: str):
    now = _utc_now()
    trust = calculate_trust_score(customer_id)

    customer_evidence = list(evidence.find({"customer_id": customer_id}).sort("created_at", -1))
    open_conflicts = list(conflicts.find({"customer_id": customer_id, "status": "Open"}))
    latest_prediction = _latest_prediction(customer_id)
    customer_feedback = _customer_feedback(customer_id)

    evidence_summary = []
    for item in customer_evidence:
        evidence_summary.append({
            "evidence_id": str(item["_id"]),
            "evidence_type": item.get("evidence_type"),
            "description": item.get("description"),
            "source": item.get("source"),
            "reliability_score": float(item.get("reliability_score", 0.5)),
            "status": item.get("status"),
            "claim_key": item.get("claim_key"),
            "claim_value": item.get("claim_value"),
            "created_at": item.get("created_at").isoformat() if item.get("created_at") else None,
        })

    conflict_summary = []
    for item in open_conflicts:
        values = []
        for value in item.get("conflicting_values", []):
            values.append({
                "value": value.get("value"),
                "source": value.get("source"),
                "reliability_score": value.get("reliability_score"),
                "evidence_id": str(value.get("evidence_id", "")),
            })
        conflict_summary.append({
            "conflict_id": str(item["_id"]),
            "claim_key": item.get("claim_key"),
            "conflicting_values": values,
            "severity": item.get("severity"),
            "status": item.get("status"),
        })

    # Do not invent mandatory document types: flag observable gaps in supplied evidence.
    missing_information = []
    if not customer_evidence:
        missing_information.append({"item": "Customer evidence", "reason": "No evidence records have been submitted."})
    if not trust["verified_evidence"]:
        missing_information.append({"item": "Verified evidence", "reason": "No evidence is currently marked Verified."})
    for item in customer_evidence:
        absent = [field for field in ("source", "description", "claim_key", "claim_value") if not item.get(field)]
        if absent:
            missing_information.append({"item": f"Evidence {str(item['_id'])}", "reason": "Missing fields: " + ", ".join(absent)})

    prediction = None
    if latest_prediction:
        pred = latest_prediction.get("prediction") or {}
        prediction = {
            "prediction_id": str(latest_prediction.get("_id")),
            "predicted_class": latest_prediction.get("predicted_class", pred.get("prediction")),
            "prediction_label": pred.get("prediction_label"),
            "default_probability": pred.get("default_probability"),
            "risk_score": pred.get("risk_score"),
            "risk_level": pred.get("risk_level"),
            "model_name": latest_prediction.get("model_name") or pred.get("model"),
            "model_version": (
                latest_prediction.get("model_version")
                or pred.get("model_version")
                or "legacy_unversioned"
            ),
            "created_at": latest_prediction.get("created_at").isoformat() if latest_prediction.get("created_at") else None,
        }

    feedback_count = len(customer_feedback)
    feedback_accuracy = (
        sum(1 for x in customer_feedback if x.get("is_correct") is True) / feedback_count
        if feedback_count else None
    )

    # Confidence adjustment uses only feedback explicitly reviewed by a human.
    # It adjusts a separate decision-confidence indicator, never default_probability.
    verified_feedback = [
        x for x in customer_feedback
        if x.get("verified") is True and x.get("verification_status") == "verified"
    ]
    verified_classes = {x.get("actual_outcome") for x in verified_feedback}
    verified_n = len(verified_feedback)
    verified_correct = sum(1 for x in verified_feedback if x.get("is_correct") is True)
    confidence_adjustment_ready = verified_n >= 20 and verified_classes.issuperset({0, 1})

    decision_confidence = None
    feedback_reliability = None
    if confidence_adjustment_ready:
        # Beta(2,2) smoothing avoids extreme estimates from small samples.
        feedback_reliability = (verified_correct + 2) / (verified_n + 4)
        if prediction and prediction.get("default_probability") is not None:
            try:
                probability = float(prediction["default_probability"]) / 100.0
                raw_model_confidence = max(probability, 1.0 - probability)
                decision_confidence = round(raw_model_confidence * feedback_reliability * 100, 2)
            except (TypeError, ValueError):
                decision_confidence = None

    feedback_summary = {
        "records": feedback_count,
        "observed_accuracy": round(feedback_accuracy * 100, 2) if feedback_accuracy is not None else None,
        "verified_records": verified_n,
        "verified_accuracy": round((verified_correct / verified_n) * 100, 2) if verified_n else None,
        "independently_verified": False,
        "human_reviewed": verified_n > 0,
        "confidence_adjustment_applied": decision_confidence is not None,
        "feedback_reliability": round(feedback_reliability * 100, 2) if feedback_reliability is not None else None,
        "decision_confidence": decision_confidence,
        "note": (
            "Decision confidence is adjusted using human-reviewed outcomes only. This is an internal review signal, not independent third-party verification; the model default probability remains unchanged."
            if decision_confidence is not None else
            f"Confidence adjustment is waiting for at least 20 human-reviewed outcomes including both classes. Currently {verified_n} reviewed record(s). Submitted outcomes do not change model probability."
        ),
    }

    reasoning = [
        f"Evidence trust score: {trust['trust_score']} out of 100 ({trust['trust_level']}).",
        f"Verified evidence records: {trust['verified_evidence']}; pending: {trust['pending_evidence']}; rejected: {trust['rejected_evidence']}.",
        f"Open evidence conflicts: {trust['open_conflicts']}; conflict penalty: {trust['conflict_penalty']} points.",
    ]
    if prediction:
        reasoning.append(f"Latest model result: {prediction.get('prediction_label')} with default probability {prediction.get('default_probability')}%.")
    else:
        reasoning.append("No prediction history was found for this customer.")
    if missing_information:
        reasoning.append(f"{len(missing_information)} missing or incomplete evidence item(s) require attention.")
    if open_conflicts:
        reasoning.append("Open conflicting claims require manual verification.")

    if open_conflicts or missing_information:
        recommendation = "MANUAL_REVIEW"
    elif trust["trust_score"] >= 75:
        recommendation = "HIGH_TRUST"
    elif trust["trust_score"] >= 40:
        recommendation = "MODERATE_TRUST"
    else:
        recommendation = "LOW_TRUST"

    trace = {
        "customer_id": customer_id,
        "trust_score": trust["trust_score"],
        "trust_level": trust["trust_level"],
        "prediction": prediction,
        "recommendation": recommendation,
        "evidence_summary": evidence_summary,
        "conflict_summary": conflict_summary,
        "missing_information": missing_information,
        "evidence_graph": _build_evidence_graph(evidence_summary, conflict_summary),
        "feedback_summary": feedback_summary,
        "evidence_completeness_scope": (
            "Checks only fields present on submitted evidence records. No mandatory document-type checklist is configured."
        ),
        "metrics": {
            "verified_evidence": trust["verified_evidence"],
            "pending_evidence": trust["pending_evidence"],
            "rejected_evidence": trust["rejected_evidence"],
            "open_conflicts": trust["open_conflicts"],
            "conflict_penalty": trust["conflict_penalty"],
            "pending_penalty": trust["pending_penalty"],
            "rejected_penalty": trust["rejected_penalty"],
        },
        "reasoning": reasoning,
        "generated_at": now,
    }

    result = decisions.insert_one(trace)
    decision_id = str(result.inserted_id)
    audit_logs.insert_one({
        "action": "DECISION_TRACE_GENERATED",
        "customer_id": customer_id,
        "decision_id": decision_id,
        "recommendation": recommendation,
        "timestamp": now,
    })
    trace["_id"] = decision_id
    trace["generated_at"] = now.isoformat()
    return {"success": True, "decision_trace": trace}
