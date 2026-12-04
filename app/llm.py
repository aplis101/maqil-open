"""عميل نموذج لغوي موحّد (OpenAI-compatible).

المفتاح يأتي من المستخدم نفسه (إعدادات الواجهة ← ترويسات الطلب، ولا يُخزَّن على الخادم)،
وإلا من ملف .env للتشغيل المحلي. المزوّدات محصورة في قائمة معروفة (حماية من توجيه الخادم لعناوين داخلية).
"""
from __future__ import annotations

import json
import os
import random
import re

import httpx

PROVIDERS = {
    "openrouter": "https://openrouter.ai/api/v1",
    "groq": "https://api.groq.com/openai/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "openai": "https://api.openai.com/v1",
    "deepseek": "https://api.deepseek.com/v1",
}
TIMEOUT = float(os.getenv("LLM_TIMEOUT", "120"))


class LLMError(RuntimeError):
    pass


def resolve(cfg: dict | None) -> tuple[str, str, str]:
    """(base_url, key, model) من إعدادات المستخدم أولاً ثم .env."""
    cfg = cfg or {}
    provider = cfg.get("provider") or os.getenv("LLM_PROVIDER", "openrouter")
    if provider == "custom":
        if os.getenv("ALLOW_CUSTOM_BASE") != "1":
            raise LLMError("المزوّد المخصّص غير مفعّل على هذا الخادم.")
        base = cfg.get("base") or ""
    else:
        base = PROVIDERS.get(provider) or os.getenv("LLM_BASE_URL") or PROVIDERS["openrouter"]
    key = cfg.get("key") or os.getenv("LLM_API_KEY") or ""
    model = cfg.get("model") or os.getenv("LLM_MODEL") or "google/gemma-4-31b-it:free"
    if not key:
        raise LLMError("لا يوجد مفتاح. افتح ⚙️ الإعدادات وضع مفتاحك (الطريقة مشروحة هناك).")
    return base.rstrip("/"), key, model


def _extract_json(text: str) -> dict:
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("no json object")
    return json.loads(text[start:end + 1])


def _mock(user: str) -> dict:
    """وضع تجريبي بلا مفتاح (LLM_MOCK=1): يختبر المسار والواجهة فقط، والنص ليس تحليلاً حقيقياً."""
    if '"suggestions"' in user:
        return {"reply": "[تجريبي] حجة مقبولة جزئياً.", "verdict": "اقتنعت جزئياً",
                "refined_idea": "[تجريبي] الفكرة بعد النقاش.", "changes": ["أُضيف العميل الأول"],
                "scores": {}, "score_reasons": {}, "suggestions": ["رد ١", "رد ٢", "رد ٣"]}
    if '"next_step"' in user:
        return {"progress": "تجريبي", "honest_note": "…", "next_step": "…", "encouragement": "…"}
    if '"first_step_today"' not in user:
        return {"title": "[تجريبي] فكرتك", "refined_idea": "[تجريبي] الفكرة موضّحة.", "one_liner": "هذا مخرج تجريبي بلا نموذج حقيقي.",
                "problem": {"what": "…", "who": "…", "when": "…"}, "customer": "…", "who_pays": "…",
                "assumptions": ["الناس مستعدون للدفع"], "scores": {"problem_clarity": 4, "customer_clarity": 2,
                "willingness_to_pay": 2, "low_cost_start": 4, "difference": 3},
                "score_notes": {}, "strongest_point": "…", "devils_advocate": ["اعتراض تجريبي"],
                "risks": [{"risk": "خطر تجريبي", "probability": 3, "impact": 4, "mitigation": "…"}],
                "missing_questions": ["من أول ١٠ عملاء بالاسم؟"]}
    return {"smallest_version": "…", "cost_estimate": "تقدير يحتاج تحقق", "no_funding_path": ["…"],
            "week_plan": [{"day": "اليوم ١", "task": "…"}], "first_step_today": "اسأل ٣ أشخاص",
            "ask_three_people": ["…"], "close_variants": [{"name": "…", "change": "…", "why": "…"}],
            "motivation": "…"}


def _candidates(cfg: dict | None) -> tuple[str, list[str], list[str]]:
    """(base, مفاتيح، نماذج). مفتاح المستخدم إن وُجد؛ وإلا مجموعة مفاتيح الخادم المخفية
    (LLM_API_KEYS مفصولة بفواصل) تتبدّل، مع نماذج احتياط (LLM_FALLBACK_MODELS) عند الزحام."""
    base, key, model = resolve(cfg)
    cfg = cfg or {}
    if cfg.get("key"):
        keys = [key]
    else:
        keys = [k.strip() for k in os.getenv("LLM_API_KEYS", "").split(",") if k.strip()] or [key]
        random.shuffle(keys)  # توزيع الحمل على المفاتيح
    models = [model] + [m.strip() for m in os.getenv("LLM_FALLBACK_MODELS", "").split(",")
                        if m.strip() and m.strip() != model and not cfg.get("model")]
    return base, keys, models


