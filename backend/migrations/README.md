# 初始数据库架构

首次运行由 FastAPI 启动流程调用 SQLAlchemy metadata 建立数据库。表定义位于 src/models/，同时适用于本项目的 Compose 数据库。

| 表 | 持久化内容 |
|---|---|
| datasets | 不可变导入快照，规范化行的 SHA-256 唯一 |
| runs | 数据版本和计算参数、队列状态、结果或错误 |
| reviews | 每个计算单一条签审，含签审人、意见和结论 |
| releases | 交接清单，含收件组、筛选动作和批次指纹 |
| audit | 计算及业务变更的追溯记录 |

## releases 批次指纹

`releases.batch_fingerprint` 为数据快照摘要与计算参数的组合指纹。同一批（同数据版本、同参数）补报后重跑并再次交接时，若收件组与动作一致，直接返回原始交接记录，不重复签发；`run_id` 因此不再加唯一约束，改由批次指纹支撑去重。

全新环境直接建表即可。已有命名卷的旧库缺少该列，开发环境可 `docker compose down -v` 清空演示卷后重建；保留数据时手动执行：

```sql
ALTER TABLE releases ADD COLUMN batch_fingerprint VARCHAR(64);
CREATE INDEX ix_releases_batch_fingerprint ON releases (batch_fingerprint);
-- 旧交接行回填：按其计算单的数据集摘要与参数生成指纹。
DROP INDEX IF EXISTS ix_releases_run_id; -- 若旧版本对 run_id 建过唯一索引
```

数据库使用命名卷。保存数据时用 docker compose down 停止系统，恢复运行会复用命名卷。只有确定要清空本地数据时才使用 docker compose down -v。
