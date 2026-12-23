# Put the demo online

## 1. GitHub

1. Check that `.env` is **not** in the list when you run `git status`.
2. Create an empty repository on github.com, without a README.
3. In the project folder:
   ```
   git remote add origin https://github.com/YOUR-NAME/YOUR-REPO.git
   git push -u origin main
   ```
4. Open the repository in your browser. `.env` must not be there.

If a key was ever uploaded, delete that key in Google AI Studio and make a new one. Removing the
file is not enough, because GitHub keeps the history.

## 2. Streamlit Community Cloud

1. Go to share.streamlit.io and sign in with GitHub.
2. Choose **Create app** and deploy from GitHub.
3. Repository: yours. Branch: `main`. Main file: `app.py`.
4. In **Advanced settings**, choose Python 3.12 or newer and paste this into **Secrets**:
   ```toml
   VISION_API_KEY = "your-key"
   VISION_MODEL = "gemini-3.8-flash"
   DEMO_MODE = "false"
   EXPERT_WHATSAPP = "923XXXXXXXXX"
   ```
   Check the current model names first: https://ai.google.dev/gemini-api/docs/models
5. Click **Deploy** and wait for the link.

You can change secrets later in the app's **Settings > Secrets**.

## 3. Test on your phone

Open the link in a private tab. Do the whole flow in all 3 languages: choose a crop, add a photo,
see the result, press "Ask an Expert".

## 4. Protect your API key and your money

The link is public, so strangers can use your quota.

- Get the key from https://aistudio.google.com and use it for this app only.
- In Google Cloud Console, restrict the key to the Gemini (Generative Language) API.
- In Google Cloud Console, under **Quotas** for that API, lower the requests per day.
- If billing is on, add a budget alert. An alert only sends an email. It does **not** stop the
  spending, so the quota is the real limit.
- After the event, set `DEMO_MODE = "true"` or delete the key.

These menus change. Check Google's current pages if a name is different.

## 5. Five common errors

| Error | Fix |
|---|---|
| `ModuleNotFoundError` | `requirements.txt` must be in the main folder. Reboot the app. |
| `libGL.so.1` not found | Use `opencv-python-headless`, not `opencv-python`. |
| "The service is not ready yet" | Wrong or missing `VISION_API_KEY`, or wrong `VISION_MODEL`. Check Secrets and the app's logs. |
| Secrets error, or app will not start | Every value needs quotes: `NAME = "value"`. |
| Purple "Sample result" bar on the live app | `DEMO_MODE` is still on. Set it to `"false"`. |
