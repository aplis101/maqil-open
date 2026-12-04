# فحص الواجهة الحيّ (طريقة سكل ux-audit): نقر حقيقي بفواصل، axe-core، أخطاء console والشبكة، فيض أفقي — بثلاثة أحجام.
# التشغيل: شغّل الخادم (run.ps1) ثم: python tests/ui_audit.py  — يستهلك فكرة + رداً من الحد اليومي.
# يجب أن تكون كل الأسطر ✓ قبل أي نشر.
import json,time,sys
from playwright.sync_api import sync_playwright
sys.stdout.reconfigure(encoding='utf-8')
AXE="https://cdnjs.cloudflare.com/ajax/libs/axe-core/4.10.2/axe.min.js"
manifest=[];findings=[]
def log(step,ok,info=""):manifest.append((round(time.time(),1),step,ok,info));print(('✓' if ok else '✗'),step,info)
def rclick(pg,sel,name):
    el=pg.locator(sel).first;el.scroll_into_view_if_needed();b=el.bounding_box()
    pg.mouse.move(b['x']+b['width']/2,b['y']+b['height']/2);pg.wait_for_timeout(250)
    pg.mouse.down();pg.wait_for_timeout(90);pg.mouse.up();pg.wait_for_timeout(600)
with sync_playwright() as p:
    br=p.chromium.launch(executable_path=r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe")
    for ui,w,h in [('ar',1536,860),('en',960,860),('ar',390,844)]:
        pg=br.new_page(viewport={'width':w,'height':h});cons=[];net=[]
        pg.on('console',lambda m:cons.append(f'{m.type}: {m.text}') if m.type in('error','warning') else None)
        pg.on('pageerror',lambda e:cons.append('pageerror: '+str(e)))
        pg.on('response',lambda r:net.append(f'{r.status} {r.url}') if r.status>=400 else None)
        pg.goto('http://127.0.0.1:8770/');pg.evaluate(f"localStorage.clear();localStorage.setItem('maqil.ui','{ui}');localStorage.setItem('maqil.share','0');localStorage.setItem('maqil.tour','done')");pg.reload();pg.wait_for_timeout(1500)
        tag=f'[{ui} {w}]'
        ov=pg.evaluate("document.documentElement.scrollWidth>innerWidth+1");log(tag+' no horizontal overflow',not ov)
        # المظهر
        if w>640:
          rclick(pg,'#themeBtn','theme');log(tag+' appearance menu opens',pg.locator('#appear').count()==1)
          rclick(pg,'#appear [data-th=dark]','dark');log(tag+' dark mode applies',pg.evaluate("document.documentElement.dataset.theme")=='dark')
          pg.mouse.click(w//2,h-40);pg.wait_for_timeout(400);log(tag+' menu closes on outside click',pg.locator('#appear').count()==0)
          rclick(pg,'#themeBtn','theme');rclick(pg,'#appear [data-th=light]','light');pg.keyboard.press('Escape');pg.wait_for_timeout(300)
          log(tag+' light restored + Esc closes',pg.evaluate("document.documentElement.dataset.theme")=='light' and pg.locator('#appear').count()==0)
        else:  # v0.16.1: على الجوال زر المظهر داخل الإعدادات
          log(tag+' theme button hidden on mobile',not pg.locator('#themeBtn').is_visible())
          rclick(pg,'#openSettings','settings');rclick(pg,'#themeSec [data-th=dark]','dark')
          log(tag+' dark mode applies (settings)',pg.evaluate("document.documentElement.dataset.theme")=='dark')
          rclick(pg,'#themeSec [data-th=light]','light');rclick(pg,'#closeSettings','close')
          log(tag+' light restored (settings)',pg.evaluate("document.documentElement.dataset.theme")=='light' and not pg.evaluate("document.querySelector('#settings').open"))
        # السجل الجانبي
        before=pg.evaluate("document.body.className");rclick(pg,'#menuBtn','menu');after=pg.evaluate("document.body.className")
        log(tag+' sidebar toggles',before!=after,f'{before!r}->{after!r}');
        rclick(pg,'#menuBtn','menu') if 'side-closed' in after else (pg.keyboard.press('Escape') if w<1024 else None);pg.wait_for_timeout(300)
        # الإعدادات
        rclick(pg,'#openSettings','settings');log(tag+' settings opens',pg.evaluate("document.querySelector('#settings').open"))
        pg.keyboard.press('Escape');pg.wait_for_timeout(300);log(tag+' settings closes',not pg.evaluate("document.querySelector('#settings').open"))
        # مثال جاهز
        rclick(pg,'#exList .chip','example');log(tag+' example fills idea',len(pg.input_value('#text'))>20)
        # axe على الصفحة الأولى
        pg.add_script_tag(url=AXE);res=pg.evaluate("axe.run(document,{resultTypes:['violations']}).then(r=>r.violations.map(v=>[v.impact,v.id,v.nodes.length,v.help]))")
        bad=[v for v in res if v[0] in('critical','serious')];log(tag+' axe critical/serious = 0',not bad,json.dumps(res,ensure_ascii=False)[:600])
        if w==1536:
            t0=time.time();rclick(pg,'#run','run');pg.wait_for_selector('#live .skel, #live .lv-sec, #work:not(.hidden)',timeout=20000);log(tag+' skeleton/live within',True,f'{round(time.time()-t0,1)}s')
            pg.wait_for_selector('#work:not(.hidden)',timeout=120000);pg.wait_for_timeout(1500);log(tag+' result opens',True,f'{round(time.time()-t0,1)}s')
            pg.screenshot(path='tests/audit_work.png')
            rclick(pg,'#goDebate','goDebate');pg.wait_for_timeout(700);log(tag+' "answer objections" focuses reply',pg.evaluate("document.activeElement.id")=='say')
            pg.keyboard.type('جربنا أسبوعاً وبعنا 40 كوباً يومياً، والجامعة وافقت مبدئياً.');rclick(pg,'#send','send')
            pg.wait_for_function("!document.querySelector('#send').disabled",timeout=120000);pg.wait_for_timeout(1200)
            log(tag+' debate reply arrives',pg.locator('.msg.ai').count()>=2);pg.screenshot(path='tests/audit_debate.png',full_page=False)
            res=pg.evaluate("axe.run(document,{resultTypes:['violations']}).then(r=>r.violations.map(v=>[v.impact,v.id,v.nodes.length,v.help]))")
            bad=[v for v in res if v[0] in('critical','serious')];log(tag+' axe on work page',not bad,json.dumps(res,ensure_ascii=False)[:600])
        log(tag+' console errors/warnings = 0',not cons,'; '.join(cons)[:400]);log(tag+' network 4xx/5xx = 0',not [n for n in net if 'favicon' not in n],'; '.join(net)[:300])
        pg.close()
    br.close()
gaps=[b[0]-a[0] for a,b in zip(manifest,manifest[1:])];print('steps',len(manifest),'median gap',sorted(gaps)[len(gaps)//2] if gaps else 0)
