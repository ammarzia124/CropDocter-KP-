"""CropDoctor KP web demo.  Run:  streamlit run app.py"""
import os
from concurrent.futures import ThreadPoolExecutor
from html import escape
from urllib.parse import quote

import streamlit as st

from core import config, knowledge
from core.diagnosis import SAMPLE_CASES, diagnose
from core.i18n import LANGUAGES, RTL, text
from core.image_checks import check_image

CROP_ICONS = {"wheat": "🌾", "tomato": "🍅", "potato": "🥔"}
SEVERITY_ICONS = {"mild": "●○○", "moderate": "●●○", "severe": "●●●"}

st.set_page_config(page_title="CropDoctor KP", page_icon="🌱", layout="centered")


def load_secrets():
    """On Streamlit Cloud, settings come from the Secrets box."""
    try:
        for name in ("VISION_API_KEY", "VISION_MODEL", "DEMO_MODE", "EXPERT_WHATSAPP"):
            if name in st.secrets:
                os.environ[name] = str(st.secrets[name])
    except FileNotFoundError:
        pass  # no secrets file on your computer: .env is used instead


load_secrets()
state = st.session_state
for name, value in {"page": "home", "lang": "en", "crop": None, "photo": None,
                    "result": None, "job": None, "upload_id": 0}.items():
    state.setdefault(name, value)


def t(key):
    return text(key, state.lang)


def go(page, **changes):
    """Button callback: change values, then open a page."""
    for name, value in changes.items():
        state[name] = value
    state.page = page


@st.cache_resource
def workers():
    return ThreadPoolExecutor(max_workers=8)


def analyze():
    """Start the AI check in the background. Every photo is sent only once, even when the farmer
    taps twice or changes the language while waiting."""
    if state.job is None:
        state.job = workers().submit(diagnose, state.photo, state.crop,
                                     sample=state.get("sample") or "strong_match")
    go("result")


def try_again():
    if state.result is not None:  # a second tap must not start a second check
        go("result", result=None, job=None)
        analyze()


def new_photo():
    # A new upload_id gives an empty upload box instead of the old photo.
    go("photo", photo=None, result=None, job=None, upload_id=state.upload_id + 1)


# --- Look and feel ---

def style():
    rtl = state.lang in RTL
    font = {"ur": "'Noto Nastaliq Urdu'", "ps": "'Noto Naskh Arabic'"}.get(state.lang, "")
    family = f"{font}, sans-serif" if font else "inherit"
    line = {"ur": 2.3, "ps": 1.9}.get(state.lang, 1.5)
    font_import = (
        "@import url('https://fonts.googleapis.com/css2?family=Noto+Naskh+Arabic:wght@400;700"
        "&family=Noto+Nastaliq+Urdu:wght@400;700&display=swap');"
    )
    upload_text = t("upload_button").replace("\\", "").replace("'", "")
    st.html(f"""<style>
{font_import}
.stMainBlockContainer {{ max-width: 34rem; padding: 1.5rem 1rem 3rem; }}
.stMainBlockContainer {{ direction: {'rtl' if rtl else 'ltr'}; text-align: start; }}
.stMainBlockContainer :is(h1,h2,h3,p,li,label,button,div.card,div.note,footer),
[data-baseweb="popover"] li {{ font-family: {family}; line-height: {line}; }}
[data-testid="stIconMaterial"] {{ font-family: "Material Symbols Rounded" !important; }}
.stMainBlockContainer h1 {{ font-size: 2rem; padding: 0; color: #2E6B34; }}
.stMainBlockContainer h2 {{ font-size: 1.45rem; padding: 0; margin: 0; }}
.stMainBlockContainer :is(h1,h2), .stMainBlockContainer [data-testid="stHeading"] {{
  text-align: start; direction: inherit; width: 100%; }}
.stImage [data-testid="stElementToolbar"], [data-testid="stElementToolbar"] {{ display: none; }}
.stButton button, .stLinkButton a {{ min-height: 3.6rem; }}
.stButton button p, .stLinkButton a p {{ font-size: 1.15rem; font-weight: 700; }}
.st-key-lang_choice {{ direction: ltr; }}
.st-key-lang_choice button {{ min-height: 2.75rem; display: inline-flex; align-items: center; }}
.st-key-lang_choice button p {{ font-family: 'Noto Naskh Arabic', sans-serif; line-height: 1.6; }}
.card {{ background: #fff; border: 1px solid #DDD3BC; border-radius: 14px;
  padding: .8rem 1.1rem; margin: 0; }}
.card h3 {{ font-size: 1.1rem; margin: 0; padding: 0; color: #2E6B34; }}
.card ul {{ margin: .3rem 0 0; padding: 0; padding-inline-start: 1.3rem; }}
.card li {{ margin: 0 0 .35rem; }}
.card .big {{ font-size: 1.5rem; font-weight: 700; margin: 0; }}
.card p {{ margin: 0; }}
.note {{ border-radius: 12px; padding: .7rem 1rem; border-inline-start: 6px solid; }}
.warn {{ background: #FFF1D6; border-color: #A85B00; color: #4A2A00; font-weight: 700; }}
.info {{ background: #E8F1E4; border-color: #2E6B34; }}
.sample {{ background: #5A2A82; color: #fff; border-color: #2F0F4A; font-weight: 700; }}
footer {{ border-top: 1px solid #C9BC9C; padding-top: .8rem; margin-top: 1rem;
  font-size: .85rem; color: #4B4636; }}
[data-testid="stFileUploaderDropzone"] {{ min-height: 4.5rem; }}
[data-testid="stFileUploaderDropzoneInstructions"] {{ display: none; }}
[data-testid="stFileUploaderDropzone"] button {{ width: 100%; min-height: 3.6rem;
  font-size: 0; }}
[data-testid="stFileUploaderDropzone"] button * {{ display: none; }}
[data-testid="stFileUploaderDropzone"] button::after {{ content: '📷 {upload_text}';
  font-size: 1.15rem; font-weight: 700; font-family: {family}; line-height: {line}; }}
</style>""")


