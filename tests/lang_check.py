# فحص اللغات: اتجاه الصفحة، اتجاه كل نص حسب محتواه، لا فيض أفقي، لا نص يخرج عن مربعه — لكل لغة واجهة ولغة رد.
import sys
from playwright.sync_api import sync_playwright
sys.stdout.reconfigure(encoding="utf-8")
bad = 0
def ok(c, m):
    global bad; bad += (not c); print(("✓" if c else "✗"), m)
AUDIT = """(()=>{const out=[];const AR=/[\\u0600-\\u06FF]/,LAT=/[A-Za-z]/;
 const vis=e=>e.offsetParent!==null&&e.getClientRects().length;
 // نص عربي يُعرض باتجاه LTR أو العكس (يقلب الترتيب)
 for(const e of document.querySelectorAll('p,li,h1,h2,h3,b,span,div,label,button,small')){if(!vis(e)||e.children.length>3)continue;
   const t=[...e.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent).join('').trim();if(t.length<12)continue;
   const a=(t.match(/[\\u0600-\\u06FF]/g)||[]).length,l=(t.match(/[A-Za-z]/g)||[]).length,dir=getComputedStyle(e).direction;
   const pt=(x=>{for(;x;x=x.parentElement){if(getComputedStyle(x).unicodeBidi==='plaintext'||x.getAttribute('dir')==='auto')return true}return false})(e);if(a>l*2&&dir==='ltr'&&!pt)out.push('عربي بـLTR: '+t.slice(0,40));
   if(l>a*2&&a===0&&dir==='rtl'&&getComputedStyle(e).unicodeBidi!=='plaintext'&&!e.closest('[dir=auto],[data-autodir],.msg,[data-raw]'))out.push('لاتيني بـRTL: '+t.slice(0,40))}
 // نص يخرج عن مربعه
 for(const e of document.querySelectorAll('.card,.btn,.chip,.tile,.today,.msg,.score,.step')){if(!vis(e))continue;if(e.scrollWidth>e.clientWidth+2&&getComputedStyle(e).overflowX==='visible')out.push('فيض داخل: '+(e.id||e.className).slice(0,30))}
 if(document.documentElement.scrollWidth>innerWidth+1)out.push('فيض أفقي للصفحة');
 return out})()"""
with sync_playwright() as p:
    br = p.chromium.launch(executable_path=r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe")
    cases = [("ar", "yemeni", "ابغى اسوي خدمة توصيل غداء بيتي للطلاب في السكن بالدراجة"),
             ("ar", "msa", "منصة لتبادل الكتب الجامعية المستعملة بين طلاب الجامعة نفسها"),
             ("en", "en", "A mobile app that helps international students find halal food near campus"),
             ("en", "id", "Jasa antar makan siang rumahan untuk mahasiswa di asrama pakai sepeda")]
    for ui, dia, idea in cases:
        for w in (1440, 390):
            pg = br.new_page(viewport={"width": w, "height": 860}); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto("http://127.0.0.1:8770/")
            pg.evaluate(f"localStorage.clear();localStorage.setItem('maqil.ui','{ui}');localStorage.setItem('maqil.lang','{dia}');localStorage.setItem('maqil.tour','done');localStorage.setItem('maqil.share','0')")
            pg.reload(); pg.wait_for_timeout(1200); tag = f"[{ui}/{dia} {w}]"
            ok(pg.evaluate("document.documentElement.dir") == ("rtl" if ui == "ar" else "ltr") and pg.input_value("#langSel") == dia, tag + " اتجاه الصفحة ولغة الرد صحيحان")
            r = pg.evaluate(AUDIT); ok(not r, tag + f" البداية سليمة {r[:4]}")
            pg.fill("#text", idea); pg.click("#run"); pg.wait_for_selector("#fbCard", timeout=30000)
            pg.fill("#say", "Karena makanan rumahan lebih murah" if dia == "id" else ("because home food is cheaper" if dia == "en" else "لأن الأكل البيتي أرخص من المطاعم"))
            pg.click("#send"); pg.wait_for_function("document.querySelectorAll('#chat .msg.ai:not(.thinking)').length>=1", timeout=30000); pg.wait_for_timeout(700)
            r = pg.evaluate(AUDIT); ok(not r, tag + f" صفحة النتيجة والنقاش سليمة {r[:4]}")
            pg.click("#guideBtn"); pg.wait_for_timeout(300); r = pg.evaluate(AUDIT); ok(not r, tag + f" نافذة الدليل سليمة {r[:3]}")
            if w == 390: pg.screenshot(path=f"tests/lang_{ui}_{dia}.png", full_page=False)
            ok(not errs, tag + f" بلا أخطاء {errs[:2]}")
    br.close()
print("FAILED", bad)
