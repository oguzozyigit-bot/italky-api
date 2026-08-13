from __future__ import annotations

import os
from typing import List

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from app.routers.auth import router as auth_router
from app.routers.session import router as session_router
from app.routers.sso_bridge import router as sso_bridge_router
from app.routers.ios_iap import router as ios_iap_router
from app.routers.license import router as license_router
from app.routers.delete_account import router as delete_account_router
from app.routers.italkyai_chat import router as italkyai_chat_router
from app.routers.italkyai_voice import router as italkyai_voice_router
from app.routers.push_token import router as push_token_router
from app.routers.whatsapp_bridge import router as whatsapp_bridge_router
from app.routers.shorts import router as shorts_router
# ROUTER IMPORTS
from app.routers.ui_translate import router as ui_translate_router
from app.routers.wallet import router as wallet_router
from app.routers.promo import router as promo_router
from app.routers.corporate_promo import router as corporate_promo_router
from app.routers.corporate_promo_admin import router as corporate_promo_admin_router
from app.routers.site_translate import router as site_translate_router
from app.routers.meeting import router as meeting_router
from app.routers.activation_links import activation_router
from app.routers.trendyol import mp_router as marketplace_router
from app.routers.trendyol import router as trendyol_router

# CORE ROUTERS
from app.routers.chat_ai import router as chat_ai_router
from app.routers.translate_ai import router as translate_ai_router
from app.routers.command_parse import router as command_parse_router
from app.routers.admin import router as admin_router
from app.routers.f2f_ws import router as f2f_ws_router
from app.routers.tts import router as tts_router
from app.routers.voice_enroll import router as voice_enroll_router

# BILLING ROUTERS
from app.routers.billing_google_tokens_secure import router as billing_google_tokens_secure_router
from app.routers.billing_google import router as billing_google_router
from app.routers.billing_google_inapp import router as billing_google_inapp_router
from app.routers.google_play_entitlement import router as google_play_entitlement_router
from app.routers.google_voided_purchases import router as google_voided_purchases_router
from app.routers.store_purchase_admin import router as store_purchase_admin_router
from app.routers.usage_billing import router as usage_billing_router
from app.routers.apple_server_notifications import router as apple_server_notifications_router

# OPTIONAL ROUTERS
try:
    from app.routers.exam_pro import router as exam_pro_router
    has_exam_pro = True
except Exception:
    exam_pro_router = None
    has_exam_pro = False

try:
    from app.routers.level_test import router as level_test_router
    has_level_test = True
except Exception:
    level_test_router = None
    has_level_test = False

try:
    from app.routers.ocr import router as ocr_router
    has_ocr = True
except Exception:
    ocr_router = None
    has_ocr = False

try:
    from app.routers.offline import router as offline_router
    has_offline = True
except Exception:
    offline_router = None
    has_offline = False

try:
    from app.routers.push_admin import router as push_admin_router
    has_push_admin = True
except Exception:
    push_admin_router = None
    has_push_admin = False

APP_VERSION = os.getenv("APP_VERSION", "italky-api-v3.3").strip()

app = FastAPI(
    title="italky Academy API",
    version=APP_VERSION,
    description="Backend service for italky Academy",
    redirect_slashes=False,
)

# ===============================
# STATIC
# ===============================
os.makedirs("static", exist_ok=True)
app.mount("/assets", StaticFiles(directory="static"), name="assets")

# ===============================
# CORS
# ===============================
_BASE_ORIGINS: List[str] = [
    "https://italky.ai",
    "https://www.italky.ai",
    "https://icany.ai",
    "https://www.icany.ai",
    "https://italky-web.vercel.app",
    "http://localhost:5173",
    "http://localhost:3000",
    "http://localhost:8080",
]

_ENV_ORIGINS: List[str] = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "").split(",")
    if o.strip().startswith("http")
]

ALLOWED_ORIGINS: List[str] = list(dict.fromkeys(_BASE_ORIGINS + _ENV_ORIGINS))

ALLOWED_ORIGIN_REGEX = (
    r"https://([\w-]+\.)?italky\.ai"
    r"|https://([\w-]+\.)?icany\.ai"
    r"|https://italky-web[\w-]*\.vercel\.app"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=ALLOWED_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=86400,
)

# ===============================
# ROUTERS
# ===============================
app.include_router(translate_ai_router, prefix="/api")
app.include_router(command_parse_router, prefix="/api")
app.include_router(tts_router, prefix="/api")
app.include_router(f2f_ws_router, prefix="/api")
app.include_router(admin_router, prefix="/api")
app.include_router(corporate_promo_admin_router)
app.include_router(voice_enroll_router, prefix="/api")
app.include_router(chat_ai_router, prefix="/api")
app.include_router(ui_translate_router, prefix="/api")
app.include_router(meeting_router)
app.include_router(push_token_router)
app.include_router(shorts_router)

app.include_router(italkyai_chat_router)
app.include_router(italkyai_voice_router)
app.include_router(wallet_router)
app.include_router(promo_router)
app.include_router(corporate_promo_router)
app.include_router(site_translate_router)
app.include_router(whatsapp_bridge_router)
app.include_router(activation_router)
app.include_router(trendyol_router)
app.include_router(marketplace_router)
if has_push_admin and push_admin_router:
    app.include_router(push_admin_router)

app.include_router(session_router)
app.include_router(sso_bridge_router)
app.include_router(ios_iap_router)
app.include_router(license_router)
app.include_router(delete_account_router)

# AUTH
app.include_router(auth_router)

# BILLING
app.include_router(google_play_entitlement_router)
app.include_router(billing_google_tokens_secure_router)
app.include_router(billing_google_router)
app.include_router(billing_google_inapp_router)
app.include_router(store_purchase_admin_router)
app.include_router(google_voided_purchases_router)
app.include_router(apple_server_notifications_router)
app.include_router(usage_billing_router)

# OPTIONAL
if has_offline and offline_router:
    app.include_router(offline_router, prefix="/api")

if has_level_test and level_test_router:
    app.include_router(level_test_router, prefix="/api")

if has_exam_pro and exam_pro_router:
    app.include_router(exam_pro_router, prefix="/api")

if has_ocr and ocr_router:
    app.include_router(ocr_router, prefix="/api")

# ===============================
# HEALTH
# ===============================
@app.get("/")
def root():
    return {
        "status": "online",
        "service": "italky-academy-api",
        "version": APP_VERSION,
    }


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/api/healthz")
def api_healthz():
    return {"status": "ok"}


@app.get("/favicon.ico")
async def favicon():
    return Response(status_code=204)
