"""باب MCP لـ«مقيل»: يضيفه المستخدم في Claude أو ChatGPT، فيعمل الـHarness باشتراكه هو.

الخادم لا يستدعي أي نموذج هنا: نموذج المستخدم (Claude/ChatGPT) يفكّر، وخادمنا يفرض المسار والقواعد
ويتحقّق من المخرجات (درجات في المدى، ترتيب المخاطر، المجموع) ويصنع بطاقة الفكرة ورمز الاستيراد للموقع.
بروتوكول MCP عبر HTTP (JSON-RPC، ردّ JSON مباشر، بلا حالة) — يعمل على Vercel.
"""
from __future__ import annotations

import base64
import json
import time
import uuid

from . import harness

PROTOCOL = "2025-06-18"
SITE = "https://maqil.vercel.app"

INSTRUCTIONS = (
    "«مقيل» مستشار أفكار عربي ناقد لا مجامل. عندما يشارك المستخدم فكرة مشروع أو يطلب نقدها أو خطة لها، "
    "استعمل الأدوات بالترتيب: maqil_start ← maqil_score ← maqil_card. وللمتابعة الأسبوعية: maqil_checkin. "
    "لا تتجاوز المراحل ولا تمدح بلا دليل، ولا تخترع أرقاماً."
)

IDEA_PROP = {"type": "string", "description": "نص الفكرة كما قالها المستخدم"}
DIALECT_PROP = {"type": "string", "enum": list(harness.DIALECTS), "default": "yemeni",
                "description": "لهجة الردّ: yemeni, gulf, egyptian, levantine, msa"}

TOOLS = [
    {"name": "maqil_start",
     "description": "المرحلة ١: ابدأ نقد فكرة مشروع. يعيد قواعد مقيل وشكل التحليل المطلوب.",
     "inputSchema": {"type": "object", "properties": {"idea_text": IDEA_PROP, "dialect": DIALECT_PROP},
                     "required": ["idea_text"]}},
    {"name": "maqil_score",
     "description": "المرحلة ٢: أرسل التحليل (JSON بالشكل المطلوب في maqil_start). يتحقق منه ويحسب الدرجات والمخاطر ويعيد شكل الخطة.",
     "inputSchema": {"type": "object", "properties": {"analysis": {"type": "object"}}, "required": ["analysis"]}},
    {"name": "maqil_card",
     "description": "المرحلة ٣: أرسل الفكرة والتحليل المتحقَّق منه والخطة. يعيد بطاقة الفكرة ورمز استيرادها إلى موقع مقيل.",
     "inputSchema": {"type": "object", "properties": {"idea_text": IDEA_PROP, "dialect": DIALECT_PROP,
                     "analysis": {"type": "object"}, "plan": {"type": "object"}},
                     "required": ["idea_text", "analysis", "plan"]}},
    {"name": "maqil_checkin",
     "description": "متابعة أسبوعية لفكرة سابقة: أرسل رمز الاستيراد (أو JSON الفكرة) وما فعله المستخدم.",
     "inputSchema": {"type": "object", "properties": {"idea": {"type": "string", "description": "رمز الاستيراد أو JSON الفكرة"},
                     "update_text": {"type": "string"}}, "required": ["idea", "update_text"]}},
]


def _text(t: str) -> dict:
    return {"content": [{"type": "text", "text": t}]}


def _code(idea: dict) -> str:
    return "MAQIL1:" + base64.urlsafe_b64encode(json.dumps(idea, ensure_ascii=False).encode()).decode()


def decode_code(code: str) -> dict:
    code = code.strip()
    if code.startswith("MAQIL1:"):
        return json.loads(base64.urlsafe_b64decode(code[7:].encode()).decode())
    return json.loads(code)


def _card(idea: dict) -> str:
    a, p = idea["analysis"], idea["plan"]
    lines = [f"## {a.get('title', 'فكرتك')} — {a['total']}%", a.get("one_liner", ""), "", "**الدرجات:**"]
    lines += [f"- {harness.SCORE_LABELS[k]}: {v}/5 — {(a.get('score_notes') or {}).get(k, '')}" for k, v in a["scores"].items()]
    lines += ["", "**😈 محامي الشيطان:**"] + [f"- {x}" for x in a.get("devils_advocate", [])]
    lines += ["", "**المخاطر (الاحتمالية × الأثر):**"] + [f"- {r.get('risk')} ({r['score']}) — {r.get('mitigation', '')}" for r in a["risks"]]
    lines += ["", f"**✅ خطوتك اليوم:** {p.get('first_step_today', '')}", f"**أصغر نسخة:** {p.get('smallest_version', '')}"]
    lines += ["**طريق بلا تمويل:**"] + [f"- {x}" for x in p.get("no_funding_path", [])]
    return "\n".join(lines)


