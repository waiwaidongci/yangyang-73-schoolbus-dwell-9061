from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from src.models.audit import Audit
from src.models.base import Base
from src.models.datasets import Dataset
from src.models.releases import Release
from src.models.reviews import Review
from src.models.runs import Run
from src.services import releases
from src.services.errors import BusinessError
from src.utils.content import digest


@pytest.fixture()
def db():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(engine, expire_on_commit=False)
    with Session.begin() as session:
        yield session


def _seed_run(db, run_id, dataset_digest, settings, *, approved=True, dataset_id=None):
    # 同一数据快照在真实系统里只有一个 datasets 行，多个计算单共享它。
    dataset_id = run_id if dataset_id is None else dataset_id
    if db.get(Dataset, dataset_id) is None:
        db.add(Dataset(id=dataset_id, name=f"batch-{dataset_id}", digest=dataset_digest, rows=[]))
    run = Run(
        id=run_id, dataset_id=dataset_id, owner="analyst", settings=settings,
        status="succeeded", result={"items": [{"key": "P1", "action": "extend_stop"}]},
    )
    db.add(run)
    if approved:
        db.add(Review(run_id=run_id, by="supervisor", decision="approved", note="ok"))
    return run


def _body(recipient="下一班执行组", actions=None):
    return SimpleNamespace(recipient=recipient, actions=[] if actions is None else actions)


def test_rerun_same_batch_does_not_issue_second_release(db):
    settings = {"buffer_budget_seconds": 200}
    digest_value = digest({"rows": "v2"})
    _seed_run(db, 1, digest_value, settings, dataset_id=1)
    _seed_run(db, 2, digest_value, settings, dataset_id=1)

    first = releases.publish(db, 1, _body(), "supervisor")
    # 同数据快照、同参数、同收件组的重跑单：返回原交接，不产生新签发。
    second = releases.publish(db, 2, _body(), "supervisor")
    assert second.id == first.id
    assert db.scalar(select(Release).where(Release.run_id == 2)) is None
    assert len(db.scalars(select(Release)).all()) == 1
    audit_events = [row.event for row in db.scalars(select(Audit)).all()]
    assert audit_events.count("release.published") == 1


def test_changed_batch_issues_new_release(db):
    _seed_run(db, 1, digest({"rows": "v1"}), {"buffer_budget_seconds": 200})
    _seed_run(db, 2, digest({"rows": "v2"}), {"buffer_budget_seconds": 200})

    first = releases.publish(db, 1, _body(), "supervisor")
    second = releases.publish(db, 2, _body(), "supervisor")
    assert second.id != first.id
    assert len(db.scalars(select(Release)).all()) == 2


def test_different_recipient_gets_own_release(db):
    digest_value = digest({"rows": "v2"})
    _seed_run(db, 1, digest_value, {"buffer_budget_seconds": 200}, dataset_id=1)
    _seed_run(db, 2, digest_value, {"buffer_budget_seconds": 200}, dataset_id=1)

    first = releases.publish(db, 1, _body(recipient="A 组"), "supervisor")
    second = releases.publish(db, 2, _body(recipient="B 组"), "supervisor")
    assert second.id != first.id


def test_republish_identical_request_returns_same_release(db):
    _seed_run(db, 1, digest({"rows": "v1"}), {"buffer_budget_seconds": 200})
    first = releases.publish(db, 1, _body(), "supervisor")
    again = releases.publish(db, 1, _body(), "supervisor")
    assert again.id == first.id


def test_release_requires_approval(db):
    _seed_run(db, 1, digest({"rows": "v1"}), {"buffer_budget_seconds": 200}, approved=False)
    with pytest.raises(BusinessError, match="复核"):
        releases.publish(db, 1, _body(), "supervisor")


def test_second_distinct_release_on_same_run_still_blocked(db):
    _seed_run(db, 1, digest({"rows": "v1"}), {"buffer_budget_seconds": 200})
    releases.publish(db, 1, _body(recipient="A 组"), "supervisor")
    with pytest.raises(BusinessError, match="已有交接"):
        releases.publish(db, 1, _body(recipient="B 组"), "supervisor")


def test_rerun_lookup_falls_back_to_original_release(db):
    digest_value = digest({"rows": "v2"})
    _seed_run(db, 1, digest_value, {"buffer_budget_seconds": 200}, dataset_id=1)
    _seed_run(db, 2, digest_value, {"buffer_budget_seconds": 200}, dataset_id=1)
    first = releases.publish(db, 1, _body(), "supervisor")
    # 重跑单自身没有交接行，但按批次能取回原始清单，导出接口不会 404。
    assert releases.lookup(db, 2).id == first.id
