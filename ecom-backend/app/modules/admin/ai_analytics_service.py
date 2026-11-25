"""Metrics-only AI analytics aggregation service for Admin Dashboard.

Strictly exposes operational telemetry and aggregate statistics; never returns
conversation message bodies, user prompts, or private conversation contents.
"""

from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.modules.admin.ai_analytics_schemas import (
    AdminAiOverview,
    AdminAiTurnPage,
    AdminAiTurnRead,
    AiDailyPoint,
    AiErrorCountItem,
    AiModeBreakdown,
    AiModeFilter,
    AiModelPromptItem,
    AiStatusFilter,
    AiToolUsageItem,
)
from app.modules.assistant.models import (
    AssistantConversation,
    AssistantMessage,
    AssistantTurnMetric,
)

ALLOWED_DAY_WINDOWS = frozenset({1, 7, 30, 90})


def _utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _percentile(sorted_values: list[int], ratio: float) -> float:
    if not sorted_values:
        return 0.0
    index = max(0, min(len(sorted_values) - 1, int((len(sorted_values) - 1) * ratio)))
    return round(float(sorted_values[index]), 1)


def get_dashboard_ai_summary(db: Session) -> dict[str, int | float]:
    now = datetime.now(UTC)
    since = now - timedelta(days=7)
    total_7d = (
        db.scalar(
            select(func.count(AssistantTurnMetric.id)).where(
                AssistantTurnMetric.created_at >= since
            )
        )
        or 0
    )
    error_7d = (
        db.scalar(
            select(func.count(AssistantTurnMetric.id)).where(
                AssistantTurnMetric.created_at >= since,
                AssistantTurnMetric.status == "error",
            )
        )
        or 0
    )
    total_conversations = db.scalar(select(func.count(AssistantConversation.id))) or 0
    return {
        "ai_turns_7d": int(total_7d),
        "ai_conversations": int(total_conversations),
        "ai_error_rate_7d": round(error_7d / total_7d, 4) if total_7d else 0.0,
    }


