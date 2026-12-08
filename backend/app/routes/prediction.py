
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import math
from io import BytesIO
import pandas as pd

from fastapi.encoders import jsonable_encoder
from bson import ObjectId
from bson.errors import InvalidId

from app.ml.retrain_from_feedback import retrain_from_feedback
from app.services import prediction_service
from app.services.prediction_service import predict_customer
from app.database import db

router = APIRouter(
    prefix="/api/prediction",
    tags=["AI Credit Risk Prediction"]
)

# ==========================================
# MODEL ARTIFACT VERSION FINGERPRINT
# ==========================================

def get_model_version():
    """Fingerprint the deployed model artifact; do not invent a release tag."""
    model_path = Path(__file__).resolve().parents[1] / "ml" / "models" / "trustchain_model.pkl"
    if not model_path.is_file():
        return "artifact_unavailable"

    digest = hashlib.sha256()
    with model_path.open("rb") as model_file:
        for chunk in iter(lambda: model_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return f"sha256:{digest.hexdigest()[:16]}"

# ==========================================
# MONGODB COLLECTIONS
# ==========================================

prediction_history = db["prediction_history"]
feedback_collection = db["feedback"]
audit_logs = db["audit_logs"]

# ==========================================
# REQUEST MODELS
# ==========================================

class CustomerData(BaseModel):
    customer_id: str | None = None

    LIMIT_BAL: float = Field(ge=0)
    EDUCATION: int
    MARRIAGE: int

    PAY_0: int
    PAY_2: int
    PAY_3: int
    PAY_4: int
    PAY_5: int
    PAY_6: int

    BILL_AMT1: float
    BILL_AMT2: float
    BILL_AMT3: float
    BILL_AMT4: float
    BILL_AMT5: float
    BILL_AMT6: float

    PAY_AMT1: float
    PAY_AMT2: float
    PAY_AMT3: float
    PAY_AMT4: float
    PAY_AMT5: float
    PAY_AMT6: float

class OutcomeFeedback(BaseModel):
    prediction_id: str
    actual_outcome: int = Field(ge=0, le=1)
    notes: str = ""

class FeedbackVerification(BaseModel):
    verified_by: str = Field(min_length=2, max_length=100)
    verification_note: str = Field(min_length=10, max_length=1000)

# ==========================================
# FINANCIAL FEATURE CONFIGURATION
# ==========================================

# These 18 features are read from the uploaded CSV/Excel file.
# The remaining 3 features come from the customer form.

FINANCIAL_FEATURES = [
    "PAY_0", "PAY_2", "PAY_3",
    "PAY_4", "PAY_5", "PAY_6",

    "BILL_AMT1", "BILL_AMT2", "BILL_AMT3",
    "BILL_AMT4", "BILL_AMT5", "BILL_AMT6",

    "PAY_AMT1", "PAY_AMT2", "PAY_AMT3",
    "PAY_AMT4", "PAY_AMT5", "PAY_AMT6"
]

INTEGER_FEATURES = {
    "PAY_0", "PAY_2", "PAY_3",
    "PAY_4", "PAY_5", "PAY_6"
}

# ==========================================
# HELPER: EXTRACT PREDICTED CLASS
# ==========================================

def extract_predicted_class(prediction_result):

    if not isinstance(prediction_result, dict):
        return None

    for key in [
        "predicted_class",
        "prediction_class",
        "class",
        "prediction"
    ]:

        value = prediction_result.get(key)

        if isinstance(value, (int, float)) and value in [0, 1]:
            return int(value)

    label = str(
        prediction_result.get("prediction_label", "")
    ).lower()

    if "no default" in label or "non-default" in label:
        return 0

    if "default" in label:
        return 1

    probability = prediction_result.get("default_probability")

    if probability is not None:
        try:
            return 1 if float(probability) >= 0.5 else 0
        except (ValueError, TypeError):
            pass

    return None

# ==========================================
# GENERATE PREDICTION - MANUAL INPUT
# ==========================================

@router.post("/predict")
def predict(data: CustomerData):

    try:

        customer_data = data.model_dump(
            exclude={"customer_id"}
        )

        result = predict_customer(customer_data)

        prediction_result = jsonable_encoder(result)

        predicted_class = extract_predicted_class(
            prediction_result
        )
        model_version = get_model_version()
        prediction_result["model_version"] = model_version

        record = {
            "customer_id": data.customer_id,
            "customer_data": customer_data,
            "prediction": prediction_result,
            "predicted_class": predicted_class,
            "created_at": datetime.now(timezone.utc),
            "model_name": "Random Forest Credit Risk Model",
            "model_version": model_version,
            "project": "TrustChain AI"
        }

        insert_result = prediction_history.insert_one(record)

        return {
            "success": True,
            "message": "Prediction generated and saved successfully!",
            "history_id": str(insert_result.inserted_id),
            "result": prediction_result
        }

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"Prediction or database operation failed: {str(e)}"
        )

