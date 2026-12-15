import json
from pathlib import Path
from statistics import median, quantiles
from threading import Event, Thread
from time import perf_counter

import psutil
import pytest


pytestmark = [pytest.mark.benchmark, pytest.mark.postgres]
MIB = 1024 ** 2
SAMPLE_COUNT = 20
WARM_UP_COUNT = 2
RSS_SAMPLE_SECONDS = 0.01
FIXTURE = Path(__file__).resolve().parents[1] / "postman" / "fixtures" / "hallmark-qa-strip.png"


def measure_requests(client, image: bytes, size: int, count: int) -> dict:
    process = psutil.Process()
    stop = Event()
    baseline = process.memory_info().rss
    peak = baseline

    def sample_memory() -> None:
        nonlocal peak
        while not stop.wait(RSS_SAMPLE_SECONDS):
            peak = max(peak, process.memory_info().rss)

    sampler = Thread(target=sample_memory)
    requests = []
    predictor = []
    sampler.start()
    try:
        for _ in range(count):
            file = ("benchmark.png", image, "image/png")
            started = perf_counter()
            if size == 1:
                response = client.post("/predict", files={"file": file})
            else:
                response = client.post("/predict/batch", files=[("files", file)] * size)
            requests.append((perf_counter() - started) * 1000)
            assert response.status_code == 200
            result = response.json()
            if size == 1:
                predictor.append(result["inference_time_ms"])
            else:
                assert result["status"] == "completed" and result["success_count"] == size
                predictor.append(sum(item["prediction"]["inference_time_ms"] for item in result["results"]))
    finally:
        stop.set()
        sampler.join()
        peak = max(peak, process.memory_info().rss)

    return {
        "images_per_request": size,
        "request_count": count,
        "request_p50_ms": round(median(requests), 2),
        "request_p95_ms": round(quantiles(requests, n=100, method="inclusive")[94], 2) if count > 1 else None,
        "predictor_p50_ms": round(median(predictor), 2),
        "predictor_p95_ms": round(quantiles(predictor, n=100, method="inclusive")[94], 2) if count > 1 else None,
        "images_per_second_at_p50": round(size * 1000 / median(requests), 2),
        "rss_start_mib": round(baseline / MIB, 2),
        "rss_peak_mib": round(peak / MIB, 2),
    }


def test_measure_cpu_inference(postgres):
    client = postgres.client
    image = FIXTURE.read_bytes()
    cold = measure_requests(client, image, size=1, count=1)
    warm = []
    for size in (1, 4, 20):
        measure_requests(client, image, size, count=WARM_UP_COUNT)
        warm.append(measure_requests(client, image, size, count=SAMPLE_COUNT))
    print(json.dumps({
        "app_startup_ms": round(postgres.startup_ms, 2),
        "cold": cold,
        "warm": warm,
    }, indent=2))
