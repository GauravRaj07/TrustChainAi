"""
TrustChainAI - Controlled Model Retraining

Uses:
1. The original labelled Taiwan credit-default dataset.
2. Only human-reviewed feedback records linked to their original prediction
   snapshots.

Safety:
- Requires at least 100 eligible reviewed feedback records.
- Requires both outcome classes (0 and 1) in reviewed feedback.
- Keeps a fixed, stratified holdout from the original labelled dataset.
- Adds reviewed feedback only to the training partition.
- Promotes a candidate only when ROC-AUC improves by the configured margin.
- Retains the previous model and SHAP background as backups.
- Records promoted and rejected candidates in MongoDB model_versions.
"""

import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from bson import ObjectId
from bson.errors import InvalidId

from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from app.database import db

# ============================================================
# TRUSTCHAIN AI - PATHS AND CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "models"
DATA_DIR = BASE_DIR / "data"

DATASET_PATH = DATA_DIR / "credit card clients.xls"
MODEL_PATH = MODEL_DIR / "trustchain_model.pkl"
BACKGROUND_PATH = MODEL_DIR / "shap_background.pkl"

MIN_FEEDBACK_RECORDS = 100
MIN_AUC_IMPROVEMENT = 0.005
TEST_SIZE = 0.20
RANDOM_STATE = 42

prediction_history = db["prediction_history"]
feedback_collection = db["feedback"]
audit_logs = db["audit_logs"]
model_versions = db["model_versions"]

# ============================================================
# MODEL FEATURES - KEEP IN SYNC WITH prediction_service.py
# ============================================================

FEATURES = [
    "LIMIT_BAL",
    "EDUCATION",
    "MARRIAGE",
    "PAY_0",
    "PAY_2",
    "PAY_3",
    "PAY_4",
    "PAY_5",
    "PAY_6",
    "BILL_AMT1",
    "BILL_AMT2",
    "BILL_AMT3",
    "BILL_AMT4",
    "BILL_AMT5",
    "BILL_AMT6",
    "PAY_AMT1",
    "PAY_AMT2",
    "PAY_AMT3",
    "PAY_AMT4",
    "PAY_AMT5",
    "PAY_AMT6",
]

TARGET_COLUMN = "default payment next month"

# ============================================================
# HELPERS
# ============================================================

def _utc_now():
    return datetime.now(timezone.utc)

def _object_id(value):
    """Convert a MongoDB ID safely. Return None for invalid IDs."""
    try:
        return ObjectId(str(value))
    except (InvalidId, TypeError, ValueError):
        return None

def _positive_class_probability(model, X):
    """Return probability for class 1 even if class ordering differs."""
    probabilities = model.predict_proba(X)
    classes = list(getattr(model, "classes_", []))

    # sklearn Pipeline exposes classes_ from its final estimator.
    if not classes and hasattr(model, "named_steps"):
        final_estimator = list(model.named_steps.values())[-1]
        classes = list(getattr(final_estimator, "classes_", []))

    if 1 not in classes:
        raise ValueError("The model does not contain outcome class 1.")

    return probabilities[:, classes.index(1)]

def _evaluate_model(model, X_test, y_test):
    """Calculate the same core classification metrics for each model."""
    predictions = model.predict(X_test)
    probabilities = _positive_class_probability(model, X_test)

    if pd.Series(y_test).nunique() < 2:
        raise ValueError("The holdout set must contain both outcome classes.")

    return {
        "accuracy": round(float(accuracy_score(y_test, predictions)), 4),
        "precision": round(
            float(precision_score(y_test, predictions, zero_division=0)), 4
        ),
        "recall": round(
            float(recall_score(y_test, predictions, zero_division=0)), 4
        ),
        "f1_score": round(
            float(f1_score(y_test, predictions, zero_division=0)), 4
        ),
        "roc_auc": round(float(roc_auc_score(y_test, probabilities)), 4),
    }