def get_ai_overview(
    db: Session,
    *,
    days: int = 7,
    mode: AiModeFilter = "all",
) -> AdminAiOverview:
    if days not in ALLOWED_DAY_WINDOWS:
        raise HTTPException(
            status_code=422,
            detail="days must be one of 1, 7, 30, 90",
        )

    now = datetime.now(UTC)
    since = now - timedelta(days=days)

    turn_stmt = select(AssistantTurnMetric).where(AssistantTurnMetric.created_at >= since)
    conv_stmt = select(func.count(AssistantConversation.id)).where(
        AssistantConversation.updated_at >= since
    )
    msg_stmt = (
        select(func.count(AssistantMessage.id))
        .join(AssistantConversation, AssistantConversation.id == AssistantMessage.conversation_id)
        .where(AssistantMessage.created_at >= since)
    )
    if mode != "all":
        turn_stmt = turn_stmt.where(AssistantTurnMetric.mode == mode)
        conv_stmt = conv_stmt.where(AssistantConversation.mode == mode)
        msg_stmt = msg_stmt.where(AssistantConversation.mode == mode)

    rows = db.scalars(turn_stmt).all()
    total_conversations = int(db.scalar(conv_stmt) or 0)
    total_messages = int(db.scalar(msg_stmt) or 0)

    total_turns = len(rows)
    ok_turns = sum(1 for r in rows if r.status == "ok")
    error_turns = total_turns - ok_turns
    active_user_ids = {r.owner_id for r in rows if r.owner_id is not None}

    latencies = sorted(max(0, int(r.duration_ms)) for r in rows)
    latency_avg = round(sum(latencies) / total_turns, 1) if total_turns else 0.0
    latency_p50 = _percentile(latencies, 0.50)
    latency_p95 = _percentile(latencies, 0.95)

    input_tokens = sum(int(r.input_tokens) for r in rows)
    output_tokens = sum(int(r.output_tokens) for r in rows)
    cached_tokens = sum(int(r.cached_tokens) for r in rows)
    total_tool_rounds = sum(int(r.tool_rounds) for r in rows)
    total_tool_errors = sum(int(r.tool_errors) for r in rows)

    tool_counts: Counter[str] = Counter()
    error_counts: Counter[str] = Counter()
    mode_users: dict[str, set] = {"customer": set(), "seller": set()}
    mode_stats: dict[str, dict[str, int]] = {
        "customer": {"turns": 0, "ok_turns": 0, "error_turns": 0},
        "seller": {"turns": 0, "ok_turns": 0, "error_turns": 0},
    }
    model_prompt_buckets: dict[tuple[str, str], dict[str, int]] = defaultdict(
        lambda: {"turns": 0, "error_turns": 0, "latency_sum": 0, "total_tokens": 0}
    )

    # Zero-fill daily buckets for contiguous chart rendering
    day_keys = [
        (now.date() - timedelta(days=offset)).isoformat()
        for offset in range(days - 1, -1, -1)
    ]
    daily_buckets: dict[str, dict[str, int]] = {
        key: {
            "total_turns": 0,
            "customer_turns": 0,
            "seller_turns": 0,
            "error_turns": 0,
            "latency_sum": 0,
            "total_tokens": 0,
        }
        for key in day_keys
    }

    for row in rows:
        bucket_mode = row.mode if row.mode in mode_stats else "customer"
        mode_stats[bucket_mode]["turns"] += 1
        if row.status == "ok":
            mode_stats[bucket_mode]["ok_turns"] += 1
        else:
            mode_stats[bucket_mode]["error_turns"] += 1
            error_counts[row.error_type or "UnknownError"] += 1
        if row.owner_id is not None:
            mode_users[bucket_mode].add(row.owner_id)

        for tool_name in row.tools_used or []:
            if isinstance(tool_name, str) and tool_name.strip():
                tool_counts[tool_name.strip()] += 1

        mp_key = (row.model or "unknown", row.prompt_version or "unknown")
        mp = model_prompt_buckets[mp_key]
        mp["turns"] += 1
        if row.status != "ok":
            mp["error_turns"] += 1
        mp["latency_sum"] += int(row.duration_ms)
        mp["total_tokens"] += int(row.input_tokens) + int(row.output_tokens)

        day_key = _utc(row.created_at).date().isoformat()
        if day_key in daily_buckets:
            d = daily_buckets[day_key]
            d["total_turns"] += 1
            if bucket_mode == "seller":
                d["seller_turns"] += 1
            else:
                d["customer_turns"] += 1
            if row.status != "ok":
                d["error_turns"] += 1
            d["latency_sum"] += int(row.duration_ms)
            d["total_tokens"] += int(row.input_tokens) + int(row.output_tokens)

    total_tool_calls = sum(tool_counts.values())

    by_mode = {
        m: AiModeBreakdown(
            turns=stats["turns"],
            ok_turns=stats["ok_turns"],
            error_turns=stats["error_turns"],
            active_users=len(mode_users[m]),
        )
        for m, stats in mode_stats.items()
    }

    daily_series = [
        AiDailyPoint(
            date=key,
            total_turns=d["total_turns"],
            customer_turns=d["customer_turns"],
            seller_turns=d["seller_turns"],
            error_turns=d["error_turns"],
            avg_latency_ms=(
                round(d["latency_sum"] / d["total_turns"], 1) if d["total_turns"] else 0.0
            ),
            total_tokens=d["total_tokens"],
        )
        for key, d in daily_buckets.items()
    ]

    tool_usage = [
        AiToolUsageItem(tool_name=name, call_count=count)
        for name, count in tool_counts.most_common(20)
    ]
    errors_by_type = [
        AiErrorCountItem(error_type=err_type, count=count)
        for err_type, count in error_counts.most_common(15)
    ]
    by_model_prompt = [
        AiModelPromptItem(
            model=model_name,
            prompt_version=prompt_ver,
            turns=bucket["turns"],
            error_turns=bucket["error_turns"],
            avg_latency_ms=(
                round(bucket["latency_sum"] / bucket["turns"], 1) if bucket["turns"] else 0.0
            ),
            total_tokens=bucket["total_tokens"],
        )
        for (model_name, prompt_ver), bucket in sorted(
            model_prompt_buckets.items(),
            key=lambda item: item[1]["turns"],
            reverse=True,
        )
    ]

    return AdminAiOverview(
        days=days,
        mode=mode,
        generated_at=now,
        total_turns=total_turns,
        ok_turns=ok_turns,
        error_turns=error_turns,
        error_rate=round(error_turns / total_turns, 4) if total_turns else 0.0,
        active_users=len(active_user_ids),
        total_conversations=total_conversations,
        total_messages=total_messages,
        avg_turns_per_conversation=(
            round(total_turns / total_conversations, 2) if total_conversations else 0.0
        ),
        latency_avg_ms=latency_avg,
        latency_p50_ms=latency_p50,
        latency_p95_ms=latency_p95,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cached_tokens=cached_tokens,
        cache_hit_rate=round(cached_tokens / input_tokens, 4) if input_tokens else 0.0,
        avg_tool_rounds=round(total_tool_rounds / total_turns, 2) if total_turns else 0.0,
        total_tool_calls=total_tool_calls,
        total_tool_errors=total_tool_errors,
        tool_error_rate=round(total_tool_errors / total_tool_calls, 4) if total_tool_calls else 0.0,
        by_mode=by_mode,
        daily_series=daily_series,
        tool_usage=tool_usage,
        errors_by_type=errors_by_type,
        by_model_prompt=by_model_prompt,
    )