# ==========================================
# CSV / EXCEL UPLOAD PREDICTION
# ==========================================

@router.post("/upload-predict")
async def upload_financial_data(

    customer_id: str = Form(...),

    LIMIT_BAL: float = Form(...),

    EDUCATION: int = Form(...),

    MARRIAGE: int = Form(...),

    file: UploadFile = File(...)

):
    """
    Accept one customer's financial history in CSV/XLSX/XLS format.
    Validate required columns and generate a credit-risk prediction.
    """

    try:

        # --------------------------------------
        # VALIDATE CUSTOMER INFORMATION
        # --------------------------------------

        if not customer_id.strip():

            raise HTTPException(
                status_code=422,
                detail="Customer ID is required."
            )

        if LIMIT_BAL < 0:

            raise HTTPException(
                status_code=422,
                detail="Credit limit cannot be negative."
            )

        # --------------------------------------
        # VALIDATE FILE FORMAT
        # --------------------------------------

        filename = (file.filename or "").lower()

        allowed_extensions = (
            ".csv",
            ".xlsx",
            ".xls"
        )

        if not filename.endswith(allowed_extensions):

            raise HTTPException(
                status_code=400,
                detail="Unsupported file format. Please upload a CSV or Excel file."
            )

        # --------------------------------------
        # READ UPLOADED FILE
        # --------------------------------------

        file_bytes = await file.read()

        if not file_bytes:

            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty."
            )

        # Maximum upload size: 10 MB

        if len(file_bytes) > 10 * 1024 * 1024:

            raise HTTPException(
                status_code=413,
                detail="File is too large. Maximum upload size is 10 MB."
            )

        try:

            if filename.endswith(".csv"):

                dataframe = pd.read_csv(
                    BytesIO(file_bytes)
                )

            else:

                dataframe = pd.read_excel(
                    BytesIO(file_bytes)
                )

        except Exception as read_error:

            raise HTTPException(
                status_code=400,
                detail=(
                    "Unable to read this file. Please check that it is a valid "
                    "CSV or Excel file and that the required spreadsheet reader "
                    "dependency is installed."
                )
            ) from read_error

        # --------------------------------------
        # CHECK EMPTY DATAFRAME
        # --------------------------------------

        if dataframe.empty:

            raise HTTPException(
                status_code=400,
                detail="The uploaded file contains no customer records."
            )

        # One file = one customer record

        if len(dataframe.index) != 1:

            raise HTTPException(
                status_code=422,
                detail=(
                    "Please upload a file containing exactly one customer "
                    "record in a single data row. Upload one customer at a time."
                )
            )

        # --------------------------------------
        # NORMALIZE COLUMN NAMES
        # --------------------------------------

        dataframe.columns = [
            str(column).strip().upper()
            for column in dataframe.columns
        ]

        if dataframe.columns.duplicated().any():

            raise HTTPException(
                status_code=422,
                detail="The file contains duplicate column names. Please correct the headers."
            )

        # --------------------------------------
        # CHECK REQUIRED COLUMNS
        # --------------------------------------

        missing_columns = [

            column
            for column in FINANCIAL_FEATURES
            if column not in dataframe.columns

        ]

        if missing_columns:

            raise HTTPException(
                status_code=422,
                detail={
                    "message": (
                        "The uploaded file is missing required "
                        "financial-history columns."
                    ),
                    "missing_columns": missing_columns,
                    "required_columns": FINANCIAL_FEATURES
                }
            )

        # --------------------------------------
        # EXTRACT FINANCIAL DATA
        # --------------------------------------

        row = dataframe.iloc[0]

        financial_data = {}

        for feature in FINANCIAL_FEATURES:

            value = row[feature]

            if pd.isna(value):

                raise HTTPException(
                    status_code=422,
                    detail=f"Missing value found in required column: {feature}"
                )

            try:

                numeric_value = float(value)

            except (TypeError, ValueError):

                raise HTTPException(
                    status_code=422,
                    detail=f"Column {feature} must contain a numeric value."
                )

            if not pd.notna(numeric_value):

                raise HTTPException(
                    status_code=422,
                    detail=f"Invalid numeric value found in column: {feature}"
                )

            if feature in INTEGER_FEATURES:

                if not numeric_value.is_integer():

                    raise HTTPException(
                        status_code=422,
                        detail=(
                            f"Column {feature} must contain whole-number "
                            "repayment status values."
                        )
                    )

                financial_data[feature] = int(numeric_value)

            else:

                financial_data[feature] = numeric_value

        # --------------------------------------
        # COMBINE ALL 21 MODEL FEATURES
        # --------------------------------------

        complete_customer_data = {

            "LIMIT_BAL": LIMIT_BAL,

            "EDUCATION": EDUCATION,

            "MARRIAGE": MARRIAGE,

            **financial_data

        }

        # Validate using existing Pydantic model

        validated_data = CustomerData.model_validate(
            complete_customer_data
        )

        model_input = validated_data.model_dump(
            exclude={"customer_id"}
        )

        # --------------------------------------
        # GENERATE PREDICTION
        # --------------------------------------

        result = predict_customer(model_input)

        prediction_result = jsonable_encoder(result)

        predicted_class = extract_predicted_class(
            prediction_result
        )
        model_version = get_model_version()
        prediction_result["model_version"] = model_version

        # --------------------------------------
        # SAVE PREDICTION IN MONGODB
        # --------------------------------------

        record = {

            "customer_id": customer_id.strip(),

            "customer_data": model_input,

            "prediction": prediction_result,

            "predicted_class": predicted_class,

            "created_at": datetime.now(timezone.utc),

            "model_name": "Random Forest Credit Risk Model",
            "model_version": model_version,

            "project": "TrustChain AI",

            "input_method": "CSV/Excel Upload",

            "uploaded_filename": file.filename

        }

        insert_result = prediction_history.insert_one(record)

        # --------------------------------------
        # RESPONSE
        # --------------------------------------

        return {

            "success": True,

            "message": (
                "Financial file validated and prediction "
                "generated successfully."
            ),

            "customer_id": customer_id.strip(),

            "history_id": str(insert_result.inserted_id),

            "validated_features": len(model_input),

            "input_method": "CSV/Excel Upload",

            "result": prediction_result

        }

    except HTTPException:

        raise

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"File upload prediction failed: {str(e)}"
        )

    finally:

        await file.close()