def chat_json(system: str, user: str, cfg: dict | None = None, retries: int = 2) -> dict:
    """يرسل ويطلب JSON، ويعيد المحاولة إن خرج النموذج عن الشكل (جزء من الـHarness).
    زحام النموذج (5xx/مهلة) ← النموذج التالي فوراً؛ حدّ المفتاح (429) أو مفتاح معطوب ← المفتاح التالي."""
    if os.getenv("LLM_MOCK") == "1":
        return _mock(user)
    base, keys, models = _candidates(cfg)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    last, bad_json, ki = None, 0, 0
    for model in models:
        while ki < len(keys):
            key = keys[ki]
            try:
                r = httpx.post(f"{base}/chat/completions",
                               headers={"Authorization": f"Bearer {key}", "X-Title": "Maqil"},
                               json={"model": model, "messages": messages, "temperature": 0.4},
                               timeout=TIMEOUT)
            except httpx.HTTPError as e:
                last = f"اتصال: {e.__class__.__name__}"
                break  # النموذج بطيء/معلّق ← النموذج التالي
            if r.status_code in (401, 403):
                if len(keys) == 1:
                    raise LLMError("المفتاح غير صحيح أو منتهي. راجعه في ⚙️ الإعدادات.")
                last, ki = "مفتاح غير صالح", ki + 1
                continue
            if r.status_code == 429:
                last, ki = "HTTP 429", ki + 1
                continue
            if r.status_code != 200:
                last = f"HTTP {r.status_code}"
                break  # زحام أو نموذج غير متاح ← النموذج التالي
            content = r.json()["choices"][0]["message"]["content"] or ""
            try:
                return _extract_json(content)
            except (ValueError, json.JSONDecodeError):
                bad_json += 1
                if bad_json > retries:
                    raise LLMError("فشل النموذج: invalid json")
                messages += [{"role": "assistant", "content": content},
                             {"role": "user", "content": "المخرج ليس JSON صالحاً. أعد نفس الجواب JSON صالحاً فقط."}]
                last = "invalid json"
        else:
            ki = 0  # انتهت المفاتيح لهذا النموذج (كلها 429) ← النموذج التالي بالمفاتيح من جديد
            continue
    if last == "HTTP 429":
        raise LLMError("الخدمة مزدحمة الآن (الحد المجاني). انتظر دقيقة وأعد المحاولة.")
    raise LLMError(f"الخدمة مزدحمة الآن، أعد المحاولة بعد قليل. ({last})")


def chat_json_stream(system: str, user: str, cfg: dict | None = None, fast: bool = False):
    """بثّ لحظي (v0.4): يمرّر أجزاء النص كما يولّدها النموذج من سيرفره مباشرة (stream=true)،
    ثم يعيد JSON النهائي محقَّقاً. مولّد: ("delta", نص) … ثم ("done", dict).
    فشل قبل أول جزء ← المفتاح/النموذج التالي؛ JSON غير صالح ← chat_json العادي (إعادة محاولة)."""
    if os.getenv("LLM_MOCK") == "1":
        txt = json.dumps(_mock(user), ensure_ascii=False)
        for i in range(0, len(txt), 40):
            yield "delta", txt[i:i + 40]
        yield "done", _mock(user)
        return
    base, keys, models = _candidates(cfg)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    last = None
    for model in models:
        for key in keys:
            buf, started, next_model = [], False, False
            try:
                with httpx.stream("POST", f"{base}/chat/completions",
                                  headers={"Authorization": f"Bearer {key}", "X-Title": "Maqil"},
                                  json={"model": model, "messages": messages, "temperature": 0.4, "stream": True,
                                        # v0.10: تفكير أدنى للحوار والخطة ← أول كلمة ~1.4ث بدل ~4.8ث (مقيس)
                                        **({"reasoning_effort": "minimal"} if fast and model.startswith("gemini-3-") else {})},
                                  timeout=TIMEOUT) as r:
                    if r.status_code in (401, 403, 429):
                        last = f"HTTP {r.status_code}"
                        continue  # المفتاح التالي
                    if r.status_code != 200:
                        last, next_model = f"HTTP {r.status_code}", True
                    else:
                        for line in r.iter_lines():
                            if not line.startswith("data:"):
                                continue
                            data = line[5:].strip()
                            if data == "[DONE]":
                                break
                            try:
                                piece = json.loads(data)["choices"][0].get("delta", {}).get("content") or ""
                            except (ValueError, KeyError, IndexError, TypeError):
                                continue
                            if piece:
                                started = True
                                buf.append(piece)
                                yield "delta", piece
            except httpx.HTTPError as e:
                last = f"اتصال: {e.__class__.__name__}"
                next_model = not started
            if started:
                try:
                    yield "done", _extract_json("".join(buf))
                except (ValueError, json.JSONDecodeError):
                    yield "done", chat_json(system, user, cfg)  # الحارس: إعادة بطلب JSON صالح
                return
            if next_model:
                break
    if last == "HTTP 429":
        raise LLMError("الخدمة مزدحمة الآن (الحد المجاني). انتظر دقيقة وأعد المحاولة.")
    raise LLMError(f"الخدمة مزدحمة الآن، أعد المحاولة بعد قليل. ({last})")
