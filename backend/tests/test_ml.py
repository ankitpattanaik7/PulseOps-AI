import numpy as np
import pandas as pd
import pytest
from app.ml.data import FEATURES, HORIZON, LAG, generate_dataset, sample
from app.ml.inference import ModelEngine
from conftest import TEST_ROOT


def test_dataset_reproducibility_and_no_future_features():
    a, b = generate_dataset(400), generate_dataset(400)
    pd.testing.assert_frame_equal(a, b)
    assert np.isfinite(a[FEATURES].to_numpy(dtype=float)).all()
    assert all(k not in FEATURES for k in ("target", "failure_now", "abnormal", "cpu_future", "memory_future"))
    row = a[a.service_id == "payments"].iloc[20]
    previous = a[(a.service_id == "payments") & (a.tick == row.tick - LAG)].iloc[0]
    assert row.cpu_lag6 == previous.cpu
    assert row.cpu_trend == pytest.approx((row.cpu-previous.cpu)/LAG)


def test_training_partitions_and_metrics(trained):
    ranges = trained["split"]["ranges"]
    for first, second in (("train", "calibration"), ("calibration", "validation"), ("validation", "test")):
        assert ranges[first]["max_tick"] + HORIZON < ranges[second]["min_tick"]
    metrics = trained["models"][0]["metrics"]
    assert 0 <= metrics["precision"] <= 1 and 0 <= metrics["recall"] <= 1
    assert sum(map(sum, metrics["confusion_matrix"])) == metrics["samples"]
    assert trained["synthetic"] is True and trained["sha256"]


def test_artifact_load_inference_shap_and_forecast(trained):
    engine = ModelEngine(TEST_ROOT / "artifacts")
    assert engine.load()
    normal = engine.predict([sample(0, i) for i in range(10, 17)])
    abnormal = engine.predict([sample(0, i, "error_rate", 1) for i in range(10, 17)])
    assert abnormal["is_anomaly"] is True
    assert abnormal["failure_probability"] > normal["failure_probability"]
    assert 0 <= normal["failure_probability"] <= 1
    e = abnormal["explanation"]
    assert sum(s["contribution"] for s in e["shap"]) + e["shap_bias"] == pytest.approx(e["raw_margin"], abs=1e-4)
    for value in e["forecast"].values():
        assert 0 <= value["lower"] <= value["value"] <= value["upper"] <= 100
    assert engine.predict([sample(0, 1)]) == {}


def test_missing_and_nonfinite_data(trained, tmp_path):
    assert ModelEngine(tmp_path).load() is False
    engine = ModelEngine(TEST_ROOT / "artifacts")
    engine.load()
    rows = [sample(0, i) for i in range(7)]
    rows[-1]["cpu"] = float("nan")
    with pytest.raises(ValueError, match="Non-finite"):
        engine.predict(rows)
