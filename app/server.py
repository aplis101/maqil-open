"""خادم «مقيل»: بلا حالة (stateless).

مكتبة الأفكار تُحفظ في متصفح كل مستخدم (خصوصية + يعمل على Vercel بلا قاعدة بيانات)،
والمفتاح يأتي من إعدادات المستخدم في ترويسات الطلب ولا يُخزَّن هنا.
"""
from __future__ import annotations

import json
import os
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_env() -> None:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.split(" #")[0].strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


_load_env()

from fastapi import FastAPI, File, HTTPException, Request, UploadFile  # noqa: E402
from fastapi.responses import FileResponse, StreamingResponse  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from . import harness, stt, telemetry  # noqa: E402
from .llm import LLMError  # noqa: E402

STATIC = Path(__file__).parent / "static"
ON_VERCEL = bool(os.getenv("VERCEL"))
if ON_VERCEL:
    os.environ.setdefault("DISABLE_LOCAL_STT", "1")  # لا كرت شاشة في الخادم العام

app = FastAPI(title="Maqil")
from fastapi.staticfiles import StaticFiles  # noqa: E402
app.mount("/static", StaticFiles(directory=STATIC), name="static")  # الشعار وأيقونة الموقع

HDR = {"provider": "x-llm-provider", "key": "x-llm-key", "model": "x-llm-model", "base": "x-llm-base",
       "stt_mode": "x-stt-mode", "stt_provider": "x-stt-provider", "stt_key": "x-stt-key"}


def _cfg(request: Request) -> dict:
    """إعدادات المستخدم من ترويسات الطلب — لا تُحفظ على الخادم ولا تُسجَّل."""
    return {k: request.headers.get(h, "").strip() for k, h in HDR.items() if request.headers.get(h)}


class RunReq(BaseModel):
    text: str
    dialect: str = "yemeni"
    share: bool = True


class FeedbackReq(BaseModel):
    idea_id: str = ""
    rating: int = 0
    liked: str = ""
    disliked: str = ""
    title: str = ""
    ease: int = 0
    meta: dict = {}