def call_tool(name: str, args: dict) -> dict:
    if name == "maqil_start":
        d = args.get("dialect") or "yemeni"
        return _text(f"{harness.CORE_RULES}\n\n{harness._style(d)}\n"
                     "حلّل الفكرة التالية وانقدها بصدق (الدرجات ١–٥، ٣ = متوسط، ٥ فقط بدليل؛ المخاطر: الاحتمالية والأثر ١–٥).\n"
                     f"أنتج JSON بهذا الشكل بالضبط ثم استدعِ maqil_score به (لا تعرضه للمستخدم بعد):\n{harness.ANALYZE_SCHEMA}\n"
                     f"<idea>\n{args.get('idea_text', '')}\n</idea>")
    if name == "maqil_score":
        a = harness._clean_analysis(dict(args.get("analysis") or {}))
        return _text("التحليل بعد التحقق (استعمله كما هو):\n" + json.dumps(a, ensure_ascii=False) +
                     "\n\nالآن ابنِ خطة واقعية لشخص بلا تمويل تقريباً؛ «close_variants» ثلاثة تعديلات قريبة من فكرته لا أفكار جديدة.\n"
                     f"أنتج JSON بهذا الشكل ثم استدعِ maqil_card بالفكرة والتحليل المتحقَّق والخطة:\n{harness.PLAN_SCHEMA}")
    if name == "maqil_card":
        a = harness._clean_analysis(dict(args.get("analysis") or {}))
        idea = {"id": uuid.uuid4().hex[:10], "created": time.strftime("%Y-%m-%d %H:%M"),
                "dialect": args.get("dialect") or "yemeni", "text": args.get("idea_text", ""),
                "analysis": a, "plan": args.get("plan") or {}, "checkins": []}
        return _text(_card(idea) + "\n\n---\nاعرض البطاقة أعلاه للمستخدم كما هي، ثم أعطه **رمز الاستيراد** التالي في كتلة كود، "
                     f"وأخبره: «لحفظها في مكتبتك: افتح {SITE} ← مكتبة أفكاري ← استيراد ← الصق الرمز». "
                     "ولمتابعتها لاحقاً هنا يكفي أن يلصق الرمز ويقول ماذا فعل.\n\n" + _code(idea))
    if name == "maqil_checkin":
        try:
            idea = decode_code(args.get("idea", ""))
        except Exception:
            return _text("الرمز غير صالح. اطلب من المستخدم رمز الاستيراد كاملاً (يبدأ بـ MAQIL1:).")
        schema = '{"progress": "", "honest_note": "", "next_step": "", "encouragement": ""}'
        return _text(f"{harness.CORE_RULES}\n{harness._style(idea.get('dialect', 'yemeni'))}\n"
                     "متابعة أسبوعية. الخطة السابقة:\n" + json.dumps({"title": idea.get("analysis", {}).get("title"),
                                                                      "plan": idea.get("plan")}, ensure_ascii=False) +
                     f"\nماذا فعل:\n<idea>\n{args.get('update_text', '')}\n</idea>\n"
                     f"ردّ على المستخدم مباشرة بهذه العناصر (لا JSON): {schema} — بصدق ولطف، وخطوة واحدة تالية.")
    raise KeyError(name)


def handle(msg: dict) -> dict | None:
    """يعالج رسالة JSON-RPC واحدة. الإشعارات (بلا id) لا ردّ لها."""
    mid, method = msg.get("id"), msg.get("method")
    if mid is None:
        return None

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def err(code, text):
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": text}}

    if method == "initialize":
        return ok({"protocolVersion": msg.get("params", {}).get("protocolVersion", PROTOCOL),
                   "capabilities": {"tools": {}},
                   "serverInfo": {"name": "maqil", "title": "مقيل — دفتر التفكير", "version": "0.1.0"},
                   "instructions": INSTRUCTIONS})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        p = msg.get("params") or {}
        try:
            return ok(call_tool(p.get("name", ""), p.get("arguments") or {}))
        except KeyError:
            return err(-32602, f"أداة غير معروفة: {p.get('name')}")
        except Exception as e:  # خطأ في المدخلات يُعاد للنموذج ليصحّحه
            return ok({**_text(f"خطأ في المدخلات: {e}. صحّح الشكل وأعد المحاولة."), "isError": True})
    return err(-32601, f"Method not found: {method}")
