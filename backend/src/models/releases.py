from datetime import datetime

from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base, UTC_DATETIME, utc_now


class Release(Base):
    __tablename__ = 'releases'
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey('runs.id'), index=True)
    recipient: Mapped[str] = mapped_column(String(100))
    by: Mapped[str] = mapped_column('publisher', String(60))
    actions: Mapped[list] = mapped_column(JSON)
    # 数据快照与参数指纹，用于同一批重跑时识别重复交接。
    batch_fingerprint: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME, default=utc_now)