# ==========================================
# BATCH SIMULATION - NON-PERSISTENT TESTING
# ==========================================

@router.post("/batch-simulate")
async def batch_simulate(file: UploadFile = File(...)):
    """Run up to 500 predictions without writing to history or feedback.

    ACTUAL_OUTCOME, when present, is returned only as an unverified reference
    label. It is never stored or used for model training.
    """
    try:
        filename = (file.filename or "").lower()
        if not filename.endswith((".csv", ".xlsx", ".xls")):
            raise HTTPException(status_code=400, detail="Upload a CSV or Excel file.")

        file_bytes = await file.read()
        if not file_bytes:
            raise HTTPException(status_code=400, detail="The uploaded file is empty.")
        if len(file_bytes) > 10 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Maximum upload size is 10 MB.")

        try:
            dataframe = (
                pd.read_csv(BytesIO(file_bytes))
                if filename.endswith(".csv")
                else pd.read_excel(BytesIO(file_bytes))
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Unable to read uploaded file: {exc}")

        if dataframe.empty:
            raise HTTPException(status_code=400, detail="The uploaded file contains no customer records.")
        if len(dataframe.index) > 500:
            raise HTTPException(status_code=422, detail="Batch simulation supports a maximum of 500 rows.")

        dataframe.columns = [str(column).strip().upper() for column in dataframe.columns]
        if dataframe.columns.duplicated().any():
            raise HTTPException(status_code=422, detail="The file contains duplicate column names.")

        required_features = ["LIMIT_BAL", "EDUCATION", "MARRIAGE", *FINANCIAL_FEATURES]
        missing_columns = [column for column in required_features if column not in dataframe.columns]
        if missing_columns:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "The uploaded file is missing required model features.",
                    "missing_columns": missing_columns,
                    "required_columns": required_features,
                },
            )

        results = []
        for row_index, (_, row) in enumerate(dataframe.iterrows(), start=1):
            customer_data = {}
            for feature in required_features:
                value = row[feature]
                if pd.isna(value):
                    raise HTTPException(status_code=422, detail=f"Missing value in data row {row_index}, column {feature}.")
                try:
                    numeric_value = float(value)
                except (TypeError, ValueError):
                    raise HTTPException(status_code=422, detail=f"Column {feature} must be numeric in data row {row_index}.")
                if not math.isfinite(numeric_value):
                    raise HTTPException(status_code=422, detail=f"Invalid numeric value in data row {row_index}, column {feature}.")
                if feature in INTEGER_FEATURES or feature in {"EDUCATION", "MARRIAGE"}:
                    if not numeric_value.is_integer():
                        raise HTTPException(status_code=422, detail=f"Column {feature} must be a whole number in data row {row_index}.")
                    customer_data[feature] = int(numeric_value)
                else:
                    customer_data[feature] = numeric_value

            validated = CustomerData.model_validate(customer_data)
            model_input = validated.model_dump(exclude={"customer_id"})
            prediction = jsonable_encoder(predict_customer(model_input))
            predicted_class = extract_predicted_class(prediction)

            raw_actual = row.get("ACTUAL_OUTCOME")
            reference_outcome = None
            if raw_actual is not None and not pd.isna(raw_actual):
                try:
                    actual_number = float(raw_actual)
                    if actual_number in (0.0, 1.0):
                        reference_outcome = int(actual_number)
                except (TypeError, ValueError):
                    reference_outcome = None

            raw_customer_id = row.get("CUSTOMER_ID")
            customer_label = (
                str(raw_customer_id).strip()
                if raw_customer_id is not None and not pd.isna(raw_customer_id)
                else f"SIM_CUSTOMER_{row_index:03d}"
            )
            results.append({
                "customer_id": customer_label,
                "predicted_class": predicted_class,
                "prediction_label": prediction.get("prediction_label", "Prediction generated"),
                "default_probability": prediction.get("default_probability"),
                "risk_score": prediction.get("risk_score"),
                "risk_level": prediction.get("risk_level", "N/A"),
                "reference_outcome": reference_outcome,
                "reference_label": (
                    "Default" if reference_outcome == 1
                    else "No Default" if reference_outcome == 0
                    else "Not provided"
                ),
            })

        return {
            "success": True,
            "simulation_only": True,
            "saved_to_prediction_history": False,
            "saved_to_feedback": False,
            "total_records": len(results),
            "results": results,
            "message": "Batch simulation completed. Results were not saved to prediction history or feedback.",
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Batch simulation failed: {exc}")
    finally:
        await file.close()


# ==========================================
# GET ALL PREDICTION HISTORY
# ==========================================

@router.get("/history")
def get_prediction_history():

    try:

        records = list(
            prediction_history.find()
            .sort("created_at", -1)
            .limit(100)
        )

        for record in records:

            record["_id"] = str(record["_id"])

        return {

            "success": True,

            "total_records": len(records),

            "history": records

        }

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"Unable to fetch prediction history: {str(e)}"
        )