def _get_verified_feedback_dataset():
    """
    Build training rows only from feedback explicitly marked as human-reviewed.

    Feedback is joined to the exact prediction snapshot, not to a customer's
    latest data. One feedback row per prediction is used.
    """
    rows = []
    seen_prediction_ids = set()
    skipped = {
        "missing_prediction_id": 0,
        "invalid_prediction_id": 0,
        "prediction_not_found": 0,
        "missing_features": 0,
        "invalid_values": 0,
    }

    verified_query = {
        "verified": True,
        "verification_status": "verified",
        "verified_by": {"$exists": True, "$nin": [None, ""]},
        "verification_note": {"$exists": True, "$nin": [None, ""]},
    }

    for feedback in feedback_collection.find(verified_query):
        prediction_id = feedback.get("prediction_id")

        if not prediction_id:
            skipped["missing_prediction_id"] += 1
            continue

        if prediction_id in seen_prediction_ids:
            continue

        mongo_id = _object_id(prediction_id)
        if mongo_id is None:
            skipped["invalid_prediction_id"] += 1
            continue

        prediction = prediction_history.find_one({"_id": mongo_id})
        if not prediction:
            skipped["prediction_not_found"] += 1
            continue

        customer_data = prediction.get("customer_data") or {}
        actual_outcome = feedback.get("actual_outcome")

        if actual_outcome not in (0, 1):
            skipped["invalid_values"] += 1
            continue

        if any(
            feature not in customer_data or customer_data[feature] is None
            for feature in FEATURES
        ):
            skipped["missing_features"] += 1
            continue

        try:
            row = {
                feature: float(customer_data[feature])
                for feature in FEATURES
            }
            if not all(np.isfinite(value) for value in row.values()):
                raise ValueError("Non-finite feature value")
            row["target"] = int(actual_outcome)
        except (TypeError, ValueError, OverflowError):
            skipped["invalid_values"] += 1
            continue

        rows.append(row)
        seen_prediction_ids.add(prediction_id)

    feedback_df = pd.DataFrame(rows, columns=FEATURES + ["target"])
    return feedback_df, skipped

def _load_original_dataset():
    """Load and validate the original labelled credit-default dataset."""
    if not DATASET_PATH.is_file():
        raise FileNotFoundError(
            f"Original training dataset was not found: {DATASET_PATH}"
        )

    original_df = pd.read_excel(DATASET_PATH, header=1)
    original_df.columns = original_df.columns.astype(str).str.strip()

    missing_columns = [
        column
        for column in FEATURES + [TARGET_COLUMN]
        if column not in original_df.columns
    ]
    if missing_columns:
        raise ValueError(
            "The original dataset is missing required columns: "
            + ", ".join(missing_columns)
        )

    original_df = original_df.drop_duplicates()

    X = original_df[FEATURES].apply(pd.to_numeric, errors="coerce")
    y = pd.to_numeric(original_df[TARGET_COLUMN], errors="coerce")

    valid_target = y.notna() & y.isin([0, 1])
    X = X.loc[valid_target].copy()
    y = y.loc[valid_target].astype(int)

    if y.nunique() < 2:
        raise ValueError(
            "The original labelled dataset must contain both target classes."
        )

    return X, y

def _write_audit_event(event):
    """Audit logging should not hide the main training result."""
    try:
        audit_logs.insert_one(event)
    except Exception as exc:
        print("WARNING: Could not write retraining audit event:", exc)

# ============================================================
# MAIN CONTROLLED RETRAINING WORKFLOW
# ============================================================

