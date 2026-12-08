from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from itertools import combinations

from bson import ObjectId
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.database import evidence, audit_logs, conflicts

router = APIRouter(prefix="/api/evidence", tags=["Evidence Management"])


class EvidenceCreate(BaseModel):
    customer_id: str = Field(..., min_length=1)
    evidence_type: str = Field(..., min_length=2)
    description: str = Field(..., min_length=3)
    source: str = Field(..., min_length=2)
    reliability_score: float = Field(default=0.5, ge=0, le=1)
    claim_key: str | None = None
    claim_value: str | None = None


class EvidenceStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(Verified|Rejected|Pending)$")


def serialize_record(record):
    record["_id"] = str(record["_id"])
    if "evidence_ids" in record:
        record["evidence_ids"] = [str(item) for item in record["evidence_ids"]]
    return record


def normalize_key(value):
    return " ".join(str(value or "").strip().casefold().split())


def normalize_value(value):
    """Compare numeric claims numerically (50000 == 50000.0), otherwise textually."""
    raw = str(value or "").strip()
    try:
        number = Decimal(raw.replace(",", ""))
        return f"number:{number.normalize()}"
    except (InvalidOperation, ValueError):
        return f"text:{' '.join(raw.casefold().split())}"


def calculate_severity(score1, score2):
    average = (float(score1) + float(score2)) / 2
    if average >= 0.8:
        return "High"
    if average >= 0.5:
        return "Medium"
    return "Low"


@router.post("/add")
def add_evidence(data: EvidenceCreate):
    now = datetime.now(timezone.utc)
    record = {
        "customer_id": data.customer_id.strip(),
        "evidence_type": data.evidence_type.strip(),
        "description": data.description.strip(),
        "source": data.source.strip(),
        "reliability_score": data.reliability_score,
        "claim_key": data.claim_key.strip() if data.claim_key else None,
        "claim_value": data.claim_value.strip() if data.claim_value else None,
        "status": "Pending",
        "created_at": now,
        "updated_at": now,
    }
    result = evidence.insert_one(record)
    audit_logs.insert_one({
        "action": "EVIDENCE_ADDED",
        "evidence_id": str(result.inserted_id),
        "customer_id": record["customer_id"],
        "timestamp": now,
    })
    return {"success": True, "message": "Evidence added successfully.", "evidence_id": str(result.inserted_id)}


@router.get("/")
def get_all_evidence():
    records = list(evidence.find().sort("created_at", -1).limit(200))
    return {"success": True, "total": len(records), "evidence": [serialize_record(x) for x in records]}


@router.get("/customer/{customer_id}")
def get_customer_evidence(customer_id: str):
    records = list(evidence.find({"customer_id": customer_id}).sort("created_at", -1))
    return {"success": True, "customer_id": customer_id, "total": len(records), "evidence": [serialize_record(x) for x in records]}


@router.patch("/{evidence_id}/status")
def update_evidence_status(evidence_id: str, data: EvidenceStatusUpdate):
    if not ObjectId.is_valid(evidence_id):
        raise HTTPException(status_code=400, detail="Invalid evidence ID.")
    record = evidence.find_one({"_id": ObjectId(evidence_id)})
    if not record:
        raise HTTPException(status_code=404, detail="Evidence not found.")

    now = datetime.now(timezone.utc)
    old_status = record.get("status")
    if old_status != data.status:
        evidence.update_one(
            {"_id": ObjectId(evidence_id)},
            {"$set": {"status": data.status, "updated_at": now}},
        )
        audit_logs.insert_one({
            "action": "EVIDENCE_STATUS_UPDATED",
            "evidence_id": evidence_id,
            "customer_id": record["customer_id"],
            "old_status": old_status,
            "new_status": data.status,
            "timestamp": now,
        })
    return {"success": True, "message": "Evidence status updated.", "evidence_id": evidence_id, "status": data.status}


@router.post("/customer/{customer_id}/detect-conflicts")
def detect_customer_conflicts(customer_id: str):
    records = list(evidence.find({
        "customer_id": customer_id,
        "status": "Verified",
        "claim_key": {"$exists": True, "$nin": [None, ""]},
        "claim_value": {"$exists": True, "$nin": [None, ""]},
    }))

    detected = []
    active_pair_keys = set()
    now = datetime.now(timezone.utc)

    for first, second in combinations(records, 2):
        key1 = normalize_key(first.get("claim_key"))
        key2 = normalize_key(second.get("claim_key"))
        value1 = normalize_value(first.get("claim_value"))
        value2 = normalize_value(second.get("claim_value"))
        if not key1 or key1 != key2 or value1 == value2:
            continue

        id1, id2 = first["_id"], second["_id"]
        pair_ids = sorted([str(id1), str(id2)])
        pair_key = f"{pair_ids[0]}_{pair_ids[1]}"
        active_pair_keys.add(pair_key)
        score1 = float(first.get("reliability_score", 0.5))
        score2 = float(second.get("reliability_score", 0.5))
        severity = calculate_severity(score1, score2)
        conflict_record = {
            "pair_key": pair_key,
            "customer_id": customer_id,
            "claim_key": key1,
            "conflicting_values": [
                {"value": first["claim_value"], "source": first.get("source"), "reliability_score": score1, "evidence_id": str(id1)},
                {"value": second["claim_value"], "source": second.get("source"), "reliability_score": score2, "evidence_id": str(id2)},
            ],
            "evidence_ids": [id1, id2],
            "severity": severity,
            "status": "Open",
            "detected_at": now,
        }
        previous = conflicts.find_one({"pair_key": pair_key})
        conflicts.update_one(
            {"pair_key": pair_key},
            {"$set": conflict_record, "$setOnInsert": {"created_at": now}},
            upsert=True,
        )
        detected.append({
            "claim_key": key1,
            "value_1": first["claim_value"],
            "value_2": second["claim_value"],
            "severity": severity,
            "evidence_ids": pair_ids,
        })
        # Log only first detection or a genuine re-opening, not every refresh click.
        if not previous or previous.get("status") != "Open":
            audit_logs.insert_one({
                "action": "EVIDENCE_CONFLICT_DETECTED",
                "customer_id": customer_id,
                "pair_key": pair_key,
                "severity": severity,
                "timestamp": now,
            })

    # Close stale open conflicts if their evidence is no longer verified or no longer disagrees.
    stale_filter = {"customer_id": customer_id, "status": "Open"}
    if active_pair_keys:
        stale_filter["pair_key"] = {"$nin": list(active_pair_keys)}
    stale_conflicts = list(conflicts.find(stale_filter))
    for stale in stale_conflicts:
        conflicts.update_one(
            {"_id": stale["_id"], "status": "Open"},
            {"$set": {"status": "Resolved", "resolved_at": now, "resolution_reason": "The evidence pair is no longer a verified conflicting pair."}},
        )
        audit_logs.insert_one({
            "action": "EVIDENCE_CONFLICT_RESOLVED",
            "customer_id": customer_id,
            "conflict_id": str(stale["_id"]),
            "timestamp": now,
        })

    return {
        "success": True,
        "customer_id": customer_id,
        "conflicts_detected": len(detected),
        "conflicts": detected,
        "resolved_stale_conflicts": len(stale_conflicts),
        "message": "Conflicting evidence detected." if detected else "No conflicts detected among verified structured evidence.",
    }


@router.get("/customer/{customer_id}/conflicts")
def get_customer_conflicts(customer_id: str):
    records = list(conflicts.find({"customer_id": customer_id}).sort("detected_at", -1))
    return {"success": True, "customer_id": customer_id, "total": len(records), "conflicts": [serialize_record(x) for x in records]}
