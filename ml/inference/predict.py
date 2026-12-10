"""Load the trusted fitted pipeline once and provide strict feature-schema inference."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / "ml/artifacts"
LEGACY_MODEL = ARTIFACTS / "best_model.pkl"
PORTABLE_MODEL = ARTIFACTS / "churn-v1-xgboost.ubj"
MIGRATED_SNAPSHOT_SHA256 = "1aa8a7799c92c01524b0c451c64a24ab1ab6483ea3b64b3a0619d3851fd8afe0"


class ChurnPredictor:
    def __init__(self, model_path: str | Path | None = None):
        self.model_path = Path(model_path or os.getenv("AURA_MODEL_PATH", LEGACY_MODEL))
        if not self.model_path.is_absolute(): self.model_path = ROOT / self.model_path
        # Existing deployments point at the old default. Explicit constructor paths
        # still allow the training verifier and custom callers to load a snapshot.
        if model_path is None and self.model_path.resolve() == LEGACY_MODEL and PORTABLE_MODEL.is_file():
            if not LEGACY_MODEL.exists() or hashlib.sha256(LEGACY_MODEL.read_bytes()).hexdigest() == MIGRATED_SNAPSHOT_SHA256:
                self.model_path = PORTABLE_MODEL
        if not self.model_path.exists(): raise FileNotFoundError(f"Trained model artifact not found: {self.model_path}")
        metadata_path = self.model_path.parent / "model_metadata.json"
        schema_path = self.model_path.parent / "feature_schema.json"
        if not metadata_path.exists() or not schema_path.exists(): raise FileNotFoundError("Model metadata/schema missing")
        self.metadata = json.loads(metadata_path.read_text())
        schema = json.loads(schema_path.read_text())
        self.features = schema["features"]
        self.numeric_features = set(schema.get("numeric", []))
        if self.model_path.suffix.lower() in {".json", ".ubj"}:
            preprocessor_path = self.model_path.parent / f"{self.metadata['model_version']}-preprocessor.joblib"
            preprocessor = joblib.load(preprocessor_path)
            if list(preprocessor.feature_names_in_) != self.features:
                raise ValueError("Fitted preprocessor feature order does not match the feature schema")
            classifier = XGBClassifier(n_jobs=1)
            classifier.load_model(self.model_path)
            if classifier.classes_.tolist() != [0, 1]:
                raise ValueError("Churn model must provide probabilities in class order [0, 1]")
            self.model = Pipeline([("preprocess", preprocessor), ("classifier", classifier)])
        else:
            self.model = joblib.load(self.model_path)
        configured = os.getenv("AURA_PREDICTION_THRESHOLD", "").strip()
        try:
            self.threshold = float(configured) if configured else float(self.metadata.get("threshold", 0.5))
        except (TypeError, ValueError) as exc:
            raise ValueError("AURA_PREDICTION_THRESHOLD must be a number between 0 and 1") from exc
        if not np.isfinite(self.threshold) or not 0 <= self.threshold <= 1:
            raise ValueError("AURA_PREDICTION_THRESHOLD must be a finite number between 0 and 1")

    def predict(self, customer_id: str, features: dict) -> dict:
        if not isinstance(customer_id, str) or not customer_id.strip(): raise ValueError("customer_id must be a non-empty string")
        if not isinstance(features, dict): raise ValueError("features must be an object")
        missing = sorted(set(self.features) - set(features))
        extra = sorted(set(features) - set(self.features))
        if missing or extra: raise ValueError(f"Invalid feature schema; missing={missing}, extra={extra}")
        for name in self.numeric_features.intersection(self.features):
            try:
                value = float(features[name])
                if not np.isfinite(value): raise ValueError
            except (TypeError, ValueError):
                raise ValueError(f"Invalid numeric feature: {name}") from None
        frame = pd.DataFrame([{key: features[key] for key in self.features}], columns=self.features)
        probability = float(self.model.predict_proba(frame)[0, 1])
        if not np.isfinite(probability) or not 0 <= probability <= 1: raise RuntimeError("Model returned an invalid probability")
        level = "CRITICAL" if probability >= max(0.85, self.threshold) else "HIGH" if probability >= self.threshold else "MEDIUM" if probability >= self.threshold * 0.75 else "LOW"
        return {"customer_id": customer_id, "churn_probability": probability, "risk_score": round(probability * 100, 2),
                "risk_level": level, "predicted_churn": probability >= self.threshold,
                "decision_threshold": self.threshold, "model_version": self.metadata["model_version"],
                "prediction_timestamp": datetime.now(timezone.utc).isoformat()}
