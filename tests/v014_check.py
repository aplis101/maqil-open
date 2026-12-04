# فحص v0.14: شريط الخطوات، نافذة التقييم لا تظهر فوق محادثة أخرى، الجولة تتبع محادثتها. LLM_MOCK=1 على 8770.
import sys
from playwright.sync_api import sync_playwright
sys.stdout.reconfigure(encoding="utf-8")
bad = 0
def ok(c, m):
    global bad; bad += (not c); print(("✓" if c else "✗"), m)
J = "(sel)=>[...document.querySelectorAll(sel+' li')].map(l=>l.className||'-').join(',')"
def idea(pg, t):
    pg.fill("#text", t); pg.click("#run"); pg.wait_for_selector("#fbCard", timeout=30000); pg.wait_for_timeout(600)
def reply(pg, t="لأن الأكل البيتي أرخص من المطاعم"):
    pg.fill("#say", t); pg.click("#send"); pg.wait_for_function("document.querySelectorAll('#chat .msg.ai:not(.thinking)').length>=2", timeout=30000)
with sync_playwright() as p:
    br = p.chromium.launch(executable_path=r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe")
    for w, theme in [(1440, "light"), (390, "dark")]:
        pg = br.new_page(viewport={"width": w, "height": 860}); errs = []; tag = f"[{w} {theme}]"
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://127.0.0.1:8770/")
        pg.evaluate(f"localStorage.clear();localStorage.setItem('maqil.ui','ar');localStorage.setItem('maqil.tour','done');localStorage.setItem('maqil.share','0');localStorage.setItem('maqil.theme','{theme}')")
        pg.reload(); pg.wait_for_timeout(1000)
        ok(pg.evaluate(J, "#jStart") == "now,-,-,-", tag + " البداية: الخطوة ١ حالية")
        pg.screenshot(path=f"tests/v014_start_{w}_{theme}.png")
        pg.fill("#text", "خدمة توصيل غداء بيتي للطلاب في السكن الجامعي بالدراجة"); pg.wait_for_timeout(300)
        ok(pg.evaluate(J, "#jStart") == "done,now,-,-" and pg.evaluate("document.querySelector('#run').classList.contains('ready')"), tag + " اكتمال الفكرة: الخطوة ٢ حالية وزر «انقدها» ينبض")
        pg.click("#run"); pg.wait_for_selector("#fbCard", timeout=30000); pg.wait_for_timeout(600)
        ok(pg.evaluate(J, "#work>.journey") == "done,done,now,-", tag + " النتيجة: الخطوة ٣ «ردّ على اعتراض» حالية")
        pg.screenshot(path=f"tests/v014_work_{w}_{theme}.png")
        pg.click("#work>.journey li:nth-child(3)"); pg.wait_for_timeout(700)
        ok(pg.evaluate("document.activeElement.id") == "say", tag + " الضغط على الخطوة ٣ يأخذك لخانة الرد")
        id1 = pg.evaluate("location.hash")
        pg.fill("#say", "لأن الأكل البيتي أرخص من المطاعم"); pg.click("#send")
        pg.wait_for_function("document.querySelectorAll('#chat .msg.ai:not(.thinking)').length>=2", timeout=30000); pg.wait_for_timeout(400)
        ok(pg.evaluate(J, "#work>.journey") == "done,done,done,now", tag + " بعد الرد: الخطوة ٤ «قيّم» حالية")
        # انتقل لفكرة أخرى قبل أن تظهر نافذة التقييم
        pg.click("#newIdea") if w > 640 else pg.evaluate("showStart()")
        pg.wait_for_timeout(300); idea(pg, "منصة لتبادل الكتب الجامعية المستعملة بين طلاب الجامعة نفسها")
        pg.wait_for_timeout(10000)
        ok(not pg.evaluate("document.querySelector('#rateDlg').open"), tag + " نافذة التقييم لا تظهر فوق محادثة أخرى")
        pg.goto("http://127.0.0.1:8770/" + id1); pg.wait_for_timeout(800)
        reply(pg, "وأستطيع البدء بعشرة طلاب من سكني"); pg.wait_for_timeout(10500)
        ok(pg.evaluate("document.querySelector('#rateDlg').open"), tag + " عند العودة لمحادثتها والرد: تظهر لها")
        pg.click("#stars .star[data-v='5']"); pg.click("#ease button[data-v='4']"); pg.click("#fbSend"); pg.wait_for_timeout(2200)
        ok(pg.evaluate(J, "#work>.journey") == "done,done,done,done", tag + " بعد التقييم: كل الخطوات ✓")
        # الجولة تتبع محادثتها
        h0 = pg.evaluate("location.hash"); pg.click("#guideBtn"); pg.wait_for_timeout(300); pg.click("#guideGo"); pg.wait_for_timeout(600)
        ok(pg.evaluate("location.hash") == h0 and pg.evaluate("document.querySelector('#coach .c-n')?.textContent||''").startswith("4/"), tag + " الجولة من محادثة مفتوحة تبدأ فيها نفسها (الخطوة ٤) لا في محادثة جديدة")
        pg.click("#coach .c-x"); pg.wait_for_timeout(300)
        # مؤشر الحد
        ok(pg.is_visible("#quota"), tag + " دائرة الحد ظاهرة")
        pg.click("#quota"); pg.wait_for_timeout(300)
        ok(pg.is_visible("#qpop") and pg.locator("#qpop .qbar").count() == 2, tag + " الضغط يفتح شريطي الأفكار والردود")
        pg.screenshot(path=f"tests/v015_quota_{w}_{theme}.png")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(200); ok(not pg.is_visible("#qpop"), tag + " Esc يغلقها")
        pg.evaluate("showQuota({ideas:1,turns:3})"); pg.wait_for_timeout(300)
        ok(pg.is_visible("#qlowDeb") and "rgb" in pg.evaluate("getComputedStyle(document.querySelector('#quota .qfg')).stroke"), tag + " اقتراب الحد: تنبيه تحت خانة الرد")
        pg.evaluate("showQuota({ideas:8,turns:40})")
        pg.evaluate("showStart()"); pg.wait_for_timeout(400)
        pg.evaluate("localStorage.removeItem('maqil.tour')"); pg.evaluate("coachStart()"); pg.wait_for_timeout(500)
        pg.click("#coach .c-go"); pg.wait_for_timeout(300)
        ok(not pg.is_visible("#coach .c-go") and pg.is_visible("#coach .c-wait"), tag + " الخطوة ٢ قبل الإرسال: لا «التالي» لما لم يظهر، بل «نفّذ هذه الخطوة»")
        pg.click("#coach .c-back"); pg.wait_for_timeout(300)
        pg.fill("#text", "تطبيق يربط الطلاب الجدد بطلاب قدامى يساعدونهم في السكن والتسجيل"); pg.wait_for_timeout(300)
        pg.click("#run"); pg.wait_for_selector("#fbCard", timeout=30000); pg.wait_for_timeout(1500)
        ok(pg.evaluate("document.querySelector('#coach .c-n')?.textContent||''").startswith("4/"), tag + " الجولة وصلت النتيجة")
        pg.goto("http://127.0.0.1:8770/" + id1); pg.wait_for_timeout(900)
        ok(pg.is_visible("#coach .c-pill"), tag + " في محادثة أخرى: الجولة تصغر وحدها")
        pg.go_back(); pg.wait_for_timeout(900)
        ok(pg.is_visible("#coach .c-x") and not pg.is_visible("#coach .c-pill"), tag + " العودة لمحادثتها: تكبر وحدها")
        ok(not errs, tag + f" بلا أخطاء {errs[:2]}")
    br.close()
print("FAILED", bad)
