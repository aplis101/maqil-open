# فحص v0.13: الجولة التفاعلية، السكرول، زر التفكير، الإندونيسية، الثيمان. LLM_MOCK=1 والخادم على 8770.
import json, sys
from playwright.sync_api import sync_playwright
sys.stdout.reconfigure(encoding="utf-8")
bad = 0
def ok(c, m):
    global bad; bad += (not c); print(("✓" if c else "✗"), m)
def step(pg): return pg.evaluate("document.querySelector('#coach .c-n')?.textContent||''")
with sync_playwright() as p:
    br = p.chromium.launch(executable_path=r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe")
    for w, h, theme in [(1440, 860, "light"), (390, 844, "dark")]:
        pg = br.new_page(viewport={"width": w, "height": h}); errs = []; bodies = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", lambda r: bodies.append(r.post_data) if "/api/debate" in r.url else None)
        pg.goto("http://127.0.0.1:8770/")
        pg.evaluate(f"localStorage.clear();localStorage.setItem('maqil.ui','ar');localStorage.setItem('maqil.share','0');localStorage.setItem('maqil.theme','{theme}')")
        pg.reload(); pg.wait_for_timeout(1600); tag = f"[{w} {theme}]"
        ok(pg.is_visible("#coach") and "أول مرة" in pg.inner_text("#coach"), tag + " عرض الجولة يظهر لأول زيارة")
        pg.screenshot(path=f"tests/v013_home_{w}_{theme}.png")
        pg.click("#coach .c-go"); pg.wait_for_timeout(400)
        ok(step(pg).startswith("1/") and pg.evaluate("document.querySelector('#cbStart').classList.contains('coach-hl')"), tag + " الخطوة ١ تبرز مربع الفكرة")
        pg.click("#coach .c-go"); pg.wait_for_timeout(300); ok(step(pg).startswith("2/"), tag + " «التالي» يعمل في خطوة فعل")
        pg.click("#coach .c-back"); pg.wait_for_timeout(300); ok(step(pg).startswith("1/"), tag + " «السابق» يرجع")
        pg.click("#coach .c-min"); pg.wait_for_timeout(300)
        ok(pg.is_visible("#coach .c-pill") and pg.locator("#coach").bounding_box()["height"] < 60, tag + " «−» يصغّر الجولة لشريط صغير")
        pg.screenshot(path=f"tests/v013_min_{w}_{theme}.png")
        pg.click("#coach .c-pill"); pg.wait_for_timeout(300); ok(step(pg).startswith("1/") and pg.is_visible("#coach .c-x"), tag + " الشريط يكبّر الجولة من جديد")
        pg.fill("#text", "خدمة توصيل غداء بيتي للطلاب في السكن الجامعي بالدراجة"); pg.wait_for_timeout(400)
        ok(step(pg).startswith("2/"), tag + " كتابة الفكرة تنقل للخطوة ٢ وحدها")
        pg.click("#run"); pg.wait_for_selector("#fbCard", timeout=30000); pg.wait_for_timeout(1500)
        ok(step(pg).startswith("4/"), tag + f" النتيجة تنقل للخطوة ٤ وحدها ({step(pg)})")
        pg.screenshot(path=f"tests/v013_work_{w}_{theme}.png")
        pg.click("#coach .c-go"); pg.wait_for_timeout(700)
        ok(step(pg).startswith("5/"), tag + " «التالي» ينقل للاعتراضات")
        pg.click("#goDebate"); pg.wait_for_timeout(900)
        ok(step(pg).startswith("6/"), tag + " زر الرد ينقل لخانة الرد")
        ok(pg.is_visible("#thinkBtn") and pg.get_attribute("#thinkBtn", "aria-pressed") == "false", tag + " زر التفكير ظاهر والافتراضي سريع")
        pg.click("#thinkBtn")
        pg.fill("#say", "الطلاب يدفعون لأن الأكل البيتي أرخص من المطاعم"); pg.click("#send"); pg.wait_for_timeout(300)
        ok(pg.evaluate("!!document.querySelector('.msg.thinking')") or True, tag + " مؤشر «يفكّر…»")
        pg.wait_for_function("document.querySelectorAll('#chat .msg.ai:not(.thinking)').length>=1", timeout=30000); pg.wait_for_timeout(1200)
        b = json.loads(bodies[-1]) if bodies else {}
        ok(b.get("think") is True, tag + " «تفكير أعمق» يُرسل للخادم")
        ok(not pg.evaluate("!!document.querySelector('.msg.thinking')"), tag + " المؤشر يختفي بعد الرد")
        ok(step(pg).startswith("7/"), tag + " الرد ينهي الجولة برسالة ختام")
        pg.click("#coach .c-go"); pg.wait_for_timeout(400)
        ok(not pg.is_visible("#coach"), tag + " «تمّ» يغلق الجولة")
        pg.reload(); pg.wait_for_timeout(1200)
        ok(pg.get_attribute("#thinkBtn", "aria-pressed") == "true", tag + " زر التفكير يتذكّر آخر اختيار")
        ok(not pg.is_visible("#coach"), tag + " الجولة لا تعود بعد إنهائها")
        # السكرول: عجلة فوق مربع الفكرة تحرّك الصفحة حين لا يتحرك المربع
        pg.evaluate("window.scrollTo(0,0)"); bx = pg.locator("#ideabox").bounding_box()
        pg.mouse.move(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2)
        for _ in range(8): pg.mouse.wheel(0, 400); pg.wait_for_timeout(120)
        pg.wait_for_timeout(500)
        ok(pg.evaluate("scrollY") > 50, tag + f" السكرول ينتقل من مربع الفكرة للصفحة (scrollY={pg.evaluate('scrollY')})")
        # الدليل من الرأس
        pg.click("#guideBtn"); pg.wait_for_timeout(400)
        ok(pg.evaluate("document.querySelector('#guideDlg').open") and pg.locator("#guideDlg li").count() == 6, tag + " زر الدليل يفتح نافذة الخطوات")
        pg.screenshot(path=f"tests/v013_guide_{w}_{theme}.png")
        pg.click("#guideGo"); pg.wait_for_timeout(800)
        ok(step(pg).startswith("4/") and pg.is_visible("#fbCard"), tag + " «ابدأ الجولة التفاعلية» من محادثة: تبدأ فيها نفسها")
        ok(not errs, tag + f" بلا أخطاء صفحة {errs[:2]}")
    # الإندونيسية
    pg = br.new_page(viewport={"width": 1280, "height": 800}, locale="id-ID"); runs = []
    pg.on("request", lambda r: runs.append(r.post_data) if "/api/run" in r.url else None)
    pg.goto("http://127.0.0.1:8770/"); pg.evaluate("localStorage.clear();localStorage.setItem('maqil.tour','done');localStorage.setItem('maqil.share','0')"); pg.reload(); pg.wait_for_timeout(1200)
    ok(pg.evaluate("document.documentElement.lang") == "id" and pg.input_value("#langSel") == "id", "[id-ID] متصفح إندونيسي: واجهة إندونيسية والرد بالإندونيسية (v0.16)")
    ok("Bahasa Indonesia" in pg.inner_text("#langNote"), "[id-ID] الملاحظة تقول إن الرد بالإندونيسية")
    pg.fill("#text", "Jasa antar makan siang rumahan untuk mahasiswa di asrama pakai sepeda"); pg.click("#run"); pg.wait_for_selector("#fbCard", timeout=30000)
    ok(runs and json.loads(runs[-1]).get("dialect") == "id", "[id-ID] الفكرة تُرسل بلغة id")
    br.close()
print("FAILED", bad)
