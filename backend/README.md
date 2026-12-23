# CropDoctor KP: backend API

This server checks the login, runs the AI, and saves the data in Firebase. The Android app talks only
to this server. The full list of requests and answers is in [docs/API_CONTRACT.md](../docs/API_CONTRACT.md).

| File | Job |
|---|---|
| `main.py`, `factory.py` | Start the server and connect the parts |
| `settings.py` | Read the settings and refuse unsafe ones |
| `auth.py` | Check the login and find the role |
| `model.py` | The AI model behind one interface. Our own model can be added here later |
| `storage/` | Save data: `memory.py` (tests) or `firebase.py` (real) |
| `views.py` | Turn saved data into the JSON answers |
| `experts.py`, `notify.py` | Choose an expert, tell the farmer's phone about a reply |
| `routers/` | The endpoints. A new feature = a new file here, plus its name in `factory.py` |

## 1. Run it on your computer (no Firebase needed)

Run every command in the **main project folder**, not inside `backend`.

**Windows (PowerShell)**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend/requirements-dev.txt
$env:AUTH_MODE="dev"; $env:STORE_MODE="memory"; $env:DEMO_MODE="true"
uvicorn backend.main:app --reload
```

**Mac / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements-dev.txt
AUTH_MODE=dev STORE_MODE=memory DEMO_MODE=true uvicorn backend.main:app --reload
```

Open http://127.0.0.1:8000/docs to see all endpoints. You can also put the settings in the `.env` file of
the main folder; see `backend/.env.example`.

**Dev mode** has a fake login: the token is `dev:<name>:<role>`, for example `dev:ali:farmer`. Anyone can
be anyone, so it is only for your own computer. The server refuses to start if `AUTH_MODE=dev` is used
with the real database. Data in memory is lost when the server stops, and also when `--reload` restarts it.

To test with the real AI, set `DEMO_MODE=false`, `VISION_API_KEY` and `VISION_MODEL`.

## 2. Tests

```
pytest backend/tests
```

The Firebase tests are skipped unless the Firebase emulators are running. The emulators are a fake Firebase
on your computer; you do not need an account. You need Node.js and Java (firebase-tools 15 works with
Java 21; version 16 needs Java 25). Start the emulators from the `backend` folder, with the Python
environment active:

```
cd backend
npx firebase-tools@15 emulators:exec --project demo-cropdoctor "cd .. && pytest backend/tests"
```

## 3. Set up the real Firebase

1. Open https://console.firebase.google.com and create a project.
2. **Authentication** > Sign-in method: turn on **Phone** and **Anonymous** (for guests).
3. **Firestore Database** > Create database. Choose production mode and a location near Pakistan. The
   location cannot be changed later.
4. **Storage** > Get started. Copy the bucket name without `gs://`. If you skip this, everything works, but
   photos are never saved.
5. **Project settings** > Service accounts > Generate new private key. Keep this file outside the project
   folder. It gives full access to all data, so never upload or share it.
6. Put this in the `.env` file of the main folder:
   ```
   AUTH_MODE=firebase
   STORE_MODE=firestore
   FIREBASE_PROJECT_ID=your-project-id
   FIREBASE_STORAGE_BUCKET=your-bucket-name
   GOOGLE_APPLICATION_CREDENTIALS=C:\keys\cropdoctor-serviceAccount.json
   DEMO_MODE=false
   VISION_API_KEY=your-key
   VISION_MODEL=gemini-3.8-flash
   ```
   On Mac or Linux the file path looks like `/home/ali/keys/cropdoctor-serviceAccount.json`.
7. Start the server: `uvicorn backend.main:app`

Menu names in the Firebase console can change.

### Deploy the security rules and indexes

Do this before real users come. Without the indexes, history does not work.

```
npm install -g firebase-tools
firebase login
cd backend
firebase deploy --only firestore,storage --project your-project-id
```

The storage rules look into Firestore, so the tool may ask to grant a permission: answer yes. If you do not
use Storage, deploy with `--only firestore`. New indexes need a few minutes.

### Make somebody an expert or admin

The person must sign in to the app once. Then run, in the main folder:

```
python -m backend.set_role --phone +923001234567 --role expert
python -m backend.set_role --uid THE_UID --role admin
python -m backend.set_role --uid THE_UID --role expert --pause
python -m backend.set_role --uid THE_UID --role farmer
```

`--pause` gives this expert no new cases for now. `--role farmer` removes the role, and open cases go to
other experts. The person must sign in again after each change. Always use this script: changing the role in
another place does not update the list of experts.

### What may cost money

These may need the paid "Blaze" plan or have usage charges:
- **Phone login:** every SMS can cost money. Set a limit on SMS regions (Pakistan only) in the console.
- **Cloud Storage:** new projects may need the paid plan.
- **Firestore:** free up to a daily limit, then charged.
- The **Gemini API** and the **hosting** of this server have their own prices.

Please confirm on the official Firebase pricing page: https://firebase.google.com/pricing. Set a budget
alert in Google Cloud before you launch.

### Expert panel

Experts work at `https://YOUR-SERVER/panel`: they see assigned cases and photos, reply, and give their
own diagnosis. To give someone access:

1. Firebase console > Authentication > Sign-in method: switch on **Email/Password**. Under Users, add the
   expert's email with a strong password and copy the UID.
2. Run `python -m backend.set_role --uid THE_UID --role expert`.
3. Put the project's Web API key (Project settings) in `FIREBASE_WEB_API_KEY`. This key is public, not a secret.

In dev mode, `/panel` asks only for a test name.

### Expert-checked photos for training