# ==========================================
# GET SINGLE PREDICTION BY ID
# ==========================================

@router.get("/history/{history_id}")
def get_prediction_by_id(history_id: str):

    try:

        record = prediction_history.find_one(
            {"_id": ObjectId(history_id)}
        )

        if not record:

            raise HTTPException(
                status_code=404,
                detail="Prediction history not found"
            )

        record["_id"] = str(record["_id"])

        return {

            "success": True,

            "history": record

        }

    except InvalidId:

        raise HTTPException(
            status_code=400,
            detail="Invalid history ID"
        )

    except HTTPException:

        raise

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

# ==========================================
# SUBMIT ACTUAL OUTCOME / FEEDBACK
# ==========================================

@router.post("/feedback")
def submit_outcome_feedback(data: OutcomeFeedback):

    try:

        prediction_id = ObjectId(data.prediction_id)

        # Find original prediction

        prediction_record = prediction_history.find_one(
            {"_id": prediction_id}
        )

        if not prediction_record:

            raise HTTPException(
                status_code=404,
                detail="Prediction record not found"
            )

        # Prevent duplicate feedback

        existing_feedback = feedback_collection.find_one(
            {"prediction_id": data.prediction_id}
        )

        if existing_feedback:

            raise HTTPException(
                status_code=409,
                detail="Feedback has already been submitted for this prediction"
            )

        # Extract predicted class

        predicted_class = prediction_record.get(
            "predicted_class"
        )

        if predicted_class is None:

            predicted_class = extract_predicted_class(
                prediction_record.get("prediction", {})
            )

        if predicted_class not in [0, 1]:

            raise HTTPException(
                status_code=422,
                detail="Could not determine predicted class for this prediction"
            )

        actual_outcome = data.actual_outcome

        is_correct = int(predicted_class) == actual_outcome

        # Identify prediction error

        error_type = None

        if not is_correct:

            if predicted_class == 1 and actual_outcome == 0:

                error_type = "False Positive"

            elif predicted_class == 0 and actual_outcome == 1:

                error_type = "False Negative"

        feedback_record = {

            "prediction_id": data.prediction_id,

            "customer_id": prediction_record.get("customer_id"),

            "predicted_outcome": int(predicted_class),

            "actual_outcome": actual_outcome,

            "is_correct": is_correct,

            "error_type": error_type,

            "notes": data.notes,
            "verified": False,
            "verification_status": "unverified",
            "verified_by": None,
            "verification_note": None,
            "verified_at": None,
            "submitted_at": datetime.now(timezone.utc)

        }

        # Save feedback

        feedback_result = feedback_collection.insert_one(
            feedback_record
        )

        # Update original prediction

        prediction_history.update_one(

            {"_id": prediction_id},

            {
                "$set": {

                    "actual_outcome": actual_outcome,

                    "is_correct": is_correct,

                    "error_type": error_type,

                    "feedback_submitted": True,

                    "feedback_id": str(feedback_result.inserted_id),

                    "feedback_submitted_at": datetime.now(timezone.utc)

                }
            }

        )

        # Add audit log

        audit_logs.insert_one({

            "action": "OUTCOME_FEEDBACK_SUBMITTED",

            "customer_id": prediction_record.get("customer_id"),

            "prediction_id": data.prediction_id,

            "predicted_outcome": int(predicted_class),

            "actual_outcome": actual_outcome,

            "is_correct": is_correct,

            "error_type": error_type,

            "timestamp": datetime.now(timezone.utc)

        })

        return {

            "success": True,

            "message": "Outcome feedback submitted successfully!",

            "feedback": {

                "prediction_id": data.prediction_id,

                "predicted_outcome": int(predicted_class),

                "actual_outcome": actual_outcome,

                "status": "Correct" if is_correct else "Incorrect",

                "error_type": error_type

            }

        }

    except InvalidId:

        raise HTTPException(
            status_code=400,
            detail="Invalid prediction ID"
        )

    except HTTPException:

        raise

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"Unable to submit feedback: {str(e)}"
        )

