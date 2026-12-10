import os
import resource
import time

from conftest import default_settings, synthetic_rows
from src.domain.analysis import compute

LIMIT_RECORDS = 5000
TIME_BUDGET_SECONDS = 5.0
MEMORY_BUDGET_MIB = 256.0


def _scale_to_limit(rows):
    references = [row for row in rows if row["group"] == "reference"]
    candidates = [row for row in rows if row["group"] == "candidate"]
    base = len(rows)
    scaled = list(rows)
    index = 0
    candidate_day = candidates[0]["values"]["service_day"]
    while len(scaled) < LIMIT_RECORDS:
        template = references[index % len(references)]
        clone = {
            "key": f"H-SCALE-{index:05d}",
            "group": "reference",
            "values": {**template["values"], "service_day": candidate_day},
        }
        # 复制行的服务日必须保持在候选日之前，直接复用模板原日期。
        clone["values"]["service_day"] = template["values"]["service_day"]
        scaled.append(clone)
        index += 1
    assert len(scaled) == LIMIT_RECORDS
    assert base > 0
    return scaled


def test_five_thousand_records_meet_latency_and_memory_budget():
    rows = _scale_to_limit(synthetic_rows())
    start = time.perf_counter()
    result = compute(rows, default_settings())
    elapsed = time.perf_counter() - start

    assert len(rows) == LIMIT_RECORDS
    assert elapsed < TIME_BUDGET_SECONDS, f"计算耗时 {elapsed:.2f}s 超过 5s 预算"
    assert result["metrics"]["candidate_records"] >= 1

    peak_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_mib = peak_kib / 1024.0  # Linux 下 ru_maxrss 单位为 KiB
    # 计入测试解释器基线，留足余量后仍需落在 256MiB 之内。
    baseline_mib = float(os.environ.get("TEST_BASELINE_MEMORY_MIB", "48"))
    assert peak_mib - baseline_mib < MEMORY_BUDGET_MIB, f"峰值内存 {peak_mib:.1f}MiB 超出预算"