def note(message, kind="info"):
    st.html(f'<div class="note {kind}">{escape(message)}</div>')


def card(title, items):
    if items:
        rows = "".join(f"<li>{escape(item)}</li>" for item in items)
        st.html(f'<div class="card"><h3>{escape(title)}</h3><ul>{rows}</ul></div>')


def button(label, callback, *args, primary=False, icon="", **kwargs):
    st.button(f"{icon} {t(label)}".strip(), key=f"{state.page}_{label}", on_click=callback,
              args=args, kwargs=kwargs, width="stretch",
              type="primary" if primary else "secondary")


# --- Screens ---

def home():
    st.html(f"<p style='font-size:1.25rem;font-weight:700;margin:0'>{escape(t('tagline'))}</p>"
            f"<p style='margin:.6rem 0 0'>{escape(t('intro'))}</p>")
    button("start", go, "crop", primary=True, icon="🌱")


def choose_crop():
    st.header(t("choose_crop"), anchor=False)
    for crop in config.CROPS:
        button(f"crop_{crop}", pick_crop, crop, icon=CROP_ICONS[crop])
    button("back", go, "home")


def pick_crop(crop):
    state.crop = crop
    new_photo()


def add_photo():
    st.header(f"{CROP_ICONS[state.crop]} {t('photo_title')}", anchor=False)
    if state.photo is None:
        card(t(f"crop_{state.crop}"), [t("tip_light"), t("tip_close"), t("tip_steady")])
        file = st.file_uploader(t("photo_upload"), type=["jpg", "jpeg", "png", "webp"],
                                key=f"upload_{state.upload_id}")
        # The camera is behind a switch, so the browser asks for permission only when needed.
        if st.toggle(t("photo_camera"), key="use_camera"):
            file = st.camera_input(t("camera_label"), key=f"camera_{state.upload_id}") or file
        if file is not None:
            check = check_image(file.getvalue())
            if check.ok:
                state.photo = check.image
                st.rerun()
            note(t(f"photo_{check.reason}"), "warn")
    else:
        note(t("photo_ok"))
        st.image(state.photo, width="stretch", alt=t("photo_alt"))
        if config.demo_mode():
            st.selectbox(t("sample_choose"), SAMPLE_CASES, key="sample",
                         format_func=lambda case: t(f"sample_{case}"))
        button("analyze", analyze, primary=True, icon="🔍")
        button("another_photo", new_photo)
    note(t("privacy"))
    button("back", go, "crop")


