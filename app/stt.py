"""تحويل الصوت إلى نص — وضعان في تطبيق واحد:
- cloud (الافتراضي): عبر الإنترنت (Groq Whisper مجاناً، أو OpenAI)؛ يعمل لأي جوال أو جهاز ضعيف.
- local: على جهاز الخادم بـfaster-whisper (كرت الشاشة إن وُجد)؛ لمن يريد ألا يخرج صوته.
"""
from __future__ import annotations

import glob
import os
import site

import httpx

from .llm import LLMError

CLOUD = {
    "groq": ("https://api.groq.com/openai/v1", "whisper-large-v3-turbo"),
    "openai": ("https://api.openai.com/v1", "whisper-1"),
}
_model = None


def _add_cuda_dlls() -> None:
    try:
        for p in glob.glob(site.getusersitepackages() + "/nvidia/*/bin"):
            p = os.path.abspath(p)
            os.add_dll_directory(p)
            os.environ["PATH"] = p + os.pathsep + os.environ["PATH"]
    except Exception:
        pass


def _local(path: str) -> str:
    global _model
    if os.getenv("DISABLE_LOCAL_STT") == "1":
        raise LLMError("التحويل على الجهاز غير متاح في هذا الخادم. اختر «عبر الإنترنت».")
    if _model is None:
        _add_cuda_dlls()
        from faster_whisper import WhisperModel
        try:
            _model = WhisperModel(os.getenv("WHISPER_MODEL", "large-v3"), device="cuda", compute_type="float16")
        except Exception:
            _model = WhisperModel(os.getenv("WHISPER_CPU_MODEL", "small"), device="cpu", compute_type="int8")
    segments, _ = _model.transcribe(path, language="ar", vad_filter=True, beam_size=5)
    return " ".join(s.text.strip() for s in segments).strip()


def _cloud(path: str, cfg: dict) -> str:
    provider = cfg.get("stt_provider") or "groq"
    base, model = CLOUD.get(provider, CLOUD["groq"])
    key = cfg.get("stt_key") or (cfg.get("key") if cfg.get("provider") == provider else None) \
        or os.getenv("STT_API_KEY")
    if not key:
        raise LLMError("التحويل عبر الإنترنت يحتاج مفتاح Groq (مجاني). ضعه في ⚙️ الإعدادات.")
    with open(path, "rb") as f:
        r = httpx.post(f"{base}/audio/transcriptions", headers={"Authorization": f"Bearer {key}"},
                       files={"file": (os.path.basename(path), f)},
                       data={"model": model, "language": "ar"}, timeout=120)
    if r.status_code == 401:
        raise LLMError("مفتاح التحويل غير صحيح. راجعه في ⚙️ الإعدادات.")
    if r.status_code != 200:
        raise LLMError(f"تعذّر التحويل: HTTP {r.status_code}")
    return (r.json().get("text") or "").strip()


def _gemini(path: str, cfg: dict, lang_hint: str = "") -> str:
    """v0.10: تفريغ عبر Gemini بمجموعة مفاتيح الخادم نفسها (تتبدّل عند الحدّ) — لا يحتاج مفتاح Groq.
    المتصفح يرسل WAV، وGemini يقبل الصوت عبر الواجهة المتوافقة مع OpenAI (input_audio)."""
    import base64
    import random

    from .llm import PROVIDERS
    keys = [k.strip() for k in os.getenv("LLM_API_KEYS", "").split(",") if k.strip()] or \
           [os.getenv("LLM_API_KEY", "")]
    keys = [k for k in keys if k]
    if not keys:
        raise LLMError("لا يوجد مفتاح للتفريغ على الخادم.")
    random.shuffle(keys)
    data = base64.b64encode(open(path, "rb").read()).decode()
    fmt = "wav" if path.endswith(".wav") else "mp3"
    hint = {"en": "The speaker uses English."}.get(lang_hint, "المتكلم يستعمل العربية، وقد يتكلم بلهجته.")
    prompt = (f"{hint} اكتب ما قيل حرفياً بلغته ولهجته كما نُطق، بلا ترجمة ولا تلخيص ولا شرح ولا علامات اقتباس. "
              "إن لم يكن هناك كلام مفهوم فأعد نصاً فارغاً.")
    models = [m.strip() for m in (os.getenv("STT_GEMINI_MODELS") or "gemini-3-flash-preview,gemini-3.5-flash-lite").split(",") if m.strip()]
    last = ""
    for model in models:
        for key in keys:
            body = {"model": model, "messages": [{"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "input_audio", "input_audio": {"data": data, "format": fmt}}]}]}
            if model.startswith("gemini-3-"):
                body["reasoning_effort"] = "minimal"
            r = httpx.post(f"{PROVIDERS['gemini']}/chat/completions", headers={"Authorization": f"Bearer {key}"},
                           json=body, timeout=90)
            if r.status_code == 200:
                return (r.json()["choices"][0]["message"].get("content") or "").strip()
            last = f"HTTP {r.status_code}"
            if r.status_code not in (401, 403, 429):
                break  # النموذج غير متاح ← التالي
    raise LLMError(f"تعذّر تحويل الصوت الآن، أعد المحاولة. ({last})")


def transcribe(path: str, cfg: dict | None = None, lang_hint: str = "") -> str:
    cfg = cfg or {}
    mode = cfg.get("stt_mode") or os.getenv("STT_MODE", "cloud")
    if mode == "local" and os.getenv("DISABLE_LOCAL_STT") != "1":
        return _local(path)
    if cfg.get("stt_key") or os.getenv("STT_API_KEY"):
        return _cloud(path, cfg)  # Groq إن وُجد مفتاحه
    return _gemini(path, cfg, lang_hint)
