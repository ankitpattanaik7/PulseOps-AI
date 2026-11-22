# Machine learning methodology

## Dataset and target

`app/ml/data.py` generates four independent, reproducible service sequences with seed 42. The default run emits 3,000 five-second ticks per service (~4.17 hours), then removes incomplete lag/target rows. Normal signals have periodic load and seeded observation noise. Fault episodes are sampled with randomized duration and type: CPU saturation, growing memory, latency, load, errors or abrupt unavailability. A demo seed replay intentionally starts a payment latency episode.

The failure target is 1 when **any of the next 12 observations** is unavailable or crosses CPU 92%, memory 94%, latency 500 ms, or error rate 8%. This represents degradation observed within the next **60 seconds**. It includes continuation of already-degraded conditions. It is not an evaluation exclusively of first-onset prediction and does not establish a 60-second lead-time guarantee. The sudden crash scenario can be intrinsically unpredictable before symptoms appear.

Features are current CPU, memory, disk, network MB/s, latency ms, requests per five seconds, error percentage and availability, plus six-sample (30-second) lags and per-sample trends for CPU, memory, latency and errors. Every feature is available at prediction time. Fault type, generator progress, anomaly labels, current failure labels and future targets are excluded from the feature matrix.

## Chronological isolation

All services share global tick cutoffs to prevent adjacent future windows from crossing partitions. Approximately 55% is training, 15% calibration, 12% validation, 18% test; an **18-sample gap** (horizon plus maximum lag) purges each boundary. The exact retained ranges and sample counts are persisted in `evaluation.json`.

- Training: fit preprocessors and estimators only.
- Calibration: fit a logistic Platt transform on held-out XGBoost raw margins.
- Validation: choose the classification probability threshold by F1 and estimate forecast residual quantiles.
- Test: compute final untouched metrics and forecast interval coverage. No threshold selection or fitting uses test data.

This is one chronological synthetic holdout, not cross-validation on multiple real deployments. Service sequences share a generator; holdout does not measure transfer across organizations or infrastructure types.

## Models

**Anomalies:** `StandardScaler` + Isolation Forest (120 trees, contamination 0.04). Fit only training observations labeled normal by the generator. Persist negative decision-function scores so positive values indicate outliers. They are scores, not probabilities. Explanations rank standardized deviations from the normal training baseline and do not claim feature-level causality. Test generator labels permit measured precision, recall, F1, ROC-AUC, PR-AUC and false-positive rate.

**Failure prediction:** XGBoost classifier with 150 depth-four trees, histogram CPU training, fixed seed, regularization, row/feature subsampling and training-class weighting. Separate chronological Platt calibration converts raw margins into calibrated demo probabilities. Risk bands are Low <0.25, Medium <0.55, High <0.80, Critical otherwise. These display bands are separate from the validation-selected binary decision threshold. Metrics include accuracy, precision, recall, F1, ROC-AUC, PR-AUC, false-positive rate, Brier score, class prevalence and confusion matrix.

**Forecasting:** Separate XGBoost regressors predict CPU and memory directly at +12 samples. Each has 130 depth-four trees. The 90th percentile of absolute validation residuals supplies a symmetric empirical interval, clipped to [0,100]. Report mean absolute error in percentage points and actual held-out test interval coverage. No claim is made of time-series exchangeability or guaranteed 90% coverage. The chart connects the latest observed point to the one supported future horizon; it does not invent intervening forecast samples.

## SHAP attribution

Inference uses XGBoost's native exact `pred_contribs=True` TreeSHAP implementation. Contributions plus the bias term sum to the classifier's **raw uncalibrated margin (log odds)**; tests verify this identity. They do not add to the calibrated probability. The installed SHAP package is available for offline analysis, while native attribution avoids additional runtime explainer initialization.

References: [XGBoost prediction API](https://xgboost.readthedocs.io/en/stable/python/python_api.html), [scikit-learn calibration](https://scikit-learn.org/stable/modules/calibration.html), [chronological splitting with a gap](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html). The pipeline implements explicit four-way temporal partitions rather than default random classifier cross-validation.

## Artifacts and provenance

`models-<UTC version>.joblib` stores estimators, calibration, residual radii, features and baseline statistics. `manifest.json` records a SHA-256 checksum and is atomically published last. `evaluation.json` records measured metrics, split ranges, environment versions and limitations. `dataset.csv` is reproducible local output. Generated bundles and datasets are ignored by Git; the evaluation record can be retained for review. Every inference record includes the artifact version.

Models load once per process and inference uses two CPU threads. No model trains in an HTTP request. Offline retraining plus explicit admin reload is the lifecycle. No drift retraining, model registry server or automatic promotion is implied.

## Before real deployment

Collect labeled real incidents and service-normalized telemetry; evaluate onset-only prediction and lead time; hold out entire deployments and fault families; quantify alert volume and subgroup calibration; validate against simpler persistence/threshold baselines; monitor drift; and run in shadow mode. Synthetic scores in this project are evidence that the pipeline works, not that a production outage can be reliably predicted.
