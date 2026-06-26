from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import ProxyLog


async def create_proxy_log(db: AsyncSession, data: dict[str, Any]) -> ProxyLog:
    item = ProxyLog(**data)
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return item


async def list_recent_logs(db: AsyncSession, limit: int = 100) -> Sequence[ProxyLog]:
    result = await db.execute(select(ProxyLog).order_by(ProxyLog.created_at.desc()).limit(limit))
    return result.scalars().all()


async def get_summary(db: AsyncSession) -> dict[str, float | int]:
    result = await db.execute(
        select(
            func.count(ProxyLog.id),
            func.count().filter(ProxyLog.status_code < 400),
            func.count().filter(ProxyLog.status_code >= 400),
            func.coalesce(func.sum(ProxyLog.total_tokens), 0),
            func.coalesce(func.sum(ProxyLog.prompt_tokens), 0),
            func.coalesce(func.sum(ProxyLog.completion_tokens), 0),
            func.coalesce(func.avg(ProxyLog.estimated_context_tokens), 0),
        )
    )
    row = result.one()
    return {
        "request_count": int(row[0] or 0),
        "success_count": int(row[1] or 0),
        "error_count": int(row[2] or 0),
        "total_tokens": int(row[3] or 0),
        "prompt_tokens": int(row[4] or 0),
        "completion_tokens": int(row[5] or 0),
        "avg_context_tokens": float(row[6] or 0),
    }