def _person(request: Request) -> str:
    # على Vercel: x-real-ip / x-vercel-forwarded-for يضعهما الخادم ولا يستطيع المتصفح تزويرهما
    ip = (request.headers.get("x-real-ip") or request.headers.get("x-vercel-forwarded-for")
          or request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
    return telemetry.who(request.headers.get("x-client-id", ""), ip)


def _limit(kind: str, person: str) -> int:
    rest = telemetry.take(kind, person)
    if rest < 0:
        what = "أفكار" if kind == "run" else "جولات نقاش"
        if telemetry.left(kind, person) > 0:  # الحد المشترك (العنوان أو السقف العام) لا حدّه هو
            raise HTTPException(429, "مقيل وصل حدّه اليومي من هذه الشبكة أو للجميع. يتجدّد غداً — شكراً لصبرك 🌿")
        raise HTTPException(429, f"وصلت حدّك اليومي ({telemetry.LIMITS[kind]} {what}). يتجدّد غداً — شكراً لتجربتك 🌿")
    return rest


class DebateReq(BaseModel):
    idea: dict
    history: list = []
    message: str
    dialect: str = "yemeni"
    share: bool = True
    think: bool = False


class CheckinReq(BaseModel):
    idea: dict
    text: str


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/transcribe")
async def transcribe(request: Request, audio: UploadFile = File(...)):
    suffix = Path(audio.filename or "a.webm").suffix or ".webm"
    raw = await audio.read()
    if len(raw) > 8_000_000:  # نحو ٤ دقائق WAV مضغوط الجودة — يكفي لفكرة
        raise HTTPException(413, "التسجيل طويل جداً؛ قسّمه إلى أجزاء أقصر.")
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
        f.write(raw)
        tmp = f.name
    try:
        return {"text": stt.transcribe(tmp, _cfg(request), request.headers.get("x-lang", ""))}
    except LLMError as e:
        raise HTTPException(502, str(e))
    finally:
        os.unlink(tmp)


@app.post("/api/run")
def run(req: RunReq, request: Request):
    text = req.text.strip()
    if len(text) < 15:
        raise HTTPException(400, "الفكرة قصيرة جداً، احكِ أكثر قليلاً.")
    if len(text) > 6000:
        raise HTTPException(400, "الفكرة طويلة جداً؛ لخّصها في ٦٠٠٠ حرف.")
    person = _person(request)
    rest = _limit("run", person)
    try:
        cfg = _cfg(request)
        analysis = harness.analyze(text, req.dialect, cfg)
        plan = harness.plan(text, analysis, req.dialect, cfg)
    except LLMError as e:
        telemetry.refund("run", person)
        raise HTTPException(502, str(e))
    idea_id = uuid.uuid4().hex[:10]
    if req.share:
        telemetry.log("idea", person, {"id": idea_id, "dialect": req.dialect, "text": text,
                                       "title": analysis.get("title"), "total": analysis.get("total"),
                                       "scores": analysis.get("scores"), "refined": analysis.get("refined_idea"),
                                       "devils_advocate": analysis.get("devils_advocate"),
                                       "first_step": plan.get("first_step_today")})
    return {"id": idea_id, "created": time.strftime("%Y-%m-%d %H:%M"),
            "dialect": req.dialect, "text": text, "analysis": analysis, "plan": plan, "checkins": [],
            "quota": {"ideas": rest, "turns": telemetry.left("debate", person)}}


@app.post("/api/debate")
def debate(req: DebateReq, request: Request):
    msg = req.message.strip()
    if not msg:
        raise HTTPException(400, "اكتب ردّك أولاً.")
    person = _person(request)
    rest = _limit("debate", person)
    try:
        res = harness.debate(req.idea, req.history, msg, req.dialect, _cfg(request))
    except LLMError as e:
        telemetry.refund("debate", person)
        raise HTTPException(502, str(e))
    if req.share:
        telemetry.log("debate", person, {"id": req.idea.get("id", ""), "message": msg, "reply": res.get("reply"),
                                         "verdict": res.get("verdict"), "total": res.get("total"),
                                         "changes": res.get("changes"), "refined": res.get("refined_idea")})
    return {"at": time.strftime("%Y-%m-%d %H:%M"), **res,
            "quota": {"ideas": telemetry.left("run", person), "turns": rest}}


def _sse(obj: dict) -> str:
    return "data: " + json.dumps(obj, ensure_ascii=False) + "\n\n"


@app.post("/api/run_stream")
def run_stream(req: RunReq, request: Request):
    """v0.4: نفس /api/run لكن الردّ يُبثّ كلمةً كلمةً من سيرفر النموذج مباشرة (Server-Sent Events)."""
    text = req.text.strip()
    if len(text) < 15:
        raise HTTPException(400, "الفكرة قصيرة جداً، احكِ أكثر قليلاً.")
    if len(text) > 6000:
        raise HTTPException(400, "الفكرة طويلة جداً؛ لخّصها في ٦٠٠٠ حرف.")
    person = _person(request)
    rest = _limit("run", person)
    cfg = _cfg(request)

    def gen():
        analysis = plan = None
        try:
            for kind, stage, val in harness.run_stream(text, req.dialect, cfg):
                if kind == "delta":
                    yield _sse({"t": "delta", "stage": stage, "d": val})
                elif kind == "analysis":
                    analysis = val
                    yield _sse({"t": "analysis", "analysis": analysis})
                else:
                    plan = val
        except LLMError as e:
            telemetry.refund("run", person)
            yield _sse({"t": "error", "detail": str(e)})
            return
        idea_id = uuid.uuid4().hex[:10]
        if req.share:
            telemetry.log("idea", person, {"id": idea_id, "dialect": req.dialect, "text": text,
                                           "title": analysis.get("title"), "total": analysis.get("total"),
                                           "scores": analysis.get("scores"), "refined": analysis.get("refined_idea"),
                                           "devils_advocate": analysis.get("devils_advocate"),
                                           "first_step": plan.get("first_step_today")})
        yield _sse({"t": "done", "result": {
            "id": idea_id, "created": time.strftime("%Y-%m-%d %H:%M"), "dialect": req.dialect, "text": text,
            "analysis": analysis, "plan": plan, "checkins": [],
            "quota": {"ideas": rest, "turns": telemetry.left("debate", person)}}})

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/debate_stream")
def debate_stream(req: DebateReq, request: Request):
    msg = req.message.strip()
    if not msg:
        raise HTTPException(400, "اكتب ردّك أولاً.")
    person = _person(request)
    rest = _limit("debate", person)
    cfg = _cfg(request)

    def gen():
        res = None
        try:
            for kind, val in harness.debate_stream(req.idea, req.history, msg, req.dialect, cfg, think=req.think):
                if kind == "delta":
                    yield _sse({"t": "delta", "d": val})
                else:
                    res = val
        except LLMError as e:
            telemetry.refund("debate", person)
            yield _sse({"t": "error", "detail": str(e)})
            return
        if req.share:
            telemetry.log("debate", person, {"id": req.idea.get("id", ""), "message": msg, "reply": res.get("reply"),
                                             "verdict": res.get("verdict"), "total": res.get("total"),
                                             "changes": res.get("changes"), "refined": res.get("refined_idea")})
        yield _sse({"t": "done", "result": {"at": time.strftime("%Y-%m-%d %H:%M"), **res,
                                            "quota": {"ideas": telemetry.left("run", person), "turns": rest}}})

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


META_KEYS = {"sec_to_plan", "sec_to_reply", "sec_total", "sec_since_open", "turns", "device", "ui", "from_popup"}


@app.post("/api/feedback")
def feedback(req: FeedbackReq, request: Request):
    rating = max(0, min(5, int(req.rating or 0)))
    ease = max(0, min(5, int(req.ease or 0)))
    meta = {k: v for k, v in (req.meta or {}).items()  # قيم صغيرة معروفة فقط: الأوقات والجهاز
            if k in META_KEYS and (v is None or isinstance(v, (int, float, bool)) or (isinstance(v, str) and len(v) <= 12))}
    if not rating and not ease and not (req.liked.strip() or req.disliked.strip()):
        raise HTTPException(400, "اختر تقييماً أو اكتب ملاحظة.")
    telemetry.log("feedback", _person(request), {"id": req.idea_id[:20], "title": req.title[:200], "rating": rating,
                                                  "ease": ease,
                                                  "liked": req.liked[:2000], "disliked": req.disliked[:2000], **meta})
    return {"ok": True}


@app.post("/api/checkin")
def checkin(req: CheckinReq, request: Request):
    try:
        res = harness.checkin(req.idea, req.text, req.idea.get("dialect", "yemeni"), _cfg(request))
    except LLMError as e:
        raise HTTPException(502, str(e))
    return {"at": time.strftime("%Y-%m-%d %H:%M"), "text": req.text, "reply": res}


@app.post("/mcp")
async def mcp_endpoint(request: Request):
    """باب MCP (Streamable HTTP، ردّ JSON مباشر، بلا جلسات)."""
    from fastapi.responses import JSONResponse, Response

    from . import mcp
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}, 400)
    if isinstance(body, list):
        out = [r for r in (mcp.handle(m) for m in body) if r]
        return JSONResponse(out) if out else Response(status_code=202)
    res = mcp.handle(body)
    return JSONResponse(res) if res else Response(status_code=202)


@app.get("/mcp")
def mcp_get():
    from fastapi.responses import Response
    return Response(status_code=405, headers={"Allow": "POST"})


@app.get("/api/meta")
def meta():
    return {"scores": harness.SCORE_LABELS, "rubric": harness.SCORE_RUBRIC, "dialects": list(harness.DIALECTS),
            "version": "v0.10.2",
            "server_key": bool(os.getenv("LLM_API_KEY") or os.getenv("LLM_API_KEYS")), "local_stt": os.getenv("DISABLE_LOCAL_STT") != "1",
            "mock": os.getenv("LLM_MOCK") == "1"}


@app.get("/api/quota")
def quota(request: Request):
    p = _person(request)
    return {"ideas": telemetry.left("run", p), "turns": telemetry.left("debate", p),
            "limits": {"ideas": telemetry.LIMITS["run"], "turns": telemetry.LIMITS["debate"]}}