`python -m backend.export_training OUTPUT_FOLDER` exports only photos with an expert's own diagnosis, from
farmers who agreed to training. Keep the folder private. If a farmer later withdraws consent or deletes
their data, export again and delete the old folder.

## 4. Docker

Build in the main folder, because the server needs `core/` and `data/`:

```
docker build -f backend/Dockerfile -t cropdoctor-api .
docker run --rm -p 8000:8000 -e AUTH_MODE=dev -e STORE_MODE=memory -e DEMO_MODE=true cropdoctor-api
```

For a real server, set the values of section 3 in the settings of your host. On Google Cloud Run you do not
need the service account file: give the Cloud Run service account access to Firestore, Storage and Firebase
Authentication. Also set `TRUSTED_PROXIES=1` there, otherwise all users seem to have one address and share
one limit.

## 5. Example requests

For the real server, use the Firebase ID token from the app in place of the `dev:` tokens. **Windows:** use
Git Bash for these commands, because PowerShell handles quotes differently.

```bash
API=http://127.0.0.1:8000
FARMER="Authorization: Bearer dev:ali:farmer"
EXPERT="Authorization: Bearer dev:drkhan:expert"
ADMIN="Authorization: Bearer dev:boss:admin"
JSON="Content-Type: application/json"

# Without login
curl $API/health
curl $API/crops
curl "$API/diseases?crop=tomato&lang=ur"

# Profile. In dev mode, an expert becomes known to the server with this first request.
curl -H "$EXPERT" $API/me
curl -H "$FARMER" $API/me
curl -X PUT -H "$FARMER" -H "$JSON" $API/me \
  -d '{"name":"Ali","district":"Peshawar","crops":["tomato"],"language":"ps","fcm_token":"optional"}'

# Diagnose. save_photo=true means that the farmer agrees to save the photo.
curl -H "$FARMER" -F photo=@leaf.jpg -F crop=tomato -F lang=en -F save_photo=true $API/diagnose
ID=copy-the-id-from-the-answer

curl -H "$FARMER" "$API/diagnoses?lang=en&limit=20"
curl -H "$FARMER" "$API/diagnoses/$ID?lang=ur"
curl -H "$FARMER" -o photo.jpg $API/diagnoses/$ID/photo

# Ask an expert. The request has the same id as the diagnosis.
curl -H "$FARMER" -H "$JSON" -d "{\"diagnosis_id\":\"$ID\",\"message\":\"Please help\"}" $API/expert-requests
curl -H "$EXPERT" $API/expert-requests
curl -H "$ADMIN" -H "$JSON" -d '{"expert_id":"drkhan"}' $API/expert-requests/$ID/assign
curl -H "$EXPERT" -H "$JSON" -d '{"message":"Remove the bad leaves","corrected_disease_id":null}' \
  $API/expert-requests/$ID/reply

curl -H "$FARMER" -H "$JSON" -d "{\"diagnosis_id\":\"$ID\",\"correct\":true,\"comment\":\"\"}" $API/feedback

# Delete one diagnosis, or the whole account
curl -X DELETE -H "$FARMER" $API/diagnoses/$ID
curl -X DELETE -H "$FARMER" $API/me
```

## 6. Firestore data

| Collection / document id | Fields |
|---|---|
| `users/{uid}` | `role`, `active` (experts), `name`, `district`, `crops`, `language`, `consent_photos`, `consent_training`, `fcm_token` |
| `diagnoses/{id}` | `id`, `uid`, `created_at`, `crop`, `status`, `disease_id`, `ai_suggestion` {`disease_id`, `other_possibilities`}, `confidence`, `severity`, `visible_signs` {`en`, `ur`, `ps`}, `is_sample`, `photo_saved`, `model` {`name`, `version`} |
| `expert_requests/{diagnosis id}` | `id`, `uid`, `crop`, `status`, `message`, `created_at`, `expert_id`, `reply`, `replied_at`, `corrected_disease_id` |
| `feedback/{diagnosis id}` | `id`, `uid`, `correct`, `comment`, `created_at` |

Photos are in Cloud Storage: `photos/{uid}/{diagnosis id}.jpg`.

- **`diseases` is not used in Firestore.** Disease data comes from `data/diseases.json`. This way it is
  checked by tests, every change can be reviewed in GitHub, and nobody can mark a chemical treatment as
  "verified" in the database by mistake. It also costs no database reads.
- **Guidance is not saved**, only the `disease_id`. The text is made for each request, so corrected data
  is used at once, also for old results.
- `ai_suggestion` holds the AI's guess when it was not sure. Farmers never see it; experts and admins do.
- The phone number is not copied here. It stays in Firebase Authentication.

## 7. Good to know

- **Weather** comes from Open-Meteo and is kept for one hour. The free service is for non-commercial use:
  check https://open-meteo.com/en/terms before launch.
- **Rate limits** are counted in memory, **per server process**. With 3 processes, a user can send up to 3
  times more, and a restart starts from zero. This is fine for the start. For strict limits, use one process
  or a shared store such as Redis.
- **One mobile network can share one address** between many farmers. If they get `rate_limited`, raise
  `DIAGNOSE_PER_MINUTE_IP` and `REQUESTS_PER_MINUTE`.
- **Role checks:** changes, and every request of an expert or admin, also ask Firebase if the login is still
  valid. Simple reads by farmers skip this, so a farmer who signed out everywhere can read their own data
  for up to one hour more.
- **Confidence** is the AI's own estimate. It is not measured accuracy.
- The Urdu and Pashto texts in `crops.json` and `messages.json` need a check by a native speaker.
- **Our own AI model:** set `MODEL_BACKEND=local` only after `training/release_check.py` released a crop. All
  other crops still use the AI service. For Docker, also copy `training/` and the model folder into the image
  and install `onnxruntime`.