# ==========================================
# HUMAN REVIEW / VERIFY OUTCOME FEEDBACK
# ==========================================

@router.post("/feedback/{prediction_id}/verify")
def verify_outcome_feedback(prediction_id: str, data: FeedbackVerification):
    """Mark a submitted outcome as reviewed by a named human reviewer.

    This records an in-app review, not independent third-party verification.
    Only reviewed records are eligible for retraining/confidence monitoring.
    """
    try:
        ObjectId(prediction_id)
        record = feedback_collection.find_one({"prediction_id": prediction_id})
        if not record:
            raise HTTPException(status_code=404, detail="Feedback record not found for this prediction")
        now = datetime.now(timezone.utc)
        feedback_collection.update_one(
            {"_id": record["_id"]},
            {"$set": {
                "verified": True,
                "verification_status": "verified",
                "verified_by": data.verified_by.strip(),
                "verification_note": data.verification_note.strip(),
                "verified_at": now,
            }}
        )
        prediction_history.update_one(
            {"_id": ObjectId(prediction_id)},
            {"$set": {
                "feedback_verified": True,
                "feedback_verification_status": "verified",
                "feedback_verified_by": data.verified_by.strip(),
                "feedback_verified_at": now,
            }}
        )
        audit_logs.insert_one({
            "action": "OUTCOME_FEEDBACK_HUMAN_REVIEWED",
            "customer_id": record.get("customer_id"),
            "prediction_id": prediction_id,
            "verified_by": data.verified_by.strip(),
            "timestamp": now,
        })
        return {
            "success": True,
            "message": "Feedback marked as human-reviewed. This is not third-party verification.",
            "prediction_id": prediction_id,
            "verification_status": "verified",
            "verified_by": data.verified_by.strip(),
        }
    except InvalidId:
        raise HTTPException(status_code=400, detail="Invalid prediction ID")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unable to verify feedback: {str(e)}")

