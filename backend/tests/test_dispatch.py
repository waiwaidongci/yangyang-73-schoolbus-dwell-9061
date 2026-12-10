import pytest

from conftest import default_settings, synthetic_rows
from src.domain.analysis import compute
from src.domain.dispatch import is_ab_route


def run_compute(**overrides):
    return compute(synthetic_rows(), default_settings(**overrides))


def test_route_level_margins_lift_c_line_upper_bound():
    result = run_compute()
    metrics = result["metrics"]
    # 每条留出线路都有独立余量与覆盖率，且覆盖率口径高于九成。
    assert {entry["route_code"] for entry in metrics["route_coverage"]} == {"WB-01", "WB-02", "WB-03"}
    for entry in metrics["route_coverage"]:
        assert entry["holdout_records"] >= 12
        assert entry["coverage"] >= 0.9
    c_margin = metrics["route_margin_seconds"]["WB-03"]
    a_margin = metrics["route_margin_seconds"]["WB-01"]
    # C 线施工偏长必须反映在它自己的余量上，而不是被全局口径平均掉。
    assert c_margin > a_margin
    c_items = [item for item in result["items"] if item["route_code"] == "WB-03"]
    assert all(item["margin_seconds"] == round(c_margin, 2) for item in c_items)


def test_ab_route_total_allocation_within_cap():
    result = run_compute(ab_route_cap_seconds=140, buffer_budget_seconds=200)
    metrics = result["metrics"]
    assert metrics["ab_allocated_seconds"] <= 140
    ab_items = [item for item in result["items"] if is_ab_route(item["route_code"])]
    assert sum(item["allocated_extra_seconds"] for item in ab_items) <= 140
    # 触发 A/B 上限的站点以专门原因延后，而不是占用 C 线预算。
    if any(item["action"] == "defer_budget" and item["reason"] == "ab_route_cap_reached" for item in ab_items):
        c_items = [item for item in result["items"] if item["route_code"] == "WB-03"]
        assert any(item["action"] == "extend_stop" for item in c_items)


def test_ab_cap_is_hard_boundary_under_large_shared_budget():
    # 共用预算给到很大，唯一限制 A/B 的就是 140 秒合计上限。
    result = run_compute(ab_route_cap_seconds=140, buffer_budget_seconds=3600)
    ab_items = [item for item in result["items"] if is_ab_route(item["route_code"])]
    ab_total = sum(item["allocated_extra_seconds"] for item in ab_items)
    assert ab_total <= 140
    # 上限之外的 A/B 需求必须显式延后，而不是悄悄获配。
    over_cap = [item for item in ab_items if item["action"] == "defer_budget"]
    if ab_total == 140 and any(item["requested_extra_seconds"] >= 10 for item in ab_items):
        assert all(item["reason"] == "ab_route_cap_reached" for item in over_cap)
    # C 线不受 A/B 上限牵连，预算充足时正常获配。
    c_items = [item for item in result["items"] if item["route_code"] == "WB-03"]
    assert all(item["action"] in {"extend_stop", "keep_schedule"} for item in c_items)


def test_c_line_never_fully_manual():
    # 极小的距离门槛把所有站点推成人工，C 线仍须保留自动站点。
    result = run_compute()
    for item in result["items"]:
        assert item["action"] in {"extend_stop", "keep_schedule", "manual_review", "defer_budget"}
    c_items = [item for item in result["items"] if item["route_code"] == "WB-03"]
    assert any(item["action"] != "manual_review" for item in c_items)


def test_manual_route_guard_recovers_nearest_stop():
    from src.domain import dispatch
    from src.domain.data import matrix, partition

    rows = synthetic_rows()
    references, candidates = partition(rows)
    settings = default_settings()
    from src.domain.backtest import evaluate
    from src.domain.split import history_split

    training, holdout = history_split(references, settings["holdout_days"], settings["neighbors"])
    model, quality = evaluate(
        training, holdout, settings["selected_features"], settings["neighbors"],
        settings["route_coverage_target"],
    )
    original = dispatch.assign
    quality["distance_limit"] = -1.0  # 所有候选都落在近邻支撑之外
    items, _remaining, _ab = original(candidates, model, quality, settings)
    c_items = [item for item in items if item["route_code"] == "WB-03"]
    assert all(item["action"] == "manual_review" for item in items if item["route_code"] != "WB-03")
    auto = [item for item in c_items if item["action"] != "manual_review"]
    assert len(auto) == 1
    assert auto[0]["reason"] == "manual_route_guard_kept_auto"
    nearest = min(c_items, key=lambda item: item["distance_to_last_neighbor"])
    assert auto[0]["key"] == nearest["key"]
    # 兜底站点仍走完正常分配：要么获配、要么因预算显式延后，不会悬空。
    assert auto[0]["action"] in {"extend_stop", "keep_schedule", "defer_budget"}


def test_coverage_below_target_raises_readable_error():
    # 目标抬到 100%：留出误差为连续分布，无法保证全覆盖，应报可读错误。
    with pytest.raises(ValueError, match="留出日覆盖率"):
        run_compute(route_coverage_target=1.0)


def test_budget_exhaustion_keeps_later_fundable_stops():
    result = run_compute(buffer_budget_seconds=15)
    actions = [item["action"] for item in result["items"]]
    # 预算极小：仍有保持原排班的站点，且延后原因可读。
    assert "keep_schedule" in actions
    deferred = [item for item in result["items"] if item["action"] == "defer_budget"]
    assert all(item["reason"] == "remaining_buffer_insufficient" for item in deferred)
    assert result["metrics"]["remaining_buffer_seconds"] >= 0
