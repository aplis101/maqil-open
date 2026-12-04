# مقيل — دفتر التفكير الذكي · Maqil — the honest idea notebook

> «من كلام المقيل إلى خطة تُنفَّذ» · *From casual talk to a plan you act on*
>
> هاكاثون شِراع 2026 · مسار المجتمع والأثر الاجتماعي — Shiraa 2026 Hackathon · Community & Social Impact track

**جرّبه الآن / Try it:** https://maqil.vercel.app — مجاني، بلا تسجيل / free, no sign-up

---

## بالعربية

تقول فكرة مشروعك كتابةً أو بصوتك، وبلهجتك. فينقدها مقيل **بصدق لا بمجاملة**: خمس درجات من ٥، وجدوى مبدئية من ١٠٠، وثلاثة اعتراضات من «محامي الشيطان». ثم تدافع عن فكرتك، والدرجة **لا تتغيّر إلا بالحجة**. وتخرج بأصغر نسخة من الفكرة، وطريق بلا تمويل، و**خطوة تبدأ بها اليوم**.

### لماذا مفتوح المصدر؟
مقيل مجاني، وهدفه أن تبدأ أفكار الشباب العربي لا أن تبقى كلاماً. نفتح الكود كاملاً، ومعه **الهارنس** (قواعد الناقد في `app/harness.py`)، لتشغّله أي جمعية أو نادٍ طلابي أو حاضنة لنفسها، ولتراجع اللجنة والمجتمع كيف يعمل فعلاً.

### كيف يعمل
| الجزء | ما يفعله |
|---|---|
| الذكاء الاصطناعي | يفهم اللهجة، ويعيد صياغة الفكرة دون تغيير جوهرها، ويقيّم ويعترض ويجادل، ويولّد الخطة |
| الكود (الحارس) | يحصر كل درجة بين ١ و٥، ويسمح بتحرّكها نقطة واحدة في كل جولة نقاش، ويعرض أي رقم «تقديراً يحتاج تحقق»، ويرفض الفكرة الضارة مع بديل مشروع، ويبدّل النموذج عند الزحام |
| الخصوصية | لا حسابات. الأفكار تُحفظ في متصفح المستخدم. مفتاح المستخدم (إن وضعه) يُرسل مع الطلب للمزوّد مباشرة ولا يُخزَّن |

### التشغيل
```powershell
copy .env.example .env   # ضع LLM_API_KEY (Gemini أو OpenRouter أو Groq…)
.\run.ps1                # ثم افتح http://127.0.0.1:8770
```
بلا مفتاح، لتجربة الواجهة فقط:
```powershell
$env:LLM_MOCK="1"; .\run.ps1
```

### البنية
| الملف | الدور |
|---|---|
| `app/harness.py` | قواعد شخصية الناقد، ومراحل الفهم والنقد والخطة والمتابعة، وحارس المخرجات |
| `app/llm.py` | عميل موحّد لأي نموذج متوافق مع OpenAI، مع مفاتيح ونماذج احتياط |
| `app/stt.py` | تحويل الصوت إلى نص: سحابياً، أو محلياً بكرت الشاشة |
| `app/server.py` | خادم FastAPI: التحليل والنقاش والمتابعة، مع بثّ الرد |
| `app/telemetry.py` | الحدّ اليومي، وتسجيل بلا أسماء في نموذج Google يستطيع المستخدم إيقافه |
| `app/mcp.py` | باب MCP على `/mcp` لاستعمال مقيل داخل Claude أو ChatGPT |
| `app/static/index.html` | الواجهة: عربية وإنجليزية وإندونيسية، وضوء وظلام |
| `tests/` | مجموعة اختبار من ١٤ حالة (`eval_set.py`) وفحوص الواجهة واللغات |
| `CHANGELOG.md` | ٢٣ إصداراً من v0.1 إلى v0.16.1 |

### التصريح
بناه **محمد رشيد** أثناء الهاكاثون (أول نسخة ٢٠/١١/٢٠٢٦)، مستعيناً بـ Claude Code في البرمجة والتصميم والفحص. الفكرة والقرارات واختبار المستخدمين منه.

---

## English

Say your project idea in writing or by voice, in your own dialect. Maqil critiques it **honestly, without flattery**: five scores out of 5, an early-viability score out of 100, and three devil's-advocate objections. You defend your idea; scores **move only with real arguments**. You leave with the smallest version, a no-funding path, and **one step to take today**.

**Why open source?** Maqil is free. We publish all of it, including the critic's rules (`app/harness.py`), so any charity, student club or incubator can run it, and anyone can see how it really works.

**How it works:** the model understands the dialect, rewrites, scores, objects and debates; the code guards it (scores clamped to 1–5, at most ±1 per debate round, any number shown as an estimate to verify, harmful ideas refused with a lawful alternative, model fallback under load). No accounts; ideas stay in the user's browser.

**Run locally:** copy `.env.example` to `.env`, set `LLM_API_KEY`, run `run.ps1`, open `http://127.0.0.1:8770` (or set `LLM_MOCK=1` to try the UI without a key).

**Credits:** built by Mohammed Rashed during the Shiraa 2026 hackathon (first release 20 Nov 2026), with Claude Code as a coding, design and review assistant.

## الرخصة · License
MIT — انظر `LICENSE` / see `LICENSE`.
