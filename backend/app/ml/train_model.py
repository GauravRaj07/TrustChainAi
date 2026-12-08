

import os
import joblib
import numpy as np
import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    classification_report,
    confusion_matrix
)

# ==========================================
# 1. PROJECT PATHS
# ==========================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
MODEL_DIR = os.path.join(BASE_DIR, "models")

DATASET_PATH = os.path.join(DATA_DIR, "credit card clients.xls")
MODEL_PATH = os.path.join(MODEL_DIR, "trustchain_model.pkl")

# SHAP background data path
BACKGROUND_PATH = os.path.join(
    MODEL_DIR, "shap_background.pkl"
)

os.makedirs(MODEL_DIR, exist_ok=True)

# ==========================================
# 2. LOAD REAL DATASET
# ==========================================

def load_dataset():

    print("\nLoading real Credit Card Default Dataset...")

    if not os.path.exists(DATASET_PATH):
        raise FileNotFoundError(
            f"Dataset not found: {DATASET_PATH}"
        )

    # Actual column headers are in the second row
    df = pd.read_excel(DATASET_PATH, header=1)

    df.columns = df.columns.astype(str).str.strip()

    print("\nDataset loaded successfully!")
    print("Original shape:", df.shape)

    return df

# ==========================================
# 3. DATA CLEANING
# ==========================================

def preprocess_data(df):

    print("\nPerforming data preprocessing...")

    target = "default payment next month"

    if target not in df.columns:
        raise ValueError(
            f"Target column '{target}' not found."
        )

    # Remove duplicate records
    df = df.drop_duplicates().copy()

    # Remove records with missing target
    df = df.dropna(subset=[target]).copy()

    # Convert target to numeric
    df[target] = pd.to_numeric(
        df[target], errors="coerce"
    )

    df = df.dropna(subset=[target]).copy()

    # Exclude ID and demographic attributes
    excluded = [
        "ID",
        "SEX",
        "AGE",
        target
    ]

    feature_columns = [
        col for col in df.columns
        if col not in excluded
    ]

    # Keep financial and repayment behaviour features
    X = df[feature_columns].apply(
        pd.to_numeric, errors="coerce"
    )

    y = df[target].astype(int)

    # Validate binary target
    if not set(y.unique()).issubset({0, 1}):
        raise ValueError(
            "Target must contain only 0 and 1."
        )

    print("Cleaned dataset shape:", X.shape)
    print("Features used:", len(feature_columns))
    print("Target distribution:")
    print(y.value_counts())

    print("\nMissing values:", X.isnull().sum().sum())

    return X, y, feature_columns

# ==========================================
# 4. MODEL TRAINING
# ==========================================

def train():

    print("\n" + "=" * 55)
    print("       TRUSTCHAIN AI - CREDIT RISK ENGINE")
    print("=" * 55)

    df = load_dataset()

    X, y, feature_columns = preprocess_data(df)

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=42,
        stratify=y
    )

    print("\nTraining records:", len(X_train))
    print("Testing records:", len(X_test))

    # ======================================
    # 5. SAVE SHAP BACKGROUND DATA
    # ======================================

    print("\nPreparing SHAP background data...")

    background_data = X_train.sample(
        n=min(100, len(X_train)),
        random_state=42
    ).copy()

    # Save raw training samples and feature order
    shap_background = {
        "background_data": background_data,
        "feature_columns": feature_columns
    }

    joblib.dump(
        shap_background,
        BACKGROUND_PATH
    )

    print("SHAP background data saved successfully!")
    print("Background records:", len(background_data))
    print("Background features:", len(feature_columns))
    print("Background path:", BACKGROUND_PATH)

    # ======================================
    # 6. LOGISTIC REGRESSION
    # ======================================

    print("\nTraining Logistic Regression...")

    lr_model = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("classifier", LogisticRegression(
            max_iter=2000,
            class_weight="balanced",
            random_state=42
        ))
    ])

    lr_model.fit(X_train, y_train)

    lr_predictions = lr_model.predict(X_test)
    lr_probabilities = lr_model.predict_proba(X_test)[:, 1]

    # ======================================
    # 7. RANDOM FOREST
    # ======================================

    print("\nTraining Random Forest...")

    rf_model = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("classifier", RandomForestClassifier(
            n_estimators=300,
            max_depth=12,
            min_samples_split=10,
            min_samples_leaf=4,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1
        ))
    ])

    rf_model.fit(X_train, y_train)

    rf_predictions = rf_model.predict(X_test)
    rf_probabilities = rf_model.predict_proba(X_test)[:, 1]

    # ======================================
    # 8. MODEL EVALUATION
    # ======================================

    def evaluate(name, y_true, predictions, probabilities):

        print("\n" + "=" * 45)
        print(name)
        print("=" * 45)

        print("Accuracy:",
              round(accuracy_score(y_true, predictions), 4))

        print("Precision:",
              round(precision_score(
                  y_true, predictions, zero_division=0
              ), 4))

        print("Recall:",
              round(recall_score(
                  y_true, predictions, zero_division=0
              ), 4))

        print("F1 Score:",
              round(f1_score(
                  y_true, predictions, zero_division=0
              ), 4))

        print("ROC-AUC:",
              round(roc_auc_score(
                  y_true, probabilities
              ), 4))

        print("\nClassification Report:")
        print(classification_report(
            y_true, predictions, zero_division=0
        ))

        print("Confusion Matrix:")
        print(confusion_matrix(y_true, predictions))

    evaluate(
        "LOGISTIC REGRESSION RESULTS",
        y_test,
        lr_predictions,
        lr_probabilities
    )

    evaluate(
        "RANDOM FOREST RESULTS",
        y_test,
        rf_predictions,
        rf_probabilities
    )

    # ======================================
    # 9. SELECT BEST MODEL
    # ======================================

    lr_auc = roc_auc_score(y_test, lr_probabilities)
    rf_auc = roc_auc_score(y_test, rf_probabilities)

    best_model = rf_model if rf_auc >= lr_auc else lr_model

    best_name = (
        "Random Forest" if rf_auc >= lr_auc
        else "Logistic Regression"
    )

    # ======================================
    # 10. FEATURE IMPORTANCE
    # ======================================

    if best_name == "Random Forest":

        classifier = best_model.named_steps["classifier"]

        importance = pd.DataFrame({
            "Feature": feature_columns,
            "Importance": classifier.feature_importances_
        }).sort_values(
            by="Importance", ascending=False
        )

        print("\nTOP 10 IMPORTANT FEATURES:")
        print(importance.head(10).to_string(index=False))

        importance.to_csv(
            os.path.join(DATA_DIR, "feature_importance.csv"),
            index=False
        )

    # ======================================
    # 11. SAVE TRAINED MODEL
    # ======================================

    joblib.dump(best_model, MODEL_PATH)

    print("\n" + "=" * 55)
    print("TRUSTCHAIN AI TRAINING COMPLETED!")
    print("=" * 55)

    print("Best Model:", best_name)
    print("Best ROC-AUC:", round(max(lr_auc, rf_auc), 4))
    print("Model saved:", MODEL_PATH)
    print("SHAP background saved:", BACKGROUND_PATH)
    print("Real records used:", len(X))
    print("Features used:", len(feature_columns))

if __name__ == "__main__":
    train()