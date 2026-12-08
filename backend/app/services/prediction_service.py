
import os
import joblib
import pandas as pd
import numpy as np

# ==========================================
# TRUSTCHAIN AI - PREDICTION SERVICE
# SHAP EXPLAINABLE AI
# ==========================================

APP_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

MODEL_PATH = os.path.join(
    APP_DIR, "ml", "models", "trustchain_model.pkl"
)

BACKGROUND_PATH = os.path.join(
    APP_DIR, "ml", "models", "shap_background.pkl"
)

# Exact feature order used during model training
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
    "PAY_AMT6"
]

_model = None
_background = None
_explainer = None


# ==========================================
# 1. LOAD TRAINED MODEL
# ==========================================

def load_model():

    global _model

    if _model is None:

        if not os.path.exists(MODEL_PATH):
            raise FileNotFoundError(
                "TrustChain AI model not found. Train it first."
            )

        _model = joblib.load(MODEL_PATH)

        print("TrustChain AI model loaded successfully!")

    return _model


# ==========================================
# 2. LOAD SHAP BACKGROUND DATA
# ==========================================

def load_background():

    global _background

    if _background is None:

        if not os.path.exists(BACKGROUND_PATH):
            raise FileNotFoundError(
                "SHAP background data not found. "
                "Run model training first."
            )

        data = joblib.load(BACKGROUND_PATH)

        # Background saved as dictionary during training
        if isinstance(data, dict):

            background_df = data.get("background_data")
            saved_features = data.get("feature_columns", [])

            if background_df is None:
                raise ValueError(
                    "Background data missing from SHAP file."
                )

            if list(saved_features) != FEATURES:
                raise ValueError(
                    "SHAP feature columns do not match model features."
                )

            _background = background_df[FEATURES].copy()

        # Background saved directly as DataFrame
        elif isinstance(data, pd.DataFrame):

            _background = data[FEATURES].copy()

        # Fallback for array-based background
        else:

            _background = pd.DataFrame(
                data,
                columns=FEATURES
            )

        _background = _background.apply(
            pd.to_numeric,
            errors="coerce"
        )

        if _background.isnull().any().any():
            raise ValueError(
                "SHAP background contains invalid values."
            )

        print(
            f"SHAP background loaded successfully! "
            f"Rows: {len(_background)}, "
            f"Features: {len(_background.columns)}"
        )

    return _background


# ==========================================
# 3. GENERATE SHAP EXPLANATION
# ==========================================

def explain_prediction(input_df):

    global _explainer

    try:

        import shap

        model = load_model()
        background = load_background()

        # Extract preprocessing and classifier steps
        imputer = model.named_steps["imputer"]
        classifier = model.named_steps["classifier"]

        # Apply same preprocessing used during training
        background_processed = imputer.transform(background)
        input_processed = imputer.transform(input_df)

        # Logistic Regression explanation
        if classifier.__class__.__name__ == "LogisticRegression":

            scaler = model.named_steps["scaler"]

            background_processed = scaler.transform(
                background_processed
            )

            input_processed = scaler.transform(
                input_processed
            )

            explainer = shap.LinearExplainer(
                classifier,
                background_processed
            )

        # Random Forest explanation
        elif classifier.__class__.__name__ == "RandomForestClassifier":

            explainer = shap.TreeExplainer(
                classifier,
                data=background_processed,
                feature_perturbation="interventional",
                model_output="probability"
            )

        else:

            raise ValueError(
                f"Unsupported model type: "
                f"{classifier.__class__.__name__}"
            )

        # Generate SHAP values
        shap_values = explainer.shap_values(
            input_processed
        )

        # Handle different SHAP output formats
        if isinstance(shap_values, list):

            values = np.asarray(
                shap_values[1]
            )[0]

        else:

            values = np.asarray(shap_values)

            if values.ndim == 3:

                values = values[0, :, 1]

            elif values.ndim == 2:

                values = values[0]

        values = np.asarray(values).flatten()

        if len(values) != len(FEATURES):
            raise ValueError(
                "SHAP output feature count does not match input features."
            )

        # Build feature contribution list
        explanations = []

        for feature, value in zip(FEATURES, values):

            impact = float(value)

            if impact > 0:
                direction = "Increases Default Risk"

            elif impact < 0:
                direction = "Reduces Default Risk"

            else:
                direction = "No Significant Impact"

            explanations.append({
                "feature": feature,
                "impact": round(impact * 100, 2),
                "direction": direction
            })

        # Sort by highest absolute contribution
        explanations.sort(
            key=lambda item: abs(item["impact"]),
            reverse=True
        )

        return {
            "available": True,
            "method": "SHAP",
            "explanation": explanations[:5],
            "message": "Prediction explained successfully."
        }

    except Exception as e:

        print(
            "SHAP explanation error:",
            repr(e)
        )

        return {
            "available": False,
            "method": "SHAP",
            "explanation": [],
            "message": str(e)
        }


# ==========================================
# 4. CUSTOMER DEFAULT PREDICTION
# ==========================================

def predict_customer(customer_data):

    model = load_model()

    # Validate required features
    missing = [
        feature
        for feature in FEATURES
        if feature not in customer_data
    ]

    if missing:
        raise ValueError(
            f"Missing customer features: {missing}"
        )

    # Prepare customer input
    input_df = pd.DataFrame(
        [[customer_data[feature] for feature in FEATURES]],
        columns=FEATURES
    )

    input_df = input_df.apply(
        pd.to_numeric,
        errors="coerce"
    )

    if input_df.isnull().any().any():
        raise ValueError(
            "All customer features must contain valid numbers."
        )

    # Generate prediction
    prediction = int(
        model.predict(input_df)[0]
    )

    probability = float(
        model.predict_proba(input_df)[0][1]
    )

    risk_percentage = round(
        probability * 100,
        2
    )

    # Risk classification
    if risk_percentage < 30:

        risk_level = "Low"

    elif risk_percentage < 60:

        risk_level = "Medium"

    else:

        risk_level = "High"

    # Generate SHAP explanation
    shap_result = explain_prediction(input_df)

    # Identify model name
    classifier_name = (
        model.named_steps["classifier"].__class__.__name__
    )

    if classifier_name == "RandomForestClassifier":

        model_name = "Random Forest Credit Risk Model"

    else:

        model_name = "Logistic Regression Credit Risk Model"

    # Final response
    return {
        "prediction": prediction,

        "prediction_label": (
            "Default Risk Detected"
            if prediction == 1
            else "No Default Predicted"
        ),

        "default_probability": risk_percentage,

        "risk_score": risk_percentage,

        "risk_level": risk_level,

        "model": model_name,

        "explainability": shap_result
    }