def show_result():
    if state.result is None:
        with st.spinner(t("loading")):
            state.result = state.job.result()
    result = state.result

    if result.is_sample:
        note(t("sample_banner"), "sample")
    st.image(state.photo, width="stretch", alt=t("photo_alt"))

    if result.status == "error":
        message(t("error_title"), t(f"error_{result.error}"))
        button("try_again", try_again, primary=True)
    elif not result.can_show_guidance:
        message(t(f"{result.status}_title"), t(f"{result.status}_text"))
        if result.status == "crop_mismatch":
            button("change_crop", go, "crop", primary=True)
    else:
        guidance_cards(result)

    if result.can_show_guidance:
        button("ask_expert", go, "expert", primary=True, icon="💬")
        button("start_over", go, "crop")
    else:
        button("another_photo", new_photo, primary=result.status in ("uncertain", "not_a_plant"))
        button("ask_expert", go, "expert", icon="💬")


def message(title, body):
    st.html(f'<div class="card"><p class="big">{escape(title)}</p><p>{escape(body)}</p></div>')


def guidance_cards(result):
    guide = knowledge.get_safe_guidance(result.disease_id, state.lang)
    healthy = result.disease_id.endswith("_healthy")
    # int() rounds down, so 84.9% is never shown as 85%. round() first removes float noise.
    percent = int(round(result.confidence * 100, 6))
    rows = [f"<h3>{escape(t('likely_healthy' if healthy else 'likely_disease'))}</h3>",
            f'<p class="big">{escape(guide["name"])}</p>',
            f"<p>{escape(t('confidence'))}: <b>{escape(t('level_' + result.status))} "
            f"(<bdi>{percent}%</bdi>)</b></p>"]
    if not healthy:
        icon = SEVERITY_ICONS.get(result.severity, "")
        rows.append(f"<p>{escape(t('severity'))}: <b>{escape(t('severity_' + result.severity))}"
                    f"</b> <bdi aria-hidden='true'>{icon}</bdi></p>")
    st.html(f'<div class="card">{"".join(rows)}</div>')

    if result.status == "likely":
        note(t("confirm_note"), "warn")
    card(t("visible_signs"),
         knowledge.sign_texts(result.visible_signs, state.lang))
    card(t("healthy_signs" if healthy else "symptoms"), guide["symptoms"])
    card(t("what_to_do"), guide["organic_treatment"])
    card(t("prevention"), guide["prevention"])
    # Empty unless an agronomist has verified the record (see core/knowledge.py).
    for item in guide["chemical_treatment"]:
        card(t("chemical"), [f"{t('chemical_' + name)}: {item[name]}"
                             for name in knowledge.CHEMICAL_FIELDS] + [t("follow_label")])
    note(t("expert_warning"), "warn")


def ask_expert():
    st.header(f"💬 {t('ask_expert')}", anchor=False)
    number = config.expert_whatsapp()
    if number:
        result = state.result
        if result.can_show_guidance:
            disease = knowledge.get_safe_guidance(result.disease_id, state.lang)["name"]
        else:
            disease = t("expert_not_sure")
        body = t("expert_message").format(crop=t(f"crop_{state.crop}"), disease=disease)
        if result.is_sample:
            body = f"{t('expert_sample')}\n{body}"
        st.write(t("expert_intro"))
        note(t("expert_attach"), "warn")
        st.link_button(t("expert_open"), f"https://wa.me/{number}?text={quote(body)}",
                       type="primary", width="stretch")
    else:
        note(t("expert_soon"))
    button("back", go, "result")


style()
st.title("CropDoctor KP", anchor=False)
# Kept in its own variable, so changing the language never touches the photo or the result.
state.lang = st.segmented_control(
    text("language", state.lang), list(LANGUAGES), key="lang_choice", default=state.lang,
    format_func=LANGUAGES.get, required=True, label_visibility="collapsed",
    on_change=lambda: state.update(lang=state.lang_choice),
)
{"home": home, "crop": choose_crop, "photo": add_photo,
 "result": show_result, "expert": ask_expert}[state.page]()
st.html(f"<footer>{escape(t('footer'))}</footer>")
