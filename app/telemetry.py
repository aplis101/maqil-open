"""سجل التجربة وحدود الاستخدام.

- السجل: يُرسل الفكرة والنقاش (بموافقة المستخدم، مفعّلة افتراضياً ويمكنه إيقافها) والتقييمات
  إلى نموذج Google مرتبط بجدول بيانات يراه الفريق. بلا قاعدة بيانات وبلا مفاتيح.
- الحدود: حدّ يومي لكل شخص (معرّف المتصفح + عنوان IP) حتى لا تنفد حصص المفاتيح المجانية.
  في الذاكرة فقط؛ على Vercel قد يُصفَّر عند تبدّل الخادم، فهو حدّ تقريبي للتجربة.
"""
from __future__ import annotations

import hashlib
import json
import os
import time

import httpx

FORM_ID = os.getenv("FORM_ID", "")
ENTRY_TYPE = os.getenv("FORM_ENTRY_TYPE", "993671961")
ENTRY_PAYLOAD = os.getenv("FORM_ENTRY_PAYLOAD", "792071793")

LIMITS = {"run": int(os.getenv("LIMIT_IDEAS", "8")), "debate": int(os.getenv("LIMIT_TURNS", "40"))}
# حدّ ثانٍ لكل عنوان IP (لا يتجاوزه مسح بيانات المتصفح؛ أوسع لأن طلاب السكن الواحد قد يتشاركون عنواناً)،
# وسقف يومي عام يحمي حصص المفاتيح المجانية من الاستنزاف.
IP_LIMITS = {"run": int(os.getenv("LIMIT_IP_IDEAS", "24")), "debate": int(os.getenv("LIMIT_IP_TURNS", "120"))}
ALL_LIMITS = {"run": int(os.getenv("LIMIT_ALL_IDEAS", "300")), "debate": int(os.getenv("LIMIT_ALL_TURNS", "1500"))}
_used: dict[str, int] = {}
_ipk: dict[str, str] = {}
_day = [time.strftime("%Y-%m-%d")]


def who(client_id: str, ip: str) -> str:
    """معرّف مجهول قصير (لا نحفظ IP ولا معرّف المتصفح كما هما)."""
    person = hashlib.sha256(f"{client_id}|{ip}".encode()).hexdigest()[:10]
    _ipk[person] = hashlib.sha256(f"ip|{ip}".encode()).hexdigest()[:10]
    return person


def _roll() -> None:
    today = time.strftime("%Y-%m-%d")
    if _day[0] != today:
        _day[0] = today
        _used.clear()
        _ipk.clear()


def _keys(kind: str, person: str) -> list[tuple[str, int]]:
    ks = [(f"{kind}:{person}", LIMITS[kind]), (f"{kind}:all", ALL_LIMITS[kind])]
    if person in _ipk:
        ks.append((f"{kind}:ip:{_ipk[person]}", IP_LIMITS[kind]))
    return ks


def left(kind: str, person: str) -> int:
    _roll()
    return max(0, LIMITS[kind] - _used.get(f"{kind}:{person}", 0))


def take(kind: str, person: str) -> int:
    """يحجز وحدة في كل الحدود معاً؛ يعيد الباقي للشخص، أو -1 إن انتهى أيّ حد."""
    _roll()
    ks = _keys(kind, person)
    if any(_used.get(k, 0) >= lim for k, lim in ks):
        return -1
    for k, _ in ks:
        _used[k] = _used.get(k, 0) + 1
    return LIMITS[kind] - _used[f"{kind}:{person}"]


def refund(kind: str, person: str) -> None:
    for k, _ in _keys(kind, person):
        if _used.get(k):
            _used[k] -= 1


def log(kind: str, person: str, data: dict) -> None:
    """يرسل صفاً إلى جدول البيانات؛ لا يُفشل الطلب أبداً إن تعذّر."""
    if not FORM_ID or os.getenv("LLM_MOCK") == "1":
        return
    payload = json.dumps({"at": time.strftime("%Y-%m-%d %H:%M:%S"), "who": person, **data}, ensure_ascii=False)
    try:
        httpx.post(f"https://docs.google.com/forms/d/e/{FORM_ID}/formResponse",
                   data={f"entry.{ENTRY_TYPE}": kind, f"entry.{ENTRY_PAYLOAD}": payload[:45000]}, timeout=6)
    except httpx.HTTPError:
        pass
