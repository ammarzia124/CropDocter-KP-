# CropDoctor KP

**Photo Bhejo, Ilaaj Pao – In Your Own Language.**

A **prototype** that helps farmers in Khyber Pakhtunkhwa (KP), Pakistan, find out what is probably
wrong with a crop, in English, Urdu or Pashto.

## The problem

Many farmers find it hard to identify crop diseases, reach an expert, and choose a safe treatment.
This causes crop losses and extra cost.

## Our solution

The farmer picks a crop and adds a photo. The app shows the likely disease, an AI confidence
estimate, common signs, and simple steps for now and for next time. If the AI is not sure, it shows
no treatment and offers "Ask an Expert".

| Choose a crop | English | Urdu | Pashto |
|---|---|---|---|
| ![Crop screen](docs/screenshots/crop.png) | ![English result](docs/screenshots/result-english.png) | ![Urdu result](docs/screenshots/result-urdu.png) | ![Pashto result](docs/screenshots/result-pashto.png) |

The screenshots use sample mode. Leaf photo: PlantVillage dataset.

## Demo features

- Wheat, tomato and potato: 14 diseases plus "healthy"
- Checks for blurry, dark, bright and wrong files; removes GPS location from photos
- English, Urdu and Pashto, with right-to-left screens
- "Ask an Expert" opens WhatsApp with a ready message
- Sample mode that works without an API key

## How it works

```
photo -> image checks -> AI vision model -> our decision rules -> our disease data -> result
```

| AI estimate | What the farmer sees |
|---|---|
| 85% or more | "Strong match" with guidance |
| 70% to below 85% | "Likely", with a note to confirm |
| Below 70%, or unknown | "Not sure", no treatment, expert referral |

**The confidence number is the AI model's own estimate. It is not measured accuracy.**
The limits are in `core/config.py`. Guidance comes only from `data/diseases.json`. Chemical treatment
is blocked in code until an agronomist has verified the record.

## Technology

Python, Streamlit, OpenCV, and an existing AI vision model (Google Gemini) through its API.
Full version: FastAPI, Firebase, Flutter and PyTorch.

## Setup

Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
streamlit run app.py
```
Mac / Linux: use `python3 -m venv .venv`, `source .venv/bin/activate` and `cp .env.example .env`.

It starts in sample mode. For real photos, open `.env`, add your `VISION_API_KEY` and set
`DEMO_MODE=false`. To test one photo without the app:

```
python -m core.diagnosis photo.jpg --crop tomato --lang ur
```

Run the tests with `pytest`. Check the disease data with `python -m core.knowledge`.

## Project parts

| Folder | What it is |
|---|---|
| `app.py`, `core/`, `data/`, `locales/` | Web demo and shared code |
| `backend/` | API server for the full version |
| `mobile/` | Android app |
| `training/` | Tools to train our own AI model |
| `docs/` | [Plan](docs/PROJECT_PLAN.md), [review checklist](docs/REVIEW_CHECKLIST.md), [testing](docs/TESTING.md), [deployment](docs/DEPLOYMENT.md), [submission text](docs/SUBMISSION.md), [API](docs/API_CONTRACT.md), [voice](docs/VOICE.md), [pilot](docs/PILOT_PLAN.md), [launch](docs/LAUNCH.md) |

## Limitations

- This is a prototype. It uses an existing AI model. We have not trained our own yet.
- We have not measured how accurate it is on real KP field photos.
- No agronomist has checked the farming advice yet, so no pesticide advice is shown.
- No native speaker has reviewed the Urdu and Pashto text yet.
- It needs internet. Photos are sent to Google's AI service. The app does not save them.

## Next steps

1. Agronomist and language review of all data
2. Test with expert-confirmed field photos from KP
3. Farmer pilot with the Android app
4. Train and test our own model
