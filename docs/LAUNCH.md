# Launch pack

## 1. Launch checklist

**Must be done by people before launch**
- [ ] Agronomist has checked every disease record
- [ ] Native speakers have checked all Urdu and Pashto text
- [ ] The pilot is finished and its report is written
- [ ] A lawyer has checked the privacy policy
- [ ] At least one real expert is ready to answer cases
- [ ] The weather and AI services' terms allow our use

**Security and privacy**
- [ ] No keys in GitHub, and every key has a usage limit
- [ ] Firestore and Storage rules are deployed and tested
- [ ] Development login (`AUTH_MODE=dev`) is off on the server
- [ ] A farmer cannot open another farmer's case (test with two phones)
- [ ] An expert sees only assigned cases
- [ ] Photos are saved only with consent and have no GPS data
- [ ] "Delete my data" removes the account, photos and cases
- [ ] The server uses HTTPS only, and logs have no phone numbers or photos
- [ ] Backups and a list of who has admin access exist

**Safety**
- [ ] No unverified pesticide advice is visible anywhere
- [ ] Uncertain results show no treatment
- [ ] `DEMO_MODE` is off, and no "Sample result" is visible

## 2. Privacy policy (DRAFT - must be reviewed by a lawyer)

*Last updated: [date]. Contact: [name and email].*

CropDoctor KP helps farmers identify likely crop diseases.

- **What we collect:** phone number (if you log in), name, district and crops (if you give them), your
  plant photos and results, and messages to experts.
- **Why:** to show results, keep your history, and connect you with an expert.
- **Photos:** each photo is sent to an AI service (Google Gemini) to be checked. Location data inside
  the photo is removed first. We save a photo only if you agree.
- **Training:** we use photos and expert corrections to improve our AI only if you agree separately.
- **Who sees it:** you, the expert given your case, and our administrators. We use Google Firebase to
  store data. We do not sell your data.
- **Your choices:** you can change your consent or delete your account and data in Settings.
- **Children:** [age rule to be decided with a lawyer].
- **How long we keep data:** [to be decided].

## 3. Google Play listing

**Name:** CropDoctor KP

**Short description:** Take a photo of a sick plant. See the likely disease in Urdu or Pashto.

**Full description:**
CropDoctor KP helps farmers in Khyber Pakhtunkhwa check sick crops.
- Take a photo of wheat, tomato or potato
- See the likely disease and what to do now
- Use it in Urdu, Pashto or English
- Ask an agricultural expert when the AI is not sure
- See weather alerts for your district

Results are AI estimates and can be wrong. Always consult an agricultural expert before using any
pesticide. Needs internet.

*Only list features that are working on launch day.*

**Screenshots:** 1 Home, 2 Choose crop, 3 Photo tips, 4 Result in Urdu, 5 Result in Pashto,
6 "The AI is not sure", 7 Ask an Expert, 8 Weather alerts.

Also needed: app icon 512x512, feature graphic 1024x500, privacy policy link, the Data safety form.

## 4. Crash reports and monitoring

- App: Firebase Crashlytics. Do not send phone numbers or photos in reports.
- Server: check `GET /health` every 5 minutes with an uptime service.
- Look every week at: failed diagnoses, "not sure" rate, unanswered expert cases, AI cost.

## 5. Monthly cost estimate

We have not filled in prices, because they change. Copy today's prices from the official pages.

**Example assumptions (change them):** 500 active farmers, 6 photos each = 3,000 diagnoses; 1 in 20 is
retried = 3,150 AI calls; 30% of photos saved at 0.3 MB = 0.27 GB of new photos; 200 new phone logins.

| Item | Formula | Price today | Cost |
|---|---|---|---|
| AI calls | 3,150 x (input tokens x input price + output tokens x output price) | | |
| Phone login SMS (Pakistan) | 200 x price per SMS | | |
| Photo storage | 0.27 GB more each month x price per GB | | |
| Server hosting | fixed price, or price per use | | |
| Weather API | free only for non-commercial use, otherwise a paid plan | | |
| Experts' time | cases x minutes x hourly pay | | |

Read the real token numbers of one diagnosis in Google AI Studio. SMS and experts' time may cost more
than the AI.

## 6. Future roadmap (plan only)

| Order | Feature | Reason |
|---|---|---|
| 1 | WhatsApp chatbot | Farmers already use WhatsApp, and it can reuse our server |
| 2 | Offline detection | Helps weak-internet areas, but needs our own tested model first |
| 3 | Crop market prices | Useful every day, but needs a reliable local price source |
| 4 | Dealer locator | Useful only after pesticide advice is verified, and dealers must be checked |
| 5 | Soil testing | Needs laboratory partners |
| 6 | Smart irrigation | Needs hardware on farms |
| 7 | Drone monitoring | Most expensive, needs permits, and helps small farms least |