def retrain_from_feedback():
    print("\n==============================================")
    print("TRUSTCHAIN AI - CONTROLLED MODEL RETRAINING")
    print("==============================================")

    # 1. Load only human-reviewed outcome feedback.
    feedback_df, skipped_records = _get_verified_feedback_dataset()
    total_feedback = len(feedback_df)
    feedback_classes = (
        sorted(feedback_df["target"].unique().tolist())
        if total_feedback
        else []
    )

    print("Eligible reviewed feedback records:", total_feedback)
    print("Feedback classes:", feedback_classes)
    print("Skipped feedback records:", skipped_records)

    if total_feedback < MIN_FEEDBACK_RECORDS:
        return {
            "success": False,
            "status": "INSUFFICIENT_VERIFIED_FEEDBACK",
            "required": MIN_FEEDBACK_RECORDS,
            "available": total_feedback,
            "classes_available": feedback_classes,
            "skipped_records": skipped_records,
            "message": (
                f"At least {MIN_FEEDBACK_RECORDS} valid human-reviewed "
                "outcome records are required. No model was changed."
            ),
        }

    if feedback_classes != [0, 1]:
        return {
            "success": False,
            "status": "INSUFFICIENT_OUTCOME_CLASSES",
            "required_classes": [0, 1],
            "available_classes": feedback_classes,
            "verified_records": total_feedback,
            "message": (
                "Reviewed feedback must contain both outcome classes 0 and 1. "
                "No model was changed."
            ),
        }

    # 2. Load original labelled data. It remains part of training.
    X_original, y_original = _load_original_dataset()

    # 3. Create a fixed, stratified holdout from original data only.
    # Feedback is never placed in this test partition.
    X_train, X_test, y_train, y_test = train_test_split(
        X_original,
        y_original,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=y_original,
    )

    # 4. Add reviewed feedback to the training partition only.
    feedback_X = feedback_df[FEATURES].apply(
        pd.to_numeric, errors="coerce"
    )
    feedback_y = feedback_df["target"].astype(int)

    combined_X = pd.concat(
        [X_train[FEATURES], feedback_X[FEATURES]],
        ignore_index=True,
    )
    combined_y = pd.concat(
        [y_train.reset_index(drop=True), feedback_y.reset_index(drop=True)],
        ignore_index=True,
    )

    if combined_y.nunique() < 2:
        return {
            "success": False,
            "status": "INSUFFICIENT_TRAINING_CLASSES",
            "message": "Combined training data must contain both classes.",
        }

    # 5. Check current model and evaluate it on the same untouched holdout.
    if not MODEL_PATH.is_file():
        return {
            "success": False,
            "status": "ACTIVE_MODEL_MISSING",
            "message": f"Existing model not found at {MODEL_PATH}. No model changed.",
        }

    try:
        existing_model = joblib.load(MODEL_PATH)
        baseline_metrics = _evaluate_model(
            existing_model, X_test[FEATURES], y_test
        )
    except Exception as exc:
        return {
            "success": False,
            "status": "ACTIVE_MODEL_EVALUATION_FAILED",
            "message": (
                "The current model could not be evaluated on the original "
                f"holdout data: {exc}. No model was changed."
            ),
        }

    # 6. Train a candidate using the same preprocessing/model family.
    candidate_model = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=300,
                    max_depth=12,
                    min_samples_split=10,
                    min_samples_leaf=4,
                    class_weight="balanced",
                    random_state=RANDOM_STATE,
                    n_jobs=-1,
                ),
            ),
        ]
    )

    try:
        candidate_model.fit(combined_X[FEATURES], combined_y)
        candidate_metrics = _evaluate_model(
            candidate_model, X_test[FEATURES], y_test
        )
    except Exception as exc:
        return {
            "success": False,
            "status": "CANDIDATE_TRAINING_FAILED",
            "baseline_metrics": baseline_metrics,
            "message": f"Candidate training/evaluation failed: {exc}. Active model retained.",
        }

    print("\nExisting model metrics:", baseline_metrics)
    print("Candidate model metrics:", candidate_metrics)

    # 7. Compare candidate against current model using ROC-AUC.
    improvement = (
        candidate_metrics["roc_auc"] - baseline_metrics["roc_auc"]
    )
    promoted = improvement >= MIN_AUC_IMPROVEMENT

    run_version = _utc_now().strftime("TC-%Y%m%d-%H%M%S")
    now = _utc_now()

    common_version_record = {
        "version": run_version,
        "model": "Random Forest Credit Risk Model",
        "baseline_metrics": baseline_metrics,
        "candidate_metrics": candidate_metrics,
        "roc_auc_improvement": round(float(improvement), 4),
        "feedback_records": total_feedback,
        "verified_feedback_records": total_feedback,
        "feedback_classes": feedback_classes,
        "skipped_feedback_records": skipped_records,
        "training_source": "original_labelled_dataset_plus_verified_feedback",
        "created_at": now,
    }

    if not promoted:
        model_versions.insert_one({
            **common_version_record,
            "status": "REJECTED",
        })

        _write_audit_event({
            "action": "MODEL_RETRAINING_CANDIDATE_REJECTED",
            "version": run_version,
            "status": "REJECTED",
            "baseline_roc_auc": baseline_metrics["roc_auc"],
            "candidate_roc_auc": candidate_metrics["roc_auc"],
            "roc_auc_improvement": round(float(improvement), 4),
            "feedback_records": total_feedback,
            "timestamp": now,
        })

        return {
            "success": True,
            "status": "REJECTED",
            "model_version": run_version,
            "verified_feedback_records": total_feedback,
            "baseline_metrics": baseline_metrics,
            "candidate_metrics": candidate_metrics,
            "roc_auc_improvement": round(float(improvement), 4),
            "message": (
                "Candidate did not meet the required ROC-AUC improvement "
                "of 0.005. Existing model retained."
            ),
        }

    # 8. Prepare SHAP background in the existing dictionary format.
    # Keep a sample from the actual combined training features.
    background_data = combined_X.sample(
        n=min(100, len(combined_X)),
        random_state=RANDOM_STATE,
    ).copy()

    background_payload = {
        "background_data": background_data,
        "feature_columns": FEATURES,
    }

    # 9. Save candidate artifacts safely, retaining previous artifacts.
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    model_backup_path = MODEL_PATH.with_name(
        MODEL_PATH.stem + ".backup" + MODEL_PATH.suffix
    )
    background_backup_path = BACKGROUND_PATH.with_name(
        BACKGROUND_PATH.stem + ".backup" + BACKGROUND_PATH.suffix
    )
    temp_model_path = MODEL_PATH.with_name(
        MODEL_PATH.name + ".candidate"
    )
    temp_background_path = BACKGROUND_PATH.with_name(
        BACKGROUND_PATH.name + ".candidate"
    )

    try:
        joblib.dump(candidate_model, temp_model_path)
        joblib.dump(background_payload, temp_background_path)

        # Back up active files before replacing either artifact.
        shutil.copy2(MODEL_PATH, model_backup_path)
        if BACKGROUND_PATH.is_file():
            shutil.copy2(BACKGROUND_PATH, background_backup_path)

        os.replace(temp_model_path, MODEL_PATH)
        os.replace(temp_background_path, BACKGROUND_PATH)

    except Exception as exc:
        # If promotion fails, restore the previous active artifacts.
        try:
            if model_backup_path.is_file():
                shutil.copy2(model_backup_path, MODEL_PATH)
            if background_backup_path.is_file():
                shutil.copy2(background_backup_path, BACKGROUND_PATH)
        except Exception as restore_exc:
            print("CRITICAL: Artifact restore also failed:", restore_exc)

        return {
            "success": False,
            "status": "MODEL_PROMOTION_FAILED",
            "message": (
                f"Could not safely promote candidate: {exc}. "
                "Previous model backup was retained where possible."
            ),
        }

    finally:
        for temporary_path in (temp_model_path, temp_background_path):
            try:
                if temporary_path.exists():
                    temporary_path.unlink()
            except OSError:
                pass

    # 10. Record promoted model version and audit event.
    # Fingerprint is based on the exact deployed model artifact.
    import hashlib

    digest = hashlib.sha256()
    with MODEL_PATH.open("rb") as model_file:
        for chunk in iter(lambda: model_file.read(1024 * 1024), b""):
            digest.update(chunk)
    artifact_version = "sha256:" + digest.hexdigest()[:16]

    model_versions.insert_one({
        **common_version_record,
        "version": artifact_version,
        "status": "PROMOTED",
        "model_artifact": MODEL_PATH.name,
        "backup_artifact": model_backup_path.name,
    })

    _write_audit_event({
        "action": "MODEL_RETRAINED_AND_PROMOTED",
        "version": artifact_version,
        "status": "PROMOTED",
        "baseline_roc_auc": baseline_metrics["roc_auc"],
        "candidate_roc_auc": candidate_metrics["roc_auc"],
        "roc_auc_improvement": round(float(improvement), 4),
        "feedback_records": total_feedback,
        "timestamp": _utc_now(),
    })

    return {
        "success": True,
        "status": "PROMOTED",
        "model_version": artifact_version,
        "verified_feedback_records": total_feedback,
        "baseline_metrics": baseline_metrics,
        "candidate_metrics": candidate_metrics,
        "roc_auc_improvement": round(float(improvement), 4),
        "backup_model": str(model_backup_path),
        "message": (
            "Candidate passed evaluation and was promoted successfully. "
            "Previous model and SHAP background backups were retained."
        ),
    }

if __name__ == "__main__":
    result = retrain_from_feedback()
    print("\nRETRAINING RESULT")
    print(result)


