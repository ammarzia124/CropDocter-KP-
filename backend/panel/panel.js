"use strict";
// The login is kept in memory only, so closing the tab signs the expert out.
const $ = (id) => document.getElementById(id);
let config, session = null, photoUrl = null, openCase = null, allCases = [];

function show(text) { $("message").textContent = text || ""; $("message").hidden = !text; }

// Always textContent, never innerHTML: farmers' messages must not become code.
function add(parent, tag, text, options = {}) {
  const item = document.createElement(tag);
  if (text !== undefined && text !== null) item.textContent = text;
  Object.assign(item, options);
  parent.append(item);
  return item;
}

// --- Login ---
async function google(url, body) {
  const answer = await fetch(`${url}?key=${encodeURIComponent(config.api_key)}`, { method: "POST", body });
  if (!answer.ok) throw new Error("Sign in failed. Check your email and password.");
  return answer.json();
}

async function signIn(form) {
  if (config.dev_login) {
    session = { token: `dev:${form.uid.value}:expert` };
  } else {
    const found = await google("https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword",
      JSON.stringify({ email: form.email.value, password: form.password.value, returnSecureToken: true }));
    session = { token: found.idToken, refresh: found.refreshToken };
  }
  const me = await (await api("/me")).json();
  if (me.role !== "expert") {
    session = null;
    throw new Error("This account is not an expert account.");
  }
}

async function renew() { // Firebase logins last one hour
  const found = await google("https://securetoken.googleapis.com/v1/token",
    new URLSearchParams({ grant_type: "refresh_token", refresh_token: session.refresh }));
  session = { token: found.id_token, refresh: found.refresh_token };
}

async function api(path, options = {}, again = true) {
  const answer = await fetch(path, {
    ...options, headers: { Authorization: `Bearer ${session.token}`, "Content-Type": "application/json" },
  });
  if (answer.status === 401 && again && session.refresh) {
    await renew();
    return api(path, options, false);
  }
  if (!answer.ok) {
    const problem = await answer.json().catch(() => null);
    const error = new Error(problem?.error?.message || "The server did not answer. Try again.");
    error.status = answer.status;
    throw error;
  }
  return answer;
}

// --- Cases ---
async function loadCases() {
  const { expert_requests: cases } = await (await api("/expert-requests")).json();
  allCases = cases;
  for (const [id, list] of [["open", cases.filter((c) => c.status !== "answered")],
                            ["answered", cases.filter((c) => c.status === "answered")]]) {
    $(id).replaceChildren();
    if (!list.length) add($(id), "li", "None");
    for (const item of list) {
      const button = add(add($(id), "li"), "button",
        `${item.crop} · ${new Date(item.created_at).toLocaleString()}`, { onclick: () => run(() => showCase(item)) });
      button.setAttribute("aria-current", String(item.id === openCase));
    }
  }
}

async function showCase(item) {
  openCase = item.id;
  const [diagnosis, diseases] = await Promise.all([
    api(`/diagnoses/${item.diagnosis_id}`).then((r) => r.json()),
    api(`/diseases?crop=${encodeURIComponent(item.crop)}`).then((r) => r.json()),
  ]);
  const photo = diagnosis.photo_saved ? await (await api(`/diagnoses/${item.diagnosis_id}/photo`)).blob() : null;
  if (openCase !== item.id) return; // another case was opened while this one was loading
  await loadCases();

  const box = $("case");
  box.replaceChildren();
  if (photoUrl) URL.revokeObjectURL(photoUrl);
  photoUrl = photo && URL.createObjectURL(photo);
  if (photo) add(box, "img", null, { src: photoUrl, alt: "Farmer's plant photo" });
  else add(box, "p", "No photo: the farmer did not agree to save it. Ask for it in your reply.");

  const guess = diagnosis.ai_suggestion || {};
  const facts = add(box, "dl");
  for (const [name, value] of [
    ["Crop", item.crop], ["AI result", diagnosis.status.replaceAll("_", " ") + (diagnosis.is_sample ? " (SAMPLE, not real)" : "")],
    ["AI suggestion", guess.name || "none"],
    ["AI estimate", diagnosis.confidence === null ? "none" : `${Math.floor(diagnosis.confidence * 100 + 1e-6)}% (not measured accuracy)`],
    ["Severity", diagnosis.severity], ["Signs", diagnosis.visible_signs.join("; ") || "none"],
  ]) { add(facts, "dt", name); add(facts, "dd", value); }

  const earlier = allCases.filter((c) => c.farmer === item.farmer && c.id !== item.id);
  if (earlier.length) {
    add(box, "h2", "Other cases of this farmer (assigned to you)");
    const list = add(box, "ul");
    for (const other of earlier) {
      add(add(list, "li"), "button", `${other.crop} · ${new Date(other.created_at).toLocaleDateString()} · ${other.corrected_name || other.status}`,
        { onclick: () => run(() => showCase(other)) });
    }
  }

  add(box, "h2", "Farmer's message");
  add(box, "p", item.message || "(no message)", { className: "quote", dir: "auto" });
  if (item.status === "answered") {
    add(box, "h2", "Your reply");
    add(box, "p", item.reply, { className: "quote", dir: "auto" });
    add(box, "p", `Your diagnosis: ${item.corrected_name || "not given"}`);
    return;
  }

  const form = add(box, "form");
  const select = add(add(form, "label", "Your diagnosis"), "select");
  add(select, "option", "I cannot tell from this", { value: "" });
  for (const disease of diseases.diseases) {
    add(select, "option", disease.name + (disease.id === guess.disease_id ? " (same as AI)" : ""), { value: disease.id });
  }
  const text = add(add(form, "label", "Reply to the farmer (in their language)"), "textarea", null,
    { rows: 5, required: true, maxLength: 2000, dir: "auto" });
  const send = add(form, "button", "Send reply", { className: "primary" });
  form.onsubmit = (event) => {
    event.preventDefault();
    send.disabled = true;
    run(async () => {
      const saved = await (await api(`/expert-requests/${item.id}/reply`, {
        method: "POST", body: JSON.stringify({ message: text.value, corrected_disease_id: select.value || null }),
      })).json();
      await showCase(saved);
    }).finally(() => { send.disabled = false; });
  };
}

async function run(work) {
  show("");
  try { await work(); } catch (error) {
    show(error instanceof TypeError ? "No connection. Check your internet and try again." : error.message);
  }
}

function setView() {
  $("login").hidden = Boolean(session);
  $("panel").hidden = $("logout").hidden = !session;
}

$("login").onsubmit = (event) => {
  event.preventDefault();
  run(async () => {
    try { await signIn(event.target.elements); await loadCases(); }
    catch (error) { session = null; throw error; }
    finally { event.target.elements.password.value = ""; setView(); }
  });
};
$("logout").onclick = () => location.reload();
$("refresh").onclick = () => run(loadCases);
run(async () => {
  config = await (await fetch("/panel/config")).json();
  document.querySelectorAll("[data-dev]").forEach((e) => { e.hidden = !config.dev_login; });
  document.querySelectorAll("[data-real]").forEach((e) => { e.hidden = config.dev_login; });
  if (!config.dev_login && !config.api_key) show("The server setting FIREBASE_WEB_API_KEY is missing.");
});
