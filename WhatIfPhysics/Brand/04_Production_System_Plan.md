# خطة نظام الإنتاج: Blender 5.0 + Eevee

> الحالة: **خطة للمراجعة**. لم تُبنَ المكتبة بعد، لأن بناء الشخصيات والخامات النهائية ينتظر تحليل الفيديو المرجعي واعتماد الهوية.
> ما تحقق منه فعليًا: كل خصائص Blender 5.0 المذكورة هنا موجودة في Blender 5.0.1 (`Tools/verify_blender50_api.py`، 14/14).

## 1. هيكل المجلدات
```
WhatIfPhysics/
├── Brand/                      الدليل، تحليل المرجع، الشعار، الخطوط، نغمة الهوية
├── Reference/                  الفيديو المرجعي + نتائج reference_kit.py
├── Characters/
│   ├── CH_Merchant.blend       نموذج + Rig + Shape Keys للتعابير + خامات Toon
│   ├── CH_King.blend
│   ├── CH_Vizier.blend
│   ├── CH_Extras.blend         الشخصيات الثانوية
│   └── Poses/                  مكتبة ردود الفعل (Pose Assets)
├── Materials/
│   └── MAT_Library.blend       Toon + Outline + Stylized PBR (حجر، خشب، معدن، زجاج، قماش، أرضيات)
├── Environments/
│   └── ENV_Kit_*.blend         وحدات بناء (جدران، أبواب، أعمدة، أرضيات، أسطح) وليست مشاهد جاهزة
├── Props/
│   └── PRP_*.blend             براميل، عربات، صناديق، أدوات…
├── Camera/
│   └── CAM_Rigs.blend          كاميرا بـ Rig (Dolly/Crane/Orbit) + ملفات الاهتزاز
├── Lighting/
│   └── LGT_Presets.blend       Day / Golden / Lab / Night (Key-Fill-Rim-World)
├── FX/
│   └── FX_Library.blend        غبار، خطوط سرعة، أسهم قوى، موجة تبديل القانون
├── Audio/
│   ├── Signature/              صوت تبديل القانون + نغمة الهوية
│   ├── SFX/                    مؤثرات مصنفة حسب الخامة
│   └── Music/
├── Tools/                      سكربتات Python (لا ترندر)
└── Episodes/
    └── EP01_<Slug>/
        ├── 01_Research.md      المبدأ، الافتراضات، النتائج، المصادر
        ├── 02_Script.md        السكربت مع توجيهات الأداء والتوقيت
        ├── 03_Treatment.md     3 هياكل مرشحة + الاختيار + Beat Sheet + Cue Map
        ├── 04_Storyboard/      لوحات اللقطات + Animatic
        ├── EP01.blend          ملف الحلقة (يربط المكتبة)
        ├── Audio/              VO + SFX + Music + mix
        └── Delivery/           ملف التسليم + قائمة الملفات الخارجية
```

## 2. أسماء ثابتة
| البادئة | النوع | مثال |
|---|---|---|
| `CH_` | شخصية | `CH_King` |
| `RIG_` | Armature | `RIG_King` |
| `MAT_` | خامة | `MAT_Toon_Base`, `MAT_Stone_Cobble` |
| `ENV_` | عنصر بيئة | `ENV_Wall_Stone_2m` |
| `PRP_` | Prop | `PRP_Barrel` |
| `CAM_` | كاميرا | `CAM_SH040` |
| `LGT_` | ضوء | `LGT_Key_Sun` |
| `FX_` | مؤثر | `FX_Dust_Puff` |
| `SH###` | لقطة | `EP03_SH040` (بقفزات 10 لإضافة لقطات بينها) |

## 3. كيف تعمل المكتبة مع الحلقات
- **الشخصيات**: تُربط (Link) في الحلقة مع **Library Override** للتحريك. أي تحسين على الشخصية في ملفها الأصلي ينتقل تلقائيًا لكل الحلقات اللاحقة، ولا يحدث انحراف بين الحلقات.
- **الخامات والإضاءة والكاميرا والمؤثرات**: تُعلَّم كـ **Assets** في Asset Browser، داخل Catalogs (Characters / Materials / Lighting / Camera / FX / Poses)، وتُسحب إلى الحلقة.
- **البيئات**: تُلحق (Append) من وحدات البناء ثم تُعدَّل بحرية، لأن كل حلقة تحتاج مكانها الخاص.
- **المسارات نسبية** (`//../../Characters/…`) حتى يعمل المجلد كما هو على جهازك.

