# Testing

## Automatic tests

```
pytest
```
These use fake AI answers. They prove that the app and the safety rules work.
**They do not measure how often the AI is right.**

## Manual test table

Set `DEMO_MODE=false` and use a real API key. Use your own field photos where you can.
Rows marked "Checked" were run during development. All other rows are for you to fill in.

| # | Test | Steps | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|---|
| 1-3 | Wheat, 3 photos | Choose Wheat, add a photo of a known disease | Correct likely disease, or "not sure" | | |
| 4-6 | Tomato, 3 photos | Same with Tomato | Correct likely disease, or "not sure" | | |
| 7-9 | Potato, 3 photos | Same with Potato | Correct likely disease, or "not sure" | | |
| 10 | Healthy leaf | Add a clean leaf photo | "Healthy", no disease named | | |
| 11 | Blurry photo | Add a photo taken while moving | "This photo is not clear" | Checked with an artificially blurred leaf: rejected | Pass |
| 12 | Not a plant | Add a photo of a shoe or cup | "No plant found", no treatment | | |
| 13 | Wrong crop | Choose Wheat, add a tomato leaf | "Is this the right crop?", no treatment | | |
| 14 | 3 languages | Change language on the result screen | Text changes, photo and result stay | Checked in a phone-size browser with sample results | Pass |
| 15 | No internet | Turn internet off on the computer running the app | "Check your internet" | Checked with a blocked connection: `no_internet` | Pass |
| 16 | Slow internet | In Chrome DevTools choose "Slow 3G" | Loading message, then result or friendly error | | |
| 17 | Wrong API key | Put a wrong `VISION_API_KEY` | "The service is not ready yet" | Checked against the real Google API: `api_key` | Pass |
| 18 | Missing API key | Leave `VISION_API_KEY` empty | "The service is not ready yet" | Checked: `api_key` | Pass |
| 19 | Fake photo file | Rename a text file to `.jpg` and add it | "This file does not work" | Checked: `wrong_type` | Pass |

If the phone itself loses internet, Streamlit shows its own English "Connection error" message.
The photo must then be added again. The Android app will handle this better.

## How to calculate accuracy

Use only photos where an expert has confirmed the real disease. Write down two numbers:

- **Accuracy on answered photos** = correct answers / photos where the app gave an answer
- **Answer rate** = photos where the app gave an answer / all photos

Example: 12 photos, 3 "not sure", 9 answered, 7 correct. Accuracy on answered photos is 7/9 = 78%.
Answer rate is 9/12 = 75%. Always report both.

**10-15 photos are far too few for an accuracy claim.** With 7 correct out of 9, the true accuracy
could be anywhere from about 45% to 94%. Say "we tried it on 12 photos", not "78% accurate".
Also, the confidence percentage in the app is the AI's own guess. It is not accuracy.
