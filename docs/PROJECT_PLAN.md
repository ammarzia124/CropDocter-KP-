# Project plan

## 1. Summary

CropDoctor KP helps farmers in Khyber Pakhtunkhwa find out what is probably wrong with a crop.
The farmer picks a crop and sends a photo. An AI vision model suggests the likely disease. The
app then shows symptoms and safe guidance, in English, Urdu or Pashto, from our own data file and
never from the AI's free text. If the AI is unsure, no treatment is shown and the farmer is sent
to an expert. Pesticides stay hidden until a qualified agronomist has verified the record.

## 2. Features

**Demo (now):** wheat, tomato and potato; photo upload; likely disease; confidence level;
symptoms; severity; general guidance; English/Urdu/Pashto; "Ask an Expert" button.

**Full version (later):** maize, onion, peach, citrus and chilli; verified chemical treatment;
fertilizer and spray schedules; weather alerts; voice instructions; in-app expert consultation;
Android app; accounts and history; our own trained model.

## 3. Flow

```
photo -> image checks -> AI vision model -> decision rules -> match with our disease data
           |                                     |                      |
      bad photo:                            uncertain:             result screen
      ask for another                 no treatment, ask expert
```

## 4. Folder structure

| Item | What it is for |
|---|---|
| `app.py` | Streamlit screens |
| `core/config.py` | All settings and limits in one place |
| `core/diagnosis.py` | AI diagnosis and decision rules |
| `core/image_checks.py` | Photo validation and privacy clean-up |
| `core/knowledge.py` | Loads the disease data and enforces the "verified" rule |
| `data/diseases.json` | Disease and treatment data |
| `locales/*.json` | Every word shown to the user, in 3 languages |
| `tests/` | Automatic tests |
| `docs/` | Plan, review checklist, testing, deployment and submission text |
| `backend/`, `mobile/`, `training/` | Full version: server, Android app, our own AI model |
| `requirements.txt` | Python libraries |
| `.env.example` | Template for your private settings |
| `.gitignore` | Keeps secrets out of GitHub |

`core/` and `data/` do not depend on Streamlit, so the later FastAPI backend can reuse them.
`core/config.py` is an addition to the original structure.

## 5. Setup

Install Python 3.12 or newer from python.org. On Windows, tick "Add Python to PATH".
Open a terminal **inside the project folder**.

**Windows (PowerShell)**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
streamlit run app.py
```
If activation is blocked, run this once, then try again:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

**Mac / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
streamlit run app.py
```

## 6. Top 5 risks

| Risk | How we reduce it |
|---|---|
| AI gives a wrong disease | "Likely" wording, confidence limits, no treatment when unsure, expert referral |
| Harmful pesticide advice | Chemicals are blocked in code until an agronomist verifies the record |
| Poor Urdu or Pashto | Marked unreviewed; a checklist for native speakers |
| Bad photos or weak internet | Photo checks, small uploads, friendly retry messages |
| API key leak or surprise cost | Key kept in secrets, `.gitignore`, quota limits, sample mode |