## 4. بنية ملف الحلقة (EPxx.blend)
```
Scene "EPxx"
├── 00_CAMERAS      كاميرا لكل لقطة + Markers مرتبطة بالكاميرات (تبديل تلقائي)
├── 10_CHARACTERS   روابط الشخصيات (Overrides)
├── 20_ENVIRONMENT
├── 30_PROPS
├── 40_FX
├── 50_LIGHTING
└── 90_REFERENCE    Animatic، وأدلة المنطقة الآمنة (لا تظهر في الرندر)
```
+ Timeline Markers بأسماء اللقطات، + شريط Animatic وصوت مؤقت في Sequencer للتوقيت، + Compositor من القالب.

## 5. السكربتات المخطط لها (Blender 5.0، تعمل بـ `-b`، وبلا رندر)
| السكربت | الوظيفة |
|---|---|
| `verify_blender50_api.py` ✅ | فحص توافق Blender (جاهز، ونجح 14/14) |
| `reference_kit.py` ✅ | تحليل الفيديو المرجعي (جاهز ومختبر) |
| `wip_settings.py` | يطبق إعدادات Eevee والإخراج والـ Compositor من الدليل §11 |
| `build_materials.py` | يبني `MAT_Library.blend`: Node Group للـ Toon، والخط الأسود، والخامات الإجرائية |
| `build_lighting.py` | يبني `LGT_Presets.blend` |
| `build_camera.py` | يبني `CAM_Rigs.blend` مع دوال الاهتزاز (Influence مُفتاح) |
| `build_fx.py` | يبني `FX_Library.blend` |
| `build_character_<name>.py` | إعادة بناء كل شخصية من الفيديو (بعد التحليل) |
| `new_episode.py EP02 "Slug"` | ينشئ مجلد الحلقة وملفها من القالب، ويربط المكتبة |
| `qa_check.py EPxx.blend` | يفحص قائمة الاتساق (§12 في الدليل): الإعدادات، والروابط، والمسارات، وعدم وجود رندر |
| `package_delivery.py` | يجمع ملف الحلقة مع كل ما يحتاجه في `Delivery/` |

على Windows:
```powershell
& "C:\Program Files\Blender Foundation\Blender 5.0\blender.exe" -b --factory-startup -P Tools\build_materials.py
```
(الخيار `-b` يعني بلا واجهة. لم نضع `-a` أو `-f`، فلا يحدث رندر.)

## 6. سير العمل لكل حلقة
| المرحلة | المخرجات | بوابة الموافقة |
|---|---|---|
| 1. Research | `01_Research.md`: المبدأ، الافتراضات، النتائج المتوقعة، المصادر، الحقيقة مقابل الخيال | ✋ موافقتك |
| 2. Script | `02_Script.md`: 20–40 ث، توجيهات الأداء والتوقيتات | ✋ موافقتك |
| 3. Storyboard | `03_Treatment.md` + لوحات اللقطات + Animatic بصوت مؤقت | ✋ موافقتك |
| 4. Production | `EPxx.blend` | — |
| 5. Review | QA + Contact Sheets من الـ Viewport (OpenGL Preview، وليس رندر Eevee) عند موافقتك | — |
| 6. Delivery | المجلد كاملًا جاهزًا لرندرك | — |

## 7. البيئة التقنية المتاحة الآن
- **هنا (السحابة)**: Blender 5.0.1 يعمل كوحدة Python (`bpy`) دون واجهة. نستطيع بناء ملفات `.blend` حقيقية وفحصها، دون رندر.
- **جهازك**: مجلدا `youtube` و`code and data` في Remote Control غير متاحين للجلسات السحابية حاليًا. السبب المرجح أن تطبيق Claude على Windows يحتاج تحديثًا، أو أن تشغيل الأوامر من السحابة غير مسموح. لذلك سنسلّم الملفات عبر المستودع، وتفتحها أنت في Blender 5.0.
- **سؤال مفتوح**: هل تريد مقارنة سريعة بالـ Viewport (صور OpenGL من نافذة العرض، وليست Render Eevee) لنماذج الشخصيات عند عرضها عليك؟ بدونها سنعرض الشخصيات بصور لقطات شاشة تأخذها أنت.
