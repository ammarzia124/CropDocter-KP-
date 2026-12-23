# Review checklist

Please review `data/diseases.json`. Nothing in it has been checked by an expert yet.

## For the agronomist (KP)

- [ ] Are these the right diseases for KP? Which are missing, and which are rare locally?
- [ ] Is each cause correct (fungus, oomycete, bacteria, virus)?
- [ ] Do the symptoms match what you see in KP fields?
- [ ] Are the mild, moderate and severe descriptions useful?
- [ ] Is every "what to do now" step safe, correct and practical?
- [ ] Is every prevention step correct for local seasons and varieties?
- [ ] Name a real source for each record.
- [ ] If you add chemical treatment, give for each product: name, active ingredient, dose, spray
      interval, waiting period before harvest, safety equipment, and Pakistan registration status.
- [ ] For each approved record, give your full name, qualification and the date.

When a record is approved, set `"verified": true` and put the name in `"verified_by"`.
**The app hides chemicals unless both are filled in.**

## For the Urdu and Pashto speakers

Please also review `locales/ur.json` and `locales/ps.json`.

- [ ] Would a farmer with little schooling understand every sentence?
- [ ] Are the disease names the ones local farmers really use?
- [ ] Is the Pashto natural for KP? Mark words that sound like Urdu, Dari or another dialect.
- [ ] Is the spelling correct, including ښ ځ څ ږ ړ ډ ټ ګ ۍ ې ڼ?
- [ ] Does the meaning match the English line in the same position?
- [ ] Read each sentence aloud. Does it sound natural?
- [ ] Is the safety warning clear and strong?

When a record is approved, set `"translation_reviewed": true`.

| Record or key | Language | Problem | Correct text | Reviewer | Date |
|---|---|---|---|---|---|
| | | | | | |

## Questions to ask native speakers first

1. **Pashto, frost warning** (`weatherFrost`, app_ps.arb): "پرخه وهل کېدی شي". Does "پرخه" mean frost to a KP farmer, or only dew? What do farmers call frost that kills crops?
2. **Pashto, nitrogen fertilizer** (diseases.json, wheat; `fertilizer` in app_ps.arb): "سره" is written the same as "سره" (with), so "د نایټروجن سره له ضرورت نه زیاته مه اچوئ" may be misread. Is "نایټروجني سره", "کهاد" or a product name such as "یوریا" clearer?
3. **Pashto, agricultural expert** (all files): "د کرنې ماهر" or "د زراعت ماهر"? The wheat records already say "د زراعت د دفتر" for the agriculture office.
4. **Pashto, delete** (`delete`, `deleteData`, `deleteResultText` and others): is "ړنګ کړئ" understood as deleting data, or only as knocking something down? Is "ختم کړئ" better?
5. **Pashto, formal words** (app_ps.arb): are "کلیز" (calendar), "پړاو" (stage), "نسخه" (version), "بېلګه" (example) and "لومړی" (first) understood, or are "کیلنډر", "مرحله", "ورژن", "مثال" and "اول" better?
6. **Pashto, mould and brinjal** (diseases.json, signs.json): are "پوپنک" and "تور بانجان" the words KP farmers use?
7. **Pashto, "Next" button** (`next`, app_ps.arb): "مخکې" is also used for "before". Is it clear as "next"?
8. **Pashto, disease names** (diseases.json): do farmers recognise "وختي سوځېدنه", "وروستۍ سوځېدنه", "د الو ګر" and "د غنمو د وږو توره ناروغي", or do they use other names?
9. **Urdu, weather alerts** (`weather`, `noAlerts`, app_ur.arb): is "موسم کی خبرداری" natural, or is "موسم کی وارننگ" better?
10. **Urdu, dark patches** (diseases.json, signs.json): could "گہرے دھبے" be read as deep patches? Is "گہرے رنگ کے دھبے" better?