def list_ai_turns(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 30,
    mode: AiModeFilter = "all",
    status: AiStatusFilter = "all",
    error_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> AdminAiTurnPage:
    if page < 1 or not 1 <= page_size <= 100:
        raise HTTPException(status_code=422, detail="Invalid pagination")

    filters = []
    if mode != "all":
        filters.append(AssistantTurnMetric.mode == mode)
    if status != "all":
        filters.append(AssistantTurnMetric.status == status)
    if error_type and error_type.strip():
        filters.append(AssistantTurnMetric.error_type == error_type.strip())
    if date_from is not None:
        filters.append(AssistantTurnMetric.created_at >= _utc(date_from))
    if date_to is not None:
        filters.append(AssistantTurnMetric.created_at <= _utc(date_to))

    total = int(
        db.scalar(select(func.count(AssistantTurnMetric.id)).where(*filters)) or 0
    )
    rows = db.scalars(
        select(AssistantTurnMetric)
        .where(*filters)
        .order_by(desc(AssistantTurnMetric.created_at), desc(AssistantTurnMetric.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    available_errors = [
        err
        for err in db.scalars(
            select(AssistantTurnMetric.error_type)
            .where(AssistantTurnMetric.error_type.is_not(None))
            .distinct()
            .order_by(AssistantTurnMetric.error_type.asc())
        ).all()
        if err
    ]

    return AdminAiTurnPage(
        items=[
            AdminAiTurnRead(
                id=row.id,
                trace_id=row.trace_id,
                mode=row.mode,  # type: ignore[arg-type]
                status=row.status,  # type: ignore[arg-type]
                error_type=row.error_type,
                model=row.model,
                prompt_version=row.prompt_version,
                duration_ms=row.duration_ms,
                tool_rounds=row.tool_rounds,
                tools_used=list(row.tools_used or []),
                tool_errors=row.tool_errors,
                input_tokens=row.input_tokens,
                output_tokens=row.output_tokens,
                cached_tokens=row.cached_tokens,
                products_returned=row.products_returned,
                shops_returned=row.shops_returned,
                created_at=row.created_at,
            )
            for row in rows
        ],
        page=page,
        page_size=page_size,
        total=total,
        available_error_types=available_errors,
    )
