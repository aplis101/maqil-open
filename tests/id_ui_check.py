# فحص v0.16: الواجهة الإندونيسية — لا نص إنجليزي ظاهر متبقٍّ، واتجاه LTR، ولا أخطاء. LLM_MOCK=1 على 8770.
import sys, re
from playwright.sync_api import sync_playwright
sys.stdout.reconfigure(encoding="utf-8")
bad = 0
def ok(c, m):
    global bad; bad += (not c); print(("✓" if c else "✗"), m)
EN_WORDS = r"\b(the|your|you|and|with|for|this|that|press|rate|reply|replies|idea|ideas|today|step|write|send|score|scores|objections?|debate|left|resets|tomorrow|easy|stuck|what|where|how|next|back|close|tour|minimi[sz]e|wait|done|think|deeper|writing|new|share|history|save|copy|settings|theme|light|dark|auto|week|plan|risks|questions|cost)\b"
SCAN = """(()=>{const out=new Set(),w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
 while((n=w.nextNode())){const e=n.parentElement;if(!e||!e.getClientRects().length||e.closest('script,style,kbd,code,[data-raw],.msg,#chat,.refined,.raw,.devil,.today div,#work .dash h2,select option,.hist b'))continue;
  const t=n.nodeValue.trim();if(t.length>2)out.add(t)}
 document.querySelectorAll('[placeholder],[aria-label],[title]').forEach(e=>{if(!e.getClientRects().length)return;for(const a of['placeholder','aria-label','title']){const v=e.getAttribute(a);if(v)out.add(v)}});
 return [...out]})()"""
def leftovers(pg):
    return [t for t in pg.evaluate(SCAN) if re.search(EN_WORDS, t, re.I) and not re.search(r"Maqil inside|Claude|ChatGPT|OpenRouter|Groq|Gemini|API Key|Settings|Connectors|No authentication|MAQIL1", t)]
with sync_playwright() as p:
    br = p.chromium.launch(executable_path=r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe")
    for w, theme in [(1440, "light"), (390, "dark")]:
        pg = br.new_page(viewport={"width": w, "height": 860}, locale="id-ID"); errs = []; tag = f"[id {w} {theme}]"
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://127.0.0.1:8770/"); pg.evaluate(f"localStorage.clear();localStorage.setItem('maqil.share','0');localStorage.setItem('maqil.theme','{theme}')"); pg.reload(); pg.wait_for_timeout(1500)
        ok(pg.evaluate("[document.documentElement.lang,document.documentElement.dir,document.querySelector('#langSel').value].join()") == "id,ltr,id", tag + " متصفح إندونيسي: واجهة id واتجاه LTR والرد id")
        ok("Pertama kali" in pg.inner_text("#coach"), tag + " عرض الجولة بالإندونيسية")
        l = leftovers(pg); ok(not l, tag + f" البداية بلا إنجليزي {l[:6]}")
        pg.screenshot(path=f"tests/id_start_{w}_{theme}.png")
        pg.click("#coach .c-go"); pg.wait_for_timeout(300); ok("Tulis idemu" in pg.inner_text("#coach"), tag + " خطوة الجولة بالإندونيسية")
        pg.click("#coach .c-x"); pg.wait_for_timeout(200)
        pg.fill("#text", "Jasa antar makan siang rumahan untuk mahasiswa di asrama pakai sepeda"); pg.click("#run")
        pg.wait_for_timeout(400); st = pg.inner_text("#status"); ok(not re.search(EN_WORDS, st, re.I), tag + f" مراحل الانتظار بالإندونيسية «{st[:40]}»")
        pg.wait_for_selector("#fbCard", timeout=30000); pg.wait_for_timeout(600)
        l = leftovers(pg); ok(not l, tag + f" صفحة النتيجة بلا إنجليزي {l[:8]}")
        pg.screenshot(path=f"tests/id_work_{w}_{theme}.png", full_page=True)
        pg.fill("#say", "Karena makanan rumahan lebih murah dari restoran"); pg.click("#send")
        pg.wait_for_function("document.querySelectorAll('#chat .msg.ai:not(.thinking)').length>=2", timeout=30000); pg.wait_for_timeout(10500)
        ok(pg.evaluate("document.querySelector('#rateDlg').open"), tag + " نافذة التقييم ظهرت")
        l = leftovers(pg); ok(not l, tag + f" نافذة التقييم بلا إنجليزي {l[:6]}")
        pg.click("#rateLater"); pg.wait_for_timeout(300)
        pg.click("#quota"); pg.wait_for_timeout(300); l = leftovers(pg); ok(not l and "Sisa" in pg.inner_text("#qpop"), tag + f" لوحة الحد بالإندونيسية {l[:4]}")
        pg.keyboard.press("Escape")
        pg.click("#guideBtn"); pg.wait_for_timeout(300); l = leftovers(pg); ok(not l, tag + f" الدليل بلا إنجليزي {l[:6]}")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
        pg.click("#openSettings"); pg.wait_for_timeout(400); l = leftovers(pg); ok(not l, tag + f" الإعدادات بلا إنجليزي {l[:8]}")
        pg.keyboard.press("Escape")
        ok(not errs, tag + f" بلا أخطاء {errs[:2]}")
    # التبديل: من العربية إلى الإندونيسية ثم الإنجليزية
    pg = br.new_page(viewport={"width": 1280, "height": 800}, locale="ar-SA")
    pg.goto("http://127.0.0.1:8770/"); pg.evaluate("localStorage.clear();localStorage.setItem('maqil.tour','done')"); pg.reload(); pg.wait_for_timeout(1000)
    pg.select_option("#langSel", "id"); pg.wait_for_timeout(1800)
    ok(pg.evaluate("document.documentElement.lang") == "id" and "Apa idemu" in pg.inner_text("#start"), "[ar→id] اختيار الإندونيسية يحوّل الواجهة")
    pg.select_option("#langSel", "en"); pg.wait_for_timeout(1800)
    ok(pg.evaluate("document.documentElement.lang") == "en" and "What's your idea" in pg.inner_text("#start"), "[id→en] اختيار الإنجليزية يعيدها إنجليزية")
    pg.select_option("#langSel", "yemeni"); pg.wait_for_timeout(1800)
    ok(pg.evaluate("document.documentElement.lang") == "ar", "[en→يمني] العودة للعربية")
    br.close()
print("FAILED", bad)
