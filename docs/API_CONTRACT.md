# API contract (backend <-> Android app)

JSON everywhere, UTF-8. `lang` is `en`, `ur` or `ps` (default `en`). Times are ISO 8601 UTC.

**Login:** private endpoints need `Authorization: Bearer <Firebase ID token>`. Guests use Firebase
*anonymous* login, so they also have a token. Role comes from the token's custom claim `role`
(`farmer` default, `expert`, `admin`), checked on the server only.

**Errors:** `{"error": {"code": "...", "message": "short English text"}}`. The app translates by code.

| HTTP | codes |
|---|---|
| 401 / 403 / 404 | `unauthenticated` / `forbidden` / `not_found` (another user's item is also `not_found`) |
| 409 | `already_exists` |
| 422 | `invalid_request`, `crop_not_available`, and photo problems: `wrong_type`, `too_large`, `too_small`, `too_dark`, `too_bright`, `too_blurry` |
| 429 | `rate_limited` |
| 503 | AI problems from `core.diagnosis`: `no_internet`, `api_key`, `busy`, `setup`, `bad_response`, `service` |

## Public
- `GET /health` -> `{"status":"ok"}`
- `GET /crops` -> `{"crops":[{"id":"wheat","available":true,"name":{"en":"Wheat","ur":"گندم","ps":"غنم"}}]}`
  All 8 crops: wheat, tomato, potato (available), maize, onion, peach, citrus, chilli (available=false).
- `GET /diseases?crop=tomato&lang=ur` -> `{"diseases":[Guidance]}`

`Guidance` is exactly what `core.knowledge.get_safe_guidance()` returns:
`{"id","name","symptoms":[],"organic_treatment":[],"prevention":[],"chemical_treatment":[],"verified":false,"consult_expert":true}`

## Private
- `POST /diagnose` multipart: `photo` (file), `crop`, `lang`, `save_photo` (`true`/`false`, default false = consent),
  optional `request_id` (32 characters 0-9 a-f, new for each photo, the same on a retry: the saved result is
  returned and the AI is not called again) -> 200 `Diagnosis`
- `GET /diagnoses?lang=en&limit=20` -> `{"diagnoses":[Diagnosis]}` newest first, own only
- `GET /diagnoses/{id}?lang=en` -> `Diagnosis` (owner, assigned expert, admin)
- `GET /diagnoses/{id}/photo` -> image/jpeg (owner, assigned expert, admin), 404 if not saved
- `DELETE /diagnoses/{id}` -> 204, also deletes the photo and its expert request
- `POST /expert-requests` `{"diagnosis_id","message"}` -> 201 `ExpertRequest` (409 if one exists)
- `GET /expert-requests?lang=en` -> `{"expert_requests":[ExpertRequest]}`; farmer: own, expert: assigned, admin: all
- `POST /expert-requests/{id}/assign` `{"expert_id"}` (admin) -> 200 `ExpertRequest`
- `POST /expert-requests/{id}/reply` `{"message","corrected_disease_id":null}` (assigned expert) -> 200 `ExpertRequest`
- `POST /feedback` `{"diagnosis_id","correct":true,"comment":""}` -> 201 `{"id"}`
- `GET /me`, `PUT /me` -> `{"uid","role","name","phone","district","crops":[],"language","consent_photos":false,"consent_training":false}` (`uid`, `role`, `phone` read-only)
- `DELETE /me` -> 204, deletes profile, diagnoses, photos, requests, feedback and the Firebase login

`Diagnosis`:
```json
{"id":"","created_at":"","crop":"tomato","status":"strong_match|likely|uncertain|not_a_plant|crop_mismatch|expert_confirmed",
 "disease_id":null,"confidence":0.9,"severity":"mild|moderate|severe|unknown","visible_signs":["in lang"],
 "guidance":null,"is_sample":false,"photo_saved":false,"model":{"name":"","version":""}}
```
`guidance` is null unless status is `strong_match`, `likely` or `expert_confirmed`. `expert_confirmed` means that an
expert gave their own diagnosis: `disease_id` and `guidance` are the expert's, and `confidence` is null.
Items in `chemical_treatment` are `{"product","active_ingredient","dose","spray_interval","waiting_period_days","safety_equipment"}`. For the other statuses the server also
returns `disease_id: null`, so no app can show a treatment by mistake.

`ExpertRequest`:
```json
{"id":"","diagnosis_id":"","crop":"tomato","status":"waiting|assigned|answered","message":"","created_at":"",
 "expert_id":null,"reply":null,"replied_at":null,"corrected_disease_id":null,"corrected_name":null}
```
New requests go automatically to the active expert with the fewest open cases; if there is none, status
is `waiting` until an admin assigns one.

## Step 9 additions
- `GET /districts` (public) -> `{"districts":[{"id":"peshawar","name":{"en","ur","ps"}}]}`
- `GET /weather?district=peshawar` (public) -> `{"district","updated_at","forecast_until","alerts":[{"code","date","value"}]}`;
  codes: `rain`, `strong_wind`, `frost`, `extreme_heat`, `humid_disease_risk`. Text lives in the app and says "may increase risk".
- `GET /schedule?crop=wheat&sowing_date=2026-11-10&district=peshawar&lang=en` (public) ->
  `{"verified":false,"entries":[],"consult_expert":true}`; entries only from agronomist-verified records.
  Entry: `{"type":"fertilizer|spray","start_date","end_date","growth_stage","title","instructions",
  "chemical":null,"follow_label":false,"do_not_spray_dates":[],"weather_known":true}` (`weather_known` is per entry); for sprays `chemical` is
  `{"product","active_ingredient","dose","safety_equipment","waiting_period_days"}` and `follow_label` is true.
  The app must show all chemical fields, "Follow the product label", and a warning on `do_not_spray_dates`
  (or "check the weather first" when `weather_known` is false).
- `/weather` errors: 503 `weather_unavailable`; unknown district: 404 `not_found`.
- `PUT /me` also accepts `fcm_token` (write-only). Changing `consent_photos` from true to false deletes all saved photos.
