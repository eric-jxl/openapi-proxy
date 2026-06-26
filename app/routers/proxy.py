import json
import time
import uuid
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from .. import crud
from ..config import settings
from ..database import get_db

router = APIRouter(tags=["proxy"])


def _truncate(value: Any, max_len: int = 1200) -> str:
    text = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
    return text[:max_len]


def _count_message_chars(messages: list[dict[str, Any]]) -> int:
    total = 0
    for msg in messages:
        content = msg.get("content", "")
        if isinstance(content, str):
            total += len(content)
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and isinstance(part.get("text"), str):
                    total += len(part["text"])
    return total


def _extract_context_metrics(body: dict[str, Any] | None) -> tuple[int | None, int | None, str | None]:
    if not body:
        return None, None, None

    model = body.get("model") if isinstance(body.get("model"), str) else None
    context_chars = 0

    if isinstance(body.get("messages"), list):
        context_chars += _count_message_chars(body["messages"])

    input_value = body.get("input")
    if isinstance(input_value, str):
        context_chars += len(input_value)
    elif isinstance(input_value, list):
        for item in input_value:
            if isinstance(item, str):
                context_chars += len(item)
            elif isinstance(item, dict):
                context_chars += len(json.dumps(item, ensure_ascii=False))

    estimated_context_tokens = (context_chars + 3) // 4 if context_chars > 0 else 0
    return estimated_context_tokens, context_chars, model


def _extract_usage(payload: dict[str, Any] | None) -> tuple[int | None, int | None, int | None]:
    if not payload:
        return None, None, None
    usage = payload.get("usage")
    if not isinstance(usage, dict):
        return None, None, None

    prompt = usage.get("prompt_tokens")
    completion = usage.get("completion_tokens")
    total = usage.get("total_tokens")

    return (
        int(prompt) if isinstance(prompt, int) else None,
        int(completion) if isinstance(completion, int) else None,
        int(total) if isinstance(total, int) else None,
    )


@router.api_route("/v1/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy_openai_compatible(
    full_path: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Response:
    request_id = str(uuid.uuid4())
    started_at = time.perf_counter()

    body_bytes = await request.body()
    request_json: dict[str, Any] | None = None

    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type and body_bytes:
        try:
            request_json = json.loads(body_bytes.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid JSON body: {exc.msg}") from exc

    estimated_context_tokens, context_chars, model = _extract_context_metrics(request_json)

    upstream_url = f"{settings.upstream_base_url.rstrip('/')}/v1/{full_path}"
    headers = {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in {"host", "content-length", "connection"}
    }

    if settings.upstream_api_key:
        headers["authorization"] = f"Bearer {settings.upstream_api_key}"

    try:
        async with httpx.AsyncClient(timeout=settings.upstream_timeout_seconds) as client:
            upstream_response = await client.request(
                method=request.method,
                url=upstream_url,
                params=request.query_params,
                headers=headers,
                content=body_bytes if body_bytes else None,
            )
    except httpx.RequestError as exc:
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        await crud.create_proxy_log(
            db,
            {
                "request_id": request_id,
                "method": request.method,
                "path": f"/v1/{full_path}",
                "model": model,
                "status_code": 502,
                "estimated_context_tokens": estimated_context_tokens,
                "context_chars": context_chars,
                "latency_ms": latency_ms,
                "request_excerpt": _truncate(request_json) if request_json else None,
                "error_message": str(exc),
            },
        )
        raise HTTPException(status_code=502, detail=f"Upstream request failed: {exc}") from exc

    latency_ms = int((time.perf_counter() - started_at) * 1000)

    response_json: dict[str, Any] | None = None
    response_content_type = upstream_response.headers.get("content-type", "")
    if "application/json" in response_content_type and upstream_response.content:
        try:
            response_json = upstream_response.json()
        except json.JSONDecodeError:
            response_json = None

    prompt_tokens, completion_tokens, total_tokens = _extract_usage(response_json)

    await crud.create_proxy_log(
        db,
        {
            "request_id": request_id,
            "method": request.method,
            "path": f"/v1/{full_path}",
            "model": model,
            "status_code": upstream_response.status_code,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "estimated_context_tokens": estimated_context_tokens,
            "context_chars": context_chars,
            "latency_ms": latency_ms,
            "request_excerpt": _truncate(request_json) if request_json else None,
            "response_excerpt": _truncate(response_json) if response_json else _truncate(upstream_response.text),
            "error_message": None if upstream_response.status_code < 400 else _truncate(upstream_response.text),
        },
    )

    response_headers = {
        key: value
        for key, value in upstream_response.headers.items()
        if key.lower() not in {"content-length", "connection", "transfer-encoding", "content-encoding"}
    }
    response_headers["x-proxy-request-id"] = request_id

    return Response(
        content=upstream_response.content,
        status_code=upstream_response.status_code,
        headers=response_headers,
        media_type=upstream_response.headers.get("content-type"),
    )
