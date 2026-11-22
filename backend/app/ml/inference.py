import hashlib
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import xgboost as xgb
from .data import FEATURES, LAG


class ModelEngine:
    def __init__(self, directory: Path):
        self.directory = directory
        self.bundle = None
        self.manifest = None

    def load(self):
        path = self.directory / "manifest.json"
        if not path.exists():
            return False
        manifest = json.loads(path.read_text(encoding="utf-8"))
        artifact = (self.directory / manifest["artifact"]).resolve()
        if artifact.parent != self.directory.resolve():
            raise ValueError("Artifact must be in model directory")
        if hashlib.sha256(artifact.read_bytes()).hexdigest() != manifest["sha256"]:
            raise ValueError("Model artifact checksum mismatch")
        self.bundle = joblib.load(artifact)  # Only locally trained trusted artifacts may be loaded.
        self.manifest = manifest
        return True

    def features(self, history: list[dict]):
        if len(history) < LAG + 1:
            return None
        current, previous = history[-1], history[-1 - LAG]
        values = {key: float(current[key]) for key in FEATURES if key in current}
        for key in ("cpu", "memory", "latency", "error_rate"):
            values[f"{key}_lag6"] = float(previous[key])
            values[f"{key}_trend"] = (float(current[key]) - float(previous[key])) / LAG
        X = pd.DataFrame([values], columns=FEATURES).astype(float)
        if not np.isfinite(X.to_numpy()).all():
            raise ValueError("Non-finite telemetry cannot enter inference")
        return X

    def predict(self, history: list[dict]):
        if not self.bundle:
            return {}
        X = self.features(history)
        if X is None:
            return {}
        b = self.bundle
        margin = b["classifier"].predict(X, output_margin=True).reshape(-1, 1)
        probability = float(b["calibrator"].predict_proba(margin)[0, 1])
        score = float(-b["anomaly"].decision_function(X)[0])
        # Native exact TreeSHAP: attributions sum to the raw, pre-calibration log odds.
        shap = b["classifier"].get_booster().predict(xgb.DMatrix(X), pred_contribs=True)[0]
        contributions = sorted([{"feature": key, "value": float(X.iloc[0][key]), "contribution": float(value)} for key, value in zip(FEATURES, shap[:-1])], key=lambda r: abs(r["contribution"]), reverse=True)
        deviations = sorted([{"feature": key, "z_score": float((X.iloc[0][key] - baseline["mean"]) / baseline["std"])} for key, baseline in b["baseline"].items()], key=lambda r: abs(r["z_score"]), reverse=True)
        forecasts = {}
        for key, model in b["forecasts"].items():
            value = float(np.clip(model.predict(X)[0], 0, 100))
            radius = b["residuals"][key]
            forecasts[key] = {"value": value, "lower": max(0, value - radius), "upper": min(100, value + radius), "horizon_seconds": 60}
        return {"anomaly_score": score, "is_anomaly": score > 0, "failure_probability": probability, "risk": "Critical" if probability >= .8 else "High" if probability >= .55 else "Medium" if probability >= .25 else "Low", "explanation": {"model_version": self.manifest["version"], "shap": contributions, "shap_bias": float(shap[-1]), "raw_margin": float(margin[0, 0]), "shap_units": "uncalibrated log odds", "deviations": deviations[:4], "forecast": forecasts, "threshold_exceeded": probability >= b["threshold"]}}
