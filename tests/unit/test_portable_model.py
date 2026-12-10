import json

import pandas as pd
import pytest

from backend.agents.predict import PredictAgent
from ml.inference.predict import ChurnPredictor, LEGACY_MODEL, PORTABLE_MODEL, ROOT


def test_portable_model_preserves_recorded_churn_probability(monkeypatch):
    monkeypatch.setenv("AURA_MODEL_PATH", str(LEGACY_MODEL))
    monkeypatch.delenv("AURA_PREDICTION_THRESHOLD", raising=False)
    recorded = json.loads((ROOT / "ml/reports/inference_verification.json").read_text())
    dataset = pd.read_csv(ROOT / "data/raw/AURA_Synthetic_Customer_Retention_Dataset.csv")
    customer_id = recorded["customer_id"]
    row = dataset.set_index("customer_id").loc[customer_id].drop("churn")
    features = json.loads(row.to_json())

    predictor = ChurnPredictor()
    assert predictor.model_path == PORTABLE_MODEL
    assert predictor.model.classes_.tolist() == [0, 1]
    assert list(predictor.model.feature_names_in_) == predictor.features
    explicit = ChurnPredictor(PORTABLE_MODEL)
    result = explicit.predict(customer_id, features)
    agent_result = PredictAgent(predictor).run(customer_id, features)

    assert result["model_version"] == recorded["model_version"]
    assert result["churn_probability"] == pytest.approx(recorded["probability"], abs=1e-7, rel=0)
    assert result["decision_threshold"] == 0.38
    assert result["predicted_churn"] == (recorded["probability"] >= 0.38)
    assert result["risk_level"] == recorded["risk_level"]
    for key in ("churn_probability", "decision_threshold", "predicted_churn", "model_version"):
        assert agent_result[key] == result[key]
