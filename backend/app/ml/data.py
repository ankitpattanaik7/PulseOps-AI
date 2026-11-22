"""Reproducible synthetic telemetry. No fault labels enter the feature matrix."""
import numpy as np
import pandas as pd

SEED = 42
CADENCE = 5
HORIZON = 12
LAG = 6
METRICS = ["cpu", "memory", "disk", "network", "latency", "requests", "error_rate", "available"]
FEATURES = METRICS + [f"{key}_lag6" for key in ("cpu", "memory", "latency", "error_rate")] + [f"{key}_trend" for key in ("cpu", "memory", "latency", "error_rate")]
FAULTS = ["cpu_spike", "memory_leak", "latency", "traffic_spike", "crash", "error_rate"]
SERVICE_IDS = ["authentication", "payments", "orders", "inventory"]


def sample(service_index: int, tick: int, fault: str | None = None, progress: float = 0, seed: int = SEED):
    rng = np.random.default_rng(np.random.SeedSequence([seed, service_index, tick]))
    cycle = np.sin(tick / 37 + service_index) * 7 + np.sin(tick / 113) * 4
    cpu = 30 + service_index * 4 + cycle + rng.normal(0, 3)
    memory = 42 + service_index * 4 + cycle / 3 + rng.normal(0, 1.2)
    disk = 35 + service_index * 6 + np.sin(tick / 500) * 4 + rng.normal(0, .2)
    network = max(1, 14 + cpu / 2 + rng.normal(0, 3))
    requests = max(1, int(180 + cpu * 3 + rng.normal(0, 25)))
    latency = max(8, 30 + cpu * .6 + rng.normal(0, 5))
    errors = max(0, rng.normal(.18, .12))
    available = True
    p = min(1, max(0, progress))
    if fault == "cpu_spike":
        cpu += 65 * p
        latency += 270 * p ** 2
        errors += 8 * p ** 3
    elif fault == "memory_leak":
        memory += 58 * p
        latency += 220 * p ** 3
        errors += 12 * max(0, p - .5)
    elif fault == "latency":
        latency += 750 * p
        errors += 7 * p ** 2
    elif fault == "traffic_spike":
        requests += int(1400 * p)
        network += 110 * p
        cpu += 58 * p
        latency += 220 * p ** 2
    elif fault == "crash" and p > .55:
        available = False
        cpu, requests, network, latency, errors = 0, 0, 0, 1500, 100
    elif fault == "error_rate":
        errors += 28 * p
        latency += 250 * p
    return {"cpu": round(float(np.clip(cpu, 0, 100)), 2), "memory": round(float(np.clip(memory, 0, 100)), 2), "disk": round(float(np.clip(disk, 0, 100)), 2), "network": round(float(network), 2), "latency": round(float(latency), 2), "requests": int(requests), "error_rate": round(float(min(errors, 100)), 3), "available": available}


def engineer(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.sort_values(["service_id", "tick"]).copy()
    grouped = frame.groupby("service_id", sort=False)
    for key in ("cpu", "memory", "latency", "error_rate"):
        frame[f"{key}_lag6"] = grouped[key].shift(LAG)
        frame[f"{key}_trend"] = (frame[key] - frame[f"{key}_lag6"]) / LAG
    return frame


def generate_dataset(steps: int = 3000, seed: int = SEED):
    rows = []
    for service_index, service_id in enumerate(SERVICE_IDS):
        rng = np.random.default_rng(seed + service_index)
        fault = None
        length, start = 0, 0
        for tick in range(steps):
            if fault and tick >= start + length:
                fault = None
            if fault is None and rng.random() < .012:
                fault = str(rng.choice(FAULTS))
                length, start = int(rng.integers(35, 100)), tick
            progress = min(1, (tick - start) / max(12, length * .65)) if fault else 0
            values = sample(service_index, tick, fault, progress, seed)
            failure = not values["available"] or values["cpu"] >= 92 or values["memory"] >= 94 or values["latency"] >= 500 or values["error_rate"] >= 8
            rows.append({"service_id": service_id, "tick": tick, **values, "abnormal": int(bool(fault) and progress > .45), "failure_now": int(failure)})
    frame = engineer(pd.DataFrame(rows))
    group = frame.groupby("service_id")
    future = pd.concat([group["failure_now"].shift(-i) for i in range(1, HORIZON + 1)], axis=1)
    frame["target"] = future.max(axis=1).where(future.notna().all(axis=1))
    for key in ("cpu", "memory"):
        frame[f"{key}_future"] = group[key].shift(-HORIZON)
    return frame.dropna().reset_index(drop=True)