# ==========================================
# FEEDBACK PERFORMANCE METRICS
# ==========================================

@router.get("/feedback/metrics")
def get_feedback_metrics():

    try:

        records = list(feedback_collection.find())

        total = len(records)
        verified_total = feedback_collection.count_documents({
            "verified": True,
            "verification_status": "verified",
            "verified_by": {"$exists": True, "$nin": [None, ""]},
            "verification_note": {"$exists": True, "$nin": [None, ""]},
        })

        if total == 0:

            return {

                "success": True,

                "total_feedback": 0,
                "verified_feedback": verified_total,

                "message": "No outcome feedback available yet.",

                "metrics": None

            }

        tp = fp = tn = fn = 0

        for record in records:

            predicted = record["predicted_outcome"]

            actual = record["actual_outcome"]

            if predicted == 1 and actual == 1:

                tp += 1

            elif predicted == 1 and actual == 0:

                fp += 1

            elif predicted == 0 and actual == 0:

                tn += 1

            elif predicted == 0 and actual == 1:

                fn += 1

        accuracy = (tp + tn) / total

        precision = (
            tp / (tp + fp)
            if (tp + fp)
            else 0
        )

        recall = (
            tp / (tp + fn)
            if (tp + fn)
            else 0
        )

        f1_score = (

            2 * precision * recall / (precision + recall)

            if (precision + recall)

            else 0

        )

        error_rate = (fp + fn) / total

        return {

            "success": True,

            "total_feedback": total,
            "verified_feedback": verified_total,

            "confusion_matrix": {

                "true_positive": tp,

                "false_positive": fp,

                "true_negative": tn,

                "false_negative": fn

            },

            "metrics": {

                "accuracy": round(accuracy * 100, 2),

                "precision": round(precision * 100, 2),

                "recall": round(recall * 100, 2),

                "f1_score": round(f1_score * 100, 2),

                "error_rate": round(error_rate * 100, 2)

            }

        }

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"Unable to calculate feedback metrics: {str(e)}"
        )

# ==========================================
# CONTROLLED MODEL RETRAINING
# ==========================================

@router.post("/retrain")
def trigger_model_retraining():

    try:

        result = retrain_from_feedback()

        # Reload active model if a new model was promoted

        if result.get("status") == "PROMOTED":

            prediction_service._model = None

            prediction_service._background = None

            prediction_service._explainer = None

            prediction_service.load_model()

            prediction_service.load_background()

        return {

            "success": result.get("success", False),

            "retraining_result": result

        }

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"Model retraining failed: {str(e)}"
        )

# ==========================================
# GET MODEL VERSION HISTORY
# ==========================================

@router.get("/model-versions")
def get_model_versions():

    try:

        records = list(

            db["model_versions"]

            .find()

            .sort("created_at", -1)

            .limit(20)

        )

        for record in records:

            record["_id"] = str(record["_id"])

            if record.get("created_at"):

                record["created_at"] = (
                    record["created_at"].isoformat()
                )

        return {

            "success": True,

            "total_versions": len(records),

            "versions": records

        }

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"Unable to fetch model versions: {str(e)}"
        )

# ==========================================
# MODEL ERROR ANALYSIS
# ==========================================

@router.get("/error-analysis")
def get_error_analysis():

    try:

        records = list(feedback_collection.find())

        total = len(records)

        correct = sum(
            1 for r in records
            if r.get("is_correct") is True
        )

        incorrect = total - correct

        false_positive = sum(

            1 for r in records

            if r.get("error_type") == "False Positive"

        )

        false_negative = sum(

            1 for r in records

            if r.get("error_type") == "False Negative"

        )

        return {

            "success": True,

            "total_feedback": total,

            "correct_predictions": correct,

            "incorrect_predictions": incorrect,

            "false_positive": false_positive,

            "false_negative": false_negative,

            "error_rate": round(

                (incorrect / total) * 100, 2

            ) if total else 0,

            "message": (

                "Error analysis generated successfully."

                if total else

                "No feedback available for error analysis."

            )

        }

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"Error analysis failed: {str(e)}"
        )


