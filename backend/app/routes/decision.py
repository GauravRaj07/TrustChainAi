
from fastapi import APIRouter, HTTPException

from app.database import audit_logs
from app.services.decision_service import (
    calculate_trust_score,
    generate_decision_trace
)

router = APIRouter(
    prefix="/api/decision",
    tags=["Decision Engine"]
)


# ==========================================
# 1. GET CUSTOMER TRUST SCORE
# ==========================================

@router.get("/trust-score/{customer_id}")
def get_trust_score(customer_id: str):

    try:
        result = calculate_trust_score(customer_id)

        if (
            result["verified_evidence"] == 0
            and result["pending_evidence"] == 0
            and result["rejected_evidence"] == 0
        ):
            raise HTTPException(
                status_code=404,
                detail="No evidence found for this customer."
            )

        return {
            "success": True,
            "decision": result
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# ==========================================
# 2. GET CUSTOMER AUDIT TRAIL
# ==========================================

@router.get("/audit-trail/{customer_id}")
def get_audit_trail(customer_id: str):

    records = list(
        audit_logs.find({
            "customer_id": customer_id
        }).sort("timestamp", -1).limit(200)
    )

    for record in records:
        record["_id"] = str(record["_id"])

        if "timestamp" in record:
            record["timestamp"] = record["timestamp"].isoformat()

    return {
        "success": True,
        "customer_id": customer_id,
        "total_events": len(records),
        "audit_trail": records
    }


# ==========================================
# 3. GENERATE DECISION TRACE
# ==========================================

@router.post("/decision-trace/{customer_id}")
def create_decision_trace(customer_id: str):

    try:
        result = generate_decision_trace(customer_id)

        return result

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )
