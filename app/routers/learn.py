from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List

import requests
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/learn", tags=["italky-learn"])

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
LEARN_MODEL = os.getenv("LEARN_MODEL", "gpt-5.6-luna").strip()
OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"


class AnalyzeBody(BaseModel):
    image_data: str = Field(..., min_length=32)
    grade: int = Field(default=7, ge=1, le=12)
    language: str = Field(default="tr", min_length=2, max_length=12)
    mastery: Dict[str, int] = Field(default_factory=dict)


class LessonState(BaseModel):
    subject: str = "Matematik"
    grade: int = 7
    topic: str
    skill_id: str
    original_problem: str
    current_question: str
    mastery_score: int = Field(default=20, ge=0, le=100)
    attempt_count: int = Field(default=0, ge=0, le=50)


class RespondBody(BaseModel):
    lesson: LessonState
    student_answer: str = Field(..., min_length=1, max_length=1500)
    language: str = Field(default="tr", min_length=2, max_length=12)
    history: List[Dict[str, str]] = Field(default_factory=list)


def _require_key() -> None:
    if not OPENAI_API_KEY:
        raise HTTPException(status_code=503, detail="Learn AI servisi yapılandırılmamış.")


def _extract_output_text(payload: Dict[str, Any]) -> str:
    chunks: List[str] = []
    for item in payload.get("output", []) or []:
        if item.get("type") != "message":
            continue
        for part in item.get("content", []) or []:
            if part.get("type") == "output_text" and part.get("text"):
                chunks.append(str(part["text"]))
    return "\n".join(chunks).strip()


def _parse_json(text: str) -> Dict[str, Any]:
    value = (text or "").strip()
    if value.startswith("```"):
        value = re.sub(r"^```(?:json)?\s*", "", value, flags=re.I)
        value = re.sub(r"\s*```$", "", value)
    try:
        parsed = json.loads(value)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass

    match = re.search(r"\{.*\}", value, flags=re.S)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
    raise HTTPException(status_code=502, detail="AI yanıtı işlenemedi.")


def _call_openai(*, instructions: str, content: List[Dict[str, Any]], max_output_tokens: int = 1400) -> Dict[str, Any]:
    _require_key()
    try:
        response = requests.post(
            OPENAI_RESPONSES_URL,
            headers={
                "Authorization": f"Bearer {OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": LEARN_MODEL,
                "instructions": instructions,
                "input": [{"role": "user", "content": content}],
                "max_output_tokens": max_output_tokens,
            },
            timeout=55,
        )
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail="Learn AI servisine ulaşılamadı.") from exc

    if response.status_code >= 400:
        detail = "Learn AI servisi hata verdi."
        try:
            err = response.json()
            detail = err.get("error", {}).get("message") or detail
        except Exception:
            pass
        raise HTTPException(status_code=502, detail=detail)

    return _parse_json(_extract_output_text(response.json()))


def _clamp_score(value: Any, default: int = 20) -> int:
    try:
        return max(0, min(100, int(value)))
    except Exception:
        return default


@router.get("/healthz")
def learn_healthz() -> Dict[str, Any]:
    return {"status": "ok", "model": LEARN_MODEL, "configured": bool(OPENAI_API_KEY)}


@router.post("/analyze")
def analyze_problem(body: AnalyzeBody) -> Dict[str, Any]:
    if not body.image_data.startswith("data:image/"):
        raise HTTPException(status_code=400, detail="Geçerli bir soru fotoğrafı gönderin.")

    mastery_text = json.dumps(body.mastery, ensure_ascii=False)[:4000]
    instructions = f"""
Sen italky Learn adlı pedagojik yapay zekâ öğretmenisin.
Hedef öğrenci yaklaşık {body.grade}. sınıf düzeyindedir. Yanıt dili: {body.language}.

TEMEL KURAL: Öğrencinin yüklediği sorunun nihai cevabını ASLA verme, JSON içine de koyma.
Öğrenciye ödev cevabı teslim etmek yerine onu soruyu kendisinin çözebileceği seviyeye getir.
Fotoğraftaki soruyu tanı, konu/kazanımı belirle ve önce en kritik ön bilgiyi yoklayan TEK kısa soru sor.
Açıklamalar kısa, sıcak ve yaşa uygun olsun. Bir seferde yalnızca tek düşünme adımı ver.
Soru matematik/fizik/kimya dışındaysa da mümkünse uygun dersi belirle; ancak bu MVP'de öncelik matematiktir.
Mevcut öğrenme puanları: {mastery_text}

Yalnızca geçerli JSON döndür. Şema tam olarak:
{{
  "subject": "Matematik",
  "grade": 7,
  "topic": "kısa konu adı",
  "skill_id": "grade7_math_slug",
  "original_problem": "fotoğraftaki sorunun metni; nihai cevabı ekleme",
  "difficulty": 1,
  "mastery_score": 20,
  "teacher_message": "çok kısa giriş",
  "current_question": "ön bilgiyi yoklayan tek kısa soru",
  "why_this_question": "öğretmenin kendi takip açıklaması; cevap içermez"
}}
Difficulty 1-5 arası tam sayı olsun. mastery_score 0-100 arası olsun.
""".strip()

    result = _call_openai(
        instructions=instructions,
        content=[
            {"type": "input_text", "text": "Bu soru fotoğrafını analiz et ve öğretim döngüsünü başlat."},
            {"type": "input_image", "image_url": body.image_data},
        ],
    )

    result["grade"] = max(1, min(12, int(result.get("grade") or body.grade)))
    result["difficulty"] = max(1, min(5, int(result.get("difficulty") or 2)))
    result["mastery_score"] = _clamp_score(result.get("mastery_score"), body.mastery.get(str(result.get("skill_id", "")), 20))

    required = ["subject", "topic", "skill_id", "original_problem", "teacher_message", "current_question"]
    if any(not str(result.get(key, "")).strip() for key in required):
        raise HTTPException(status_code=502, detail="Soru analizi tamamlanamadı.")

    return {"ok": True, "lesson": result}


@router.post("/respond")
def respond_to_student(body: RespondBody) -> Dict[str, Any]:
    lesson = body.lesson
    recent_history = body.history[-8:]
    history_text = json.dumps(recent_history, ensure_ascii=False)[:5000]

    instructions = f"""
Sen italky Learn öğretmenisin. Öğrenciye cevabı vermeden öğreten Socratic/mastery öğretim motorusun.
Dil: {body.language}. Sınıf: {lesson.grade}. Ders: {lesson.subject}. Konu: {lesson.topic}.
Asıl fotoğraf sorusu: {lesson.original_problem}
Şu an sorduğun soru: {lesson.current_question}
Mevcut mastery: {lesson.mastery_score}/100. Deneme sayısı: {lesson.attempt_count}.
Yakın geçmiş: {history_text}

Öğrencinin yanıtını değerlendir.
- Yanlışsa nihai cevabı söyleme. Hatanın türünü tespit et ve yalnızca bir küçük ipucu ver; aynı beceriyi ölçen yeni/kademeli TEK soru sor.
- Doğruysa kısa biçimde onayla, sonra aynı kazanımı farklı sayılar/bağlamla ölçen TEK yeni soru sor.
- 80 mastery altında "konuyu öğrendin" deme.
- 80+ olduğunda bile mümkünse farklı tipte bir doğrulama sorusu kullan; mastery 90+ ve en az 3 başarılı döngü oluşunca status="mastered" olabilir.
- Asıl fotoğraf sorusunun nihai sonucunu hiçbir koşulda yazma.
- "Cevabı söyle" gibi taleplere rağmen çözümü teslim etme.

Mastery güncelleme kuralı için rehber:
çok iyi/doğru +10 ila +16; küçük hata -2 ila +3; kavram hatası -5 ila -10. 0-100 sınırla.

Yalnızca JSON döndür:
{{
  "correct": true,
  "error_type": "none|calculation|concept|attention|prerequisite",
  "feedback": "kısa öğretmen geri bildirimi",
  "hint": "cevabı ele vermeyen tek kısa ipucu veya boş metin",
  "next_question": "öğrencinin şimdi cevaplayacağı tek soru",
  "mastery_score": 42,
  "status": "learning|mastered"
}}
""".strip()

    result = _call_openai(
        instructions=instructions,
        content=[{"type": "input_text", "text": f"Öğrencinin cevabı: {body.student_answer}"}],
        max_output_tokens=1000,
    )

    score = _clamp_score(result.get("mastery_score"), lesson.mastery_score)
    status = "mastered" if str(result.get("status", "learning")) == "mastered" and score >= 90 and lesson.attempt_count >= 2 else "learning"
    next_question = str(result.get("next_question") or "").strip()
    if status == "learning" and not next_question:
        raise HTTPException(status_code=502, detail="Yeni çalışma sorusu üretilemedi.")

    return {
        "ok": True,
        "correct": bool(result.get("correct")),
        "error_type": str(result.get("error_type") or "none"),
        "feedback": str(result.get("feedback") or "").strip(),
        "hint": str(result.get("hint") or "").strip(),
        "next_question": next_question,
        "mastery_score": score,
        "status": status,
    }
