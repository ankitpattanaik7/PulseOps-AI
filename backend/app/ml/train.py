"""Offline CPU-only training: python -m app.ml.train [--steps 3000]."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import joblib
import numpy as np
import sklearn
import xgboost as xgb
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, average_precision_score, brier_score_loss, confusion_matrix, f1_score, mean_absolute_error, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from .data import FEATURES, HORIZON, LAG, SEED, generate_dataset


def classification_metrics(y, probability, threshold):
    pred = probability >= threshold
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {"accuracy": float(accuracy_score(y, pred)), "precision": float(precision_score(y, pred, zero_division=0)), "recall": float(recall_score(y, pred, zero_division=0)), "f1": float(f1_score(y, pred, zero_division=0)), "roc_auc": float(roc_auc_score(y, probability)) if len(set(y)) == 2 else None, "pr_auc": float(average_precision_score(y, probability)), "false_positive_rate": float(fp / max(1, fp + tn)), "brier_score": float(brier_score_loss(y, probability)), "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]], "samples": len(y), "prevalence": float(np.mean(y))}


def train(output: Path, steps: int = 3000):
    frame = generate_dataset(steps)
    gap = HORIZON + LAG
    boundaries = [int(steps * v) for v in (.55, .70, .82)]
    a, b, c = boundaries
    train_set = frame[frame.tick < a - gap]
    calibration = frame[(frame.tick >= a) & (frame.tick < b - gap)]
    validation = frame[(frame.tick >= b) & (frame.tick < c - gap)]
    test = frame[frame.tick >= c]
    if min(len(x) for x in (train_set, calibration, validation, test)) < 40 or any(x.target.nunique() < 2 for x in (train_set, calibration, validation, test)):
        raise ValueError("Insufficient chronological class coverage; use at least 1500 steps")
    X, y = train_set[FEATURES].astype(float), train_set.target.astype(int)
    classifier = xgb.XGBClassifier(n_estimators=150, max_depth=4, learning_rate=.055, subsample=.85, colsample_bytree=.9, reg_lambda=3, tree_method="hist", n_jobs=2, random_state=SEED, eval_metric="logloss", scale_pos_weight=float((y == 0).sum() / max(1, (y == 1).sum())))
    classifier.fit(X, y)
    # Disjoint chronological calibration partition. Platt scaling on raw model margins.
    def margin(data):
        return classifier.predict(data[FEATURES].astype(float), output_margin=True).reshape(-1, 1)
    calibrator = LogisticRegression(random_state=SEED).fit(margin(calibration), calibration.target.astype(int))
    vp = calibrator.predict_proba(margin(validation))[:, 1]
    thresholds = np.linspace(.15, .85, 29)
    threshold = float(max(thresholds, key=lambda t: f1_score(validation.target, vp >= t)))
    probability = calibrator.predict_proba(margin(test))[:, 1]
    failure_metrics = classification_metrics(test.target, probability, threshold)
    anomaly = make_pipeline(StandardScaler(), IsolationForest(n_estimators=120, contamination=.04, n_jobs=2, random_state=SEED))
    anomaly.fit(train_set.loc[train_set.abnormal == 0, FEATURES].astype(float))
    scores = -anomaly.decision_function(test[FEATURES].astype(float))
    ap = (scores > 0).astype(float)
    anomaly_metrics = classification_metrics(test.abnormal, ap, .5)
    anomaly_metrics["roc_auc"] = float(roc_auc_score(test.abnormal, scores))
    anomaly_metrics["pr_auc"] = float(average_precision_score(test.abnormal, scores))
    anomaly_metrics.pop("brier_score")  # Anomaly scores are not probabilities.
    forecasts, forecast_metrics, residuals = {}, {}, {}
    for key in ("cpu", "memory"):
        model = xgb.XGBRegressor(n_estimators=130, max_depth=4, learning_rate=.06, n_jobs=2, random_state=SEED, tree_method="hist", objective="reg:squarederror")
        model.fit(X, train_set[f"{key}_future"])
        residual = float(np.quantile(np.abs(validation[f"{key}_future"] - model.predict(validation[FEATURES].astype(float))), .9))
        predictions = model.predict(test[FEATURES].astype(float))
        forecast_metrics[key] = {"mae": float(mean_absolute_error(test[f"{key}_future"], predictions)), "interval_coverage": float(np.mean(np.abs(test[f"{key}_future"] - predictions) <= residual)), "interval_radius": residual}
        forecasts[key], residuals[key] = model, residual
    normal = train_set[train_set.abnormal == 0][FEATURES]
    baseline = {key: {"mean": float(normal[key].mean()), "std": max(.01, float(normal[key].std()))} for key in FEATURES}
    bundle = {"classifier": classifier, "calibrator": calibrator, "anomaly": anomaly, "forecasts": forecasts, "residuals": residuals, "features": FEATURES, "threshold": threshold, "baseline": baseline}
    created = datetime.now(timezone.utc).isoformat()
    version = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    manifest = {"version": version, "trained_at": created, "dataset": "PulseOps synthetic telemetry v1 · seed 42", "synthetic": True, "sample_interval_seconds": 5, "prediction_horizon_seconds": 60, "rows": len(frame), "seed": SEED, "features": FEATURES, "threshold": threshold, "split": {"method": "global chronological train / calibration / validation / test", "purge_gap_samples": gap, "ranges": {name: {"min_tick": int(data.tick.min()), "max_tick": int(data.tick.max()), "rows": len(data)} for name, data in [("train", train_set), ("calibration", calibration), ("validation", validation), ("test", test)]}}, "models": [{"id": "failure", "name": "Failure prediction", "algorithm": "XGBoost + Platt calibration", "metrics": failure_metrics}, {"id": "anomaly", "name": "Anomaly detection", "algorithm": "Isolation Forest", "metrics": anomaly_metrics}, {"id": "forecast", "name": "Resource forecasting", "algorithm": "XGBoost regression", "metrics": forecast_metrics}], "feature_importance": sorted([{"feature": f, "importance": float(v)} for f, v in zip(FEATURES, classifier.feature_importances_)], key=lambda r: r["importance"], reverse=True), "runtime": {"python": platform.python_version(), "sklearn": sklearn.__version__, "xgboost": xgb.__version__}, "limitations": "Evaluation is on held-out synthetic sequences from the same generator; it does not establish production failure-prediction reliability. Intervals use validation absolute residuals and have no distribution-free time-series guarantee."}
    output.mkdir(parents=True, exist_ok=True)
    artifact = output / f"models-{version}.joblib"
    joblib.dump(bundle, artifact, compress=3)
    manifest["artifact"] = artifact.name
    manifest["sha256"] = hashlib.sha256(artifact.read_bytes()).hexdigest()
    # Publish manifest last; readers either see the previous complete bundle or the new one.
    temporary = output / "manifest.json.tmp"
    temporary.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    os.replace(temporary, output / "manifest.json")
    frame.to_csv(output / "dataset.csv", index=False)
    (output / "evaluation.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--steps", type=int, default=3000)
    parser.add_argument("--output", type=Path, default=Path("artifacts"))
    args = parser.parse_args()
    train(args.output, args.steps)
