from __future__ import annotations

import os
import re
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Query
from pydantic import BaseModel, Field
from supabase import create_client

from app.routers.session import get_current_user_id

router = APIRouter(prefix="/api/shorts", tags=["shorts"])

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()

if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
    raise RuntimeError("SUPABASE ENV missing")

supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)

YOUTUBE_RE = re.compile(
    r"^(https?://)?(www\.)?(youtube\.com/(watch\?v=|shorts/)|youtu\.be/)[A-Za-z0-9_-]{6,}",
    re.IGNORECASE,
)


class ShortGenerateRequest(BaseModel):
    reference_url: str | None = None
    topic: str | None = Field(default=None, max_length=500)
    language: str = Field(default="tr", min_length=2, max_length=16)
    style: str | None = Field(default=None, max_length=300)
    duration_seconds: int = Field(default=25, ge=15, le=60)
    visibility: Literal["public", "private"] = "public"


def _clean_url(value: str | None) -> str | None:
    value = str(value or "").strip()
    return value or None


@router.post("/generate")
def create_short_job(
    body: ShortGenerateRequest,
    authorization: str | None = Header(default=None),
):
    user_id = get_current_user_id(authorization)
    reference_url = _clean_url(body.reference_url)
    topic = str(body.topic or "").strip() or None

    if not reference_url and not topic:
        raise HTTPException(status_code=400, detail="reference_url_or_topic_required")

    if reference_url and not YOUTUBE_RE.match(reference_url):
        raise HTTPException(status_code=400, detail="invalid_youtube_url")

    payload = {
        "user_id": user_id,
        "reference_url": reference_url,
        "topic": topic,
        "language": body.language.strip().lower(),
        "style": str(body.style or "").strip() or None,
        "duration_seconds": body.duration_seconds,
        "status": "pending",
        "provider": "viral_short_v1",
        "progress_stage": "queued",
        "request_metadata": {"visibility": body.visibility},
    }

    try:
        response = (
            supabase.table("short_generation_jobs")
            .insert(payload)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"short_job_create_failed: {exc}") from exc

    rows = response.data or []
    if not rows:
        raise HTTPException(status_code=500, detail="short_job_create_failed")

    row = rows[0]
    return {
        "ok": True,
        "job": {
            "id": row.get("id"),
            "status": row.get("status"),
            "progress_stage": row.get("progress_stage"),
            "reference_url": row.get("reference_url"),
            "topic": row.get("topic"),
            "duration_seconds": row.get("duration_seconds"),
            "created_at": row.get("created_at"),
        },
    }


@router.get("/jobs/{job_id}")
def get_short_job(
    job_id: str,
    authorization: str | None = Header(default=None),
):
    user_id = get_current_user_id(authorization)

    try:
        response = (
            supabase.table("short_generation_jobs")
            .select(
                "id,status,progress_stage,reference_url,topic,language,style,duration_seconds,"
                "short_id,result_video_url,error_message,created_at,updated_at,completed_at"
            )
            .eq("id", job_id)
            .eq("user_id", user_id)
            .maybe_single()
            .execute()
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"short_job_read_failed: {exc}") from exc

    row = response.data or None
    if not row:
        raise HTTPException(status_code=404, detail="short_job_not_found")

    return {"ok": True, "job": row}


@router.get("/feed")
def get_short_feed(
    content: Literal["all", "music", "viral"] = Query(default="all"),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
):
    query = (
        supabase.table("shorts")
        .select(
            "id,content_type,title,topic,language,video_url,duration_seconds,source_type,"
            "viral_score,view_count,like_count,share_count,download_count,created_at"
        )
        .eq("status", "active")
        .eq("visibility", "public")
        .order("created_at", desc=True)
        .range(offset, offset + limit - 1)
    )

    if content != "all":
        query = query.eq("content_type", content)

    try:
        response = query.execute()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"short_feed_failed: {exc}") from exc

    return {
        "ok": True,
        "content": content,
        "items": response.data or [],
        "limit": limit,
        "offset": offset,
    }
