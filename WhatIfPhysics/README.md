# What If Physics: نظام الإنتاج

قناة YouTube Shorts (من 20 إلى 40 ثانية، 1080×1920، 30 fps) للفيزياء الافتراضية، بأنيميشن ثلاثي الأبعاد في **Blender 5.0 + Eevee**.

## الحالة: مرحلة التأسيس
| الخطوة | الحالة |
|---|---|
| 1. تحليل الفيديو المرجعي | ⏳ **بانتظار الملف**، والأداة جاهزة ومختبرة (`Tools/reference_kit.py`) |
| 2. تحليل Lemo-Opuscar | ✅ `Brand/02_LemoOpuscar_Analysis.md` |
| 3. الدليل البصري | 🟡 v0.1: كل ما لا يعتمد على شكل الشخصيات جاهز للمراجعة: `Brand/03_Visual_Identity_Bible.md` |
| 4. النموذج البصري الأولي | ⏳ يحتاج الشخصيات من المرجع |
| 5. خطة نظام الإنتاج | ✅ `Brand/04_Production_System_Plan.md` |
| فحص Blender 5.0 | ✅ 14/14 على Blender 5.0.1 (`Tools/verify_blender50_api.py`) |

## كيف نكمل
ارفع الفيديو المرجعي إلى `WhatIfPhysics/Reference/` في هذا الفرع، ثم:
```bash
python3 WhatIfPhysics/Tools/reference_kit.py WhatIfPhysics/Reference/<video>.mp4 --out WhatIfPhysics/Reference/analysis
```

**لا يحتوي أي سكربت هنا على أمر Render.** الرندر يتم على جهازك فقط.
