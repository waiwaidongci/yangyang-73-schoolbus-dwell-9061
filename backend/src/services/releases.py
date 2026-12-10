from sqlalchemy import select

from src.constants.enums import Decision
from src.domain.spec import ACTIONS
from src.models.datasets import Dataset
from src.models.releases import Release
from src.models.reviews import Review
from src.models.runs import Run
from src.services.audit import record
from src.services.errors import BusinessError
from src.utils.content import digest


def batch_fingerprint(db, run):
    """同批口径：同一数据快照、同一组计算参数即视为同一批。"""
    dataset = db.get(Dataset, run.dataset_id)
    return digest({'dataset_digest': dataset.digest, 'settings': run.settings})


def publish(db, run_id, body, actor):
    run = db.get(Run, run_id, with_for_update=True)
    if run is None:
        raise BusinessError('计算单不存在', 404)
    if not db.scalar(select(Review.id).where(Review.run_id == run_id, Review.decision == Decision.APPROVED)):
        raise BusinessError('请先通过复核', 409)
    if set(body.actions) - set(ACTIONS):
        raise BusinessError('包含未声明的交接动作')
    actions = sorted(body.actions)
    if actions and not any(item['action'] in actions for item in run.result['items']):
        raise BusinessError('计算结果中没有选中的交接动作')

    existing = db.scalar(select(Release).where(Release.run_id == run_id))
    fingerprint = batch_fingerprint(db, run)
    if existing:
        if (existing.recipient, existing.actions, existing.by) == (body.recipient, actions, actor):
            return existing
        raise BusinessError('计算单已有交接记录', 409)

    # 同一批（同数据快照、同参数）已向同一收件组交接过：重跑不重复签发，返回原清单。
    duplicate = db.scalar(
        select(Release)
        .join(Run, Run.id == Release.run_id)
        .where(
            Release.batch_fingerprint == fingerprint,
            Release.recipient == body.recipient,
            Release.actions == actions,
        )
        .order_by(Release.id)
    )
    if duplicate is not None:
        return duplicate

    release = Release(
        run_id=run_id, recipient=body.recipient, by=actor,
        actions=actions, batch_fingerprint=fingerprint,
    )
    db.add(release)
    db.flush()
    record(db, actor, 'release.published', release.id)
    return release


def lookup(db, run_id):
    item = db.scalar(select(Release).where(Release.run_id == run_id))
    if item is None:
        # 重跑单与已交接批次合并时，回退到该批次的原始交接清单。
        run = db.get(Run, run_id)
        if run is not None:
            item = db.scalar(
                select(Release)
                .join(Run, Run.id == Release.run_id)
                .where(Release.batch_fingerprint == batch_fingerprint(db, run))
                .order_by(Release.id)
            )
    if item is None:
        raise BusinessError('该计算单尚未交接', 404)
    return item
