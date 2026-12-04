# فحص v0.12: النافذة تظهر بعد أول ردّ، وتسجّل السهولة والأوقات، و«لاحقاً» يعيد البطاقة نابضة.
# التشغيل: LLM_MOCK=1 والخادم على 8770 ثم: python tests/rate_popup_check.py
import json, sys
from playwright.sync_api import sync_playwright
sys.stdout.reconfigure(encoding="utf-8")
ok = lambda c, m: print(("✓" if c else "✗"), m)
with sync_playwright() as p:
    br = p.chromium.launch(executable_path=r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe")
    for w, h in [(1440, 860), (390, 844)]:
        pg = br.new_page(viewport={"width": w, "height": h}); errs = []; sent = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", lambda r: sent.append(r.post_data) if r.url.endswith("/api/feedback") else None)
        pg.goto("http://127.0.0.1:8770/")
        pg.evaluate("localStorage.clear();localStorage.setItem('maqil.ui','ar');localStorage.setItem('maqil.share','0');localStorage.setItem('maqil.tour','done')")
        pg.reload(); pg.wait_for_timeout(1200)
        pg.fill("#text", "خدمة توصيل غداء بيتي للطلاب في السكن الجامعي بالدراجة")
        pg.click("#run"); pg.wait_for_selector("#fbCard", timeout=30000)
        pg.fill("#say", "الطلاب يدفعون لأن الأكل البيتي أرخص من المطاعم"); pg.click("#send")
        pg.wait_for_function("document.querySelectorAll('#chat .msg.ai').length>=1", timeout=30000)
        ok(not pg.evaluate("document.querySelector('#rateDlg').open"), f"[{w}] النافذة لا تقفز فوراً")
        pg.wait_for_timeout(10000)
        ok(pg.evaluate("document.querySelector('#rateDlg').open"), f"[{w}] النافذة تظهر بعد القراءة")
        ok(pg.evaluate("!!document.querySelector('#rateDlg #fbCard')"), f"[{w}] البطاقة داخل النافذة")
        pg.screenshot(path=f"tests/rate_popup_{w}.png")
        if w == 390:
            pg.click("#rateLater"); pg.wait_for_timeout(500)
            ok(not pg.evaluate("document.querySelector('#rateDlg').open"), "[390] «لاحقاً» يغلق")
            ok(pg.evaluate("document.querySelector('#fbCard').classList.contains('pulse') && !document.querySelector('#rateDlg #fbCard')"), "[390] البطاقة عادت لمكانها وتنبض")
        else:
            pg.click("#stars .star[data-v='4']"); pg.click("#ease button[data-v='5']")
            pg.fill("#fbBad", "لم أعرف أين أكتب الرد"); pg.click("#fbSend"); pg.wait_for_timeout(2500)
            body = json.loads(sent[-1]) if sent else {}
            m = body.get("meta", {})
            ok(body.get("ease") == 5 and body.get("rating") == 4, "[1440] السهولة والنجوم تُرسل")
            ok(all(isinstance(m.get(k), int) for k in ("sec_to_plan", "sec_to_reply", "sec_total")) and m.get("turns") == 1 and m.get("from_popup") is True, f"[1440] الأوقات تُسجَّل {m}")
            ok(not pg.evaluate("document.querySelector('#rateDlg').open"), "[1440] النافذة تُغلق بعد الإرسال")
        ok(not errs, f"[{w}] بلا أخطاء صفحة {errs[:2]}")
    br.close()
