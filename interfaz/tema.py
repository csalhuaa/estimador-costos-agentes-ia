"""Visual system: compact one-screen dashboard (wide and tall windows only).

Neutral tones derive from ``currentColor``; status hues come from a per-theme palette
(``_PALETA``) so contrast holds in both Streamlit themes (.streamlit/config.toml).
"""

import streamlit as st

_CSS = """
<style>

:root {
  --ec-sans: 'Plus Jakarta Sans', -apple-system, 'Segoe UI', Roboto, sans-serif;
  --ec-mono: 'JetBrains Mono', ui-monospace, 'SF Mono', Menlo, monospace;
  --ec-line: color-mix(in srgb, currentColor 13%, transparent);
  --ec-soft: color-mix(in srgb, currentColor 4%, transparent);
  /* Vertical budget: everything below the tabs shares what is left of the window. */
  --ec-top: 196px;      /* top bar + chips + tabs */
  --ec-bottom: 18px;    /* breathing room at the bottom */
  --ec-gap: 1rem;
  --ec-kpi: 7.2rem;
  --ec-umbral: 4.6rem;
  --ec-h-full: max(330px, calc(100vh - var(--ec-top) - var(--ec-bottom)));
  --ec-h-panel: max(250px, calc(var(--ec-h-full) - var(--ec-kpi) - var(--ec-umbral) - 2.9 * var(--ec-gap)));
  --ec-h-asis: max(300px, calc(100vh - 188px));
}
.stApp, .stApp p, .stApp li, .stApp label, .stApp button, .stApp input,
.stApp h1, .stApp h2, .stApp h3, .stApp [data-testid="stMarkdownContainer"] {
  font-family: var(--ec-sans) !important;
}
.ec-num, .stApp code { font-family: var(--ec-mono) !important; font-variant-numeric: tabular-nums; }

/* ---------- Layout: one screen, minimal chrome ---------- */
[data-testid="stSidebar"], [data-testid="collapsedControl"] { display: none !important; }
footer { visibility: hidden; }
header[data-testid="stHeader"] { height: 2.4rem; background: transparent; }
.block-container { max-width: 1760px !important; padding: 2.4rem 1.6rem 0.6rem !important; }
[data-testid="stVerticalBlock"] { gap: var(--ec-gap); }
[data-testid="stHorizontalBlock"] { gap: var(--ec-gap) !important; }
[class*="st-key-ec"] [data-testid="stVerticalBlock"] { gap: 0.5rem; }

/* ---------- Panels: natural height by default (reflow, zoom, phones) ---------- */
[class*="st-key-ecp_"], [class*="st-key-ecf_"], [class*="st-key-ech_"],
[class*="st-key-eca_"], [class*="st-key-ecx_"] { flex: 0 0 auto !important; }
.st-key-ecv_scroll { font-size: 0.84rem; }
.st-key-ecv_scroll h1 { font-size: 1.15rem !important; } .st-key-ecv_scroll h2 { font-size: 1rem !important; } .st-key-ecv_scroll h3 { font-size: 0.92rem !important; }
.st-key-ecv_scroll table { font-size: 0.8rem; display: block; overflow-x: auto; }
/* charts keep a readable height when the panel does not stretch them */
[data-testid="stElementContainer"]:has([data-testid="stVegaLiteChart"]) { min-height: 270px; }

/* ---------- One-screen mode: only wide AND tall windows (no cut content at 200 % zoom) ---------- */
@media (min-width: 1100px) and (min-height: 720px) {
  [class*="st-key-ecp_"] { height: var(--ec-h-panel) !important; }
  [class*="st-key-ecf_"] { height: var(--ec-h-full) !important; }
  .st-key-ech_par { height: calc(var(--ec-h-full) * 0.52) !important; }
  .st-key-ech_est, .st-key-ech_avi { height: calc(var(--ec-h-full) * 0.48 - var(--ec-gap)) !important; }
  [class*="st-key-eca_"] { height: var(--ec-h-asis) !important; }
  [class*="st-key-ecx_"] { height: 10.6rem !important; }
  .st-key-ecv_prev { height: calc(var(--ec-h-full) - 10.6rem - var(--ec-gap)) !important; min-height: 0 !important; flex: 0 0 auto !important; overflow: hidden; }
  .st-key-ecv_scroll { flex: 1 1 0% !important; min-height: 0 !important; overflow-y: auto; padding-right: 0.5rem; }
  [class*="st-key-ecp_"], [class*="st-key-ecf_"], [class*="st-key-ech_"],
  [class*="st-key-eca_"], [class*="st-key-ecx_"] { min-height: 0 !important; overflow: hidden; }
  [class*="st-key-ecp_"] > *, [class*="st-key-ecf_"] > *, [class*="st-key-ech_"] > *,
  [class*="st-key-eca_"] > * { min-height: 0; }
  [data-testid="stElementContainer"]:has([data-testid="stVegaLiteChart"]) { min-height: 0; }
  .st-key-ecf_esc_tabla .ec-table td { padding-top: max(0.36rem, calc(4.3vh - 23px)); padding-bottom: max(0.36rem, calc(4.3vh - 23px)); }
  .st-key-ecf_val_tabla .ec-table td { padding-top: max(0.45rem, calc(3vh - 8px)); padding-bottom: max(0.45rem, calc(3vh - 8px)); }
  .st-key-eca_lista { max-height: calc(var(--ec-h-asis) - 2.6rem) !important; overflow-y: auto !important; }
  .st-key-ecq_cuerpo { height: calc(var(--ec-h-full) - 3.4rem) !important; overflow-y: auto !important; }
  .ec-step-card { min-height: max(9rem, calc((100vh - 470px) / 2)); }
    .ec-tscroll { overflow: auto; }
  .ec-tscroll.par { max-height: calc(var(--ec-h-full) * 0.52 - 4.6rem); }
  .ec-tscroll.est, .ec-tscroll.avi { max-height: calc(var(--ec-h-full) * 0.48 - var(--ec-gap) - 4.6rem); }
}
.ec-list { margin-bottom: 0.9rem; }
.stApp [data-testid="stElementContainer"]:has(> .stMarkdown style) { display: none; }

/* ---------- Top bar ---------- */
.ec-brand { display: flex; align-items: center; gap: 0.6rem; min-height: 2.6rem; }
.ec-logo {
  width: 2.1rem; height: 2.1rem; border-radius: 0.55rem; display: grid; place-items: center;
  background: var(--ec-blue-solid); color: #fff; flex-shrink: 0;
}
.ec-brand h1 { font-size: 1.05rem !important; font-weight: 650 !important; margin: 0 !important; padding: 0 !important; line-height: 1.15; }
.ec-brand small { display: block; font-size: 0.8rem; color: var(--ec-muted); }

/* ---------- File uploader: sober, modern drop zone ---------- */
[data-testid="stFileUploader"] > label { display: none; }
[data-testid="stFileUploaderDropzone"] {
  display: flex; align-items: center; gap: 0.75rem; min-height: 3.1rem;
  padding: 0.4rem 0.5rem 0.4rem 0.9rem !important; border-radius: 0.85rem;
  border: 1.5px dashed color-mix(in srgb, currentColor 22%, transparent) !important;
  background: color-mix(in srgb, var(--ec-blue) 3%, transparent) !important;
  transition: border-color .15s ease, background .15s ease;
}
[data-testid="stFileUploaderDropzone"]:hover {
  border-color: color-mix(in srgb, var(--ec-blue) 65%, transparent) !important;
  background: color-mix(in srgb, var(--ec-blue) 7%, transparent) !important;
}
/* empty state: icon + Spanish copy, button on the right */
[data-testid="stFileUploaderDropzone"]:has([data-testid="stFileUploaderDropzoneInstructions"])::before {
  content: "upload_file"; font-family: 'Material Symbols Rounded'; font-size: 1.45rem;
  color: var(--ec-blue); line-height: 1; order: 0;
}
[data-testid="stFileUploaderDropzoneInstructions"] { order: 1; flex: 1; }
[data-testid="stFileUploaderDropzoneInstructions"] span { font-size: 0 !important; }
[data-testid="stFileUploaderDropzoneInstructions"] span::before {
  content: "Arrastra tu libro Excel aquí"; display: block; font-size: 0.86rem; font-weight: 600; opacity: 0.9;
}
[data-testid="stFileUploaderDropzoneInstructions"] span::after {
  content: "Plantilla de 9 hojas · .xlsx"; display: block; font-size: 0.8rem; color: var(--ec-muted); margin-top: 0.05rem;
}
[data-testid="stFileUploaderDropzone"] > span { order: 2; }
[data-testid="stFileUploaderDropzone"] > span button {
  border-radius: 0.6rem !important; background: var(--ec-blue-solid) !important; color: #fff !important;
  border: none !important; padding: 0.35rem 0.9rem !important; min-height: 2.1rem;
}
[data-testid="stFileUploaderDropzone"] > span button:hover { filter: brightness(0.9); }
[data-testid="stFileUploaderDropzone"] > span button p { font-size: 0 !important; }
[data-testid="stFileUploaderDropzone"] > span button p::after { content: "Elegir archivo"; font-size: 0.82rem; font-weight: 600; }
/* loaded state: the file as a clean chip */
[data-testid="stFileUploaderDropzone"]:has([data-testid="stFileChips"]) {
  border-style: solid !important; background: var(--ec-soft) !important; padding-left: 0.5rem !important;
}
[data-testid="stFileChip"] {
  border: none !important; background: transparent !important; padding: 0 !important; gap: 0.6rem;
}
[data-testid="stFileChip"] > div:first-child {
  width: 2.2rem; height: 2.2rem; border-radius: 0.55rem; display: grid; place-items: center;
  background: color-mix(in srgb, var(--ec-pos) 14%, transparent); color: var(--ec-pos);
}
[data-testid="stFileChipName"] { font-weight: 600; font-size: 0.86rem; }

/* chips */
.ec-chips { display: flex; flex-wrap: wrap; gap: 0.35rem; align-items: center; margin: 0.1rem 0 0.2rem; }
.ec-chip {
  font-size: 0.8rem; padding: 0.18rem 0.55rem; border-radius: 99px;
  background: var(--ec-soft); border: 1px solid var(--ec-line); white-space: nowrap;
}
.ec-chip b { font-weight: 600; }

/* ---------- Tabs ---------- */
.stTabs [data-baseweb="tab-list"] { gap: 1.2rem; border-bottom: 1px solid var(--ec-line) !important; }
.stTabs [data-baseweb="tab"] { padding: 0.35rem 0.1rem !important; font-size: 0.86rem !important; }
.stTabs [data-baseweb="tab"] p { font-size: 0.86rem !important; }
.stTabs [data-baseweb="tab-panel"] { padding-top: 0.6rem !important; }
/* the active tab uses the themed blue: Streamlit's primary colour is a fill colour (white text), not a text colour on the dark page */
.stTabs [role="tab"][aria-selected="true"], .stTabs [role="tab"][aria-selected="true"] p { color: var(--ec-blue) !important; }

/* ---------- KPI tiles ---------- */
.ec-kpi {
  border: 1px solid var(--ec-line); border-radius: 0.7rem; padding: 0.65rem 0.85rem;
  background: var(--ec-soft); min-height: var(--ec-kpi); box-sizing: border-box;
  margin-bottom: calc(var(--ec-gap) * 0.9);
}
.ec-kpi .l { font-size: 0.8rem; color: var(--ec-muted); display: flex; gap: 0.1rem; align-items: center; flex-wrap: wrap; }
.ec-kpi .l .ec-i { margin-left: 0.25rem; }
.ec-kpi .v { font-family: var(--ec-mono); font-size: 1.45rem; font-weight: 600; letter-spacing: -0.02em; line-height: 1.25; margin-top: 0.15rem; }
.ec-kpi .s { font-size: 0.8rem; color: var(--ec-muted); margin-top: 0.05rem; }
.ec-kpi.pos .v { color: var(--ec-pos); }
.ec-kpi.neg .v { color: var(--ec-neg); }

/* verdict tile */
.ec-verdict {
  border-radius: 0.7rem; padding: 0.6rem 0.9rem; min-height: var(--ec-kpi); box-sizing: border-box;
  display: flex; gap: 0.75rem; align-items: center; border: 1px solid;
  margin-bottom: calc(var(--ec-gap) * 0.9);
}
.ec-verdict.pos { border-color: color-mix(in srgb, var(--ec-pos) 45%, transparent); background: color-mix(in srgb, var(--ec-pos) 10%, transparent); }
.ec-verdict.neg { border-color: color-mix(in srgb, var(--ec-neg) 45%, transparent); background: color-mix(in srgb, var(--ec-neg) 10%, transparent); }
.ec-verdict .ic { flex-shrink: 0; }
.ec-verdict.pos .ic { color: var(--ec-pos); }
.ec-verdict.neg .ic { color: var(--ec-neg); }
.ec-verdict .t { font-size: 1.12rem; font-weight: 650; line-height: 1.2; }
.ec-verdict .s { font-size: 0.8rem; color: var(--ec-muted); margin-top: 0.15rem; }
.ec-tag {
  display: inline-flex; align-items: center; gap: 0.3rem; font-size: 0.8rem; font-weight: 600; line-height: 1.35;
  padding: 0.15rem 0.6rem; border-radius: 99px; border: 1px solid currentColor; background: var(--ec-page); color: var(--ec-ink);
}
.ec-tag.ec-warn { color: var(--ec-warn); }
.ec-tagrow { display: flex; align-items: center; flex-wrap: wrap; gap: 0.3rem; margin-top: 0.4rem; }
.ec-tagrow .ec-i { margin-left: 0; }

/* ---------- Panels ---------- */
.ec-ph { padding-top: 3px; line-height: 1.5; min-height: 1.6rem; overflow: visible; display: flex; justify-content: space-between; align-items: baseline; gap: 0.5rem; margin-bottom: 0.1rem; }
.ec-ph .h { display: block; letter-spacing: normal !important; color: inherit; font-size: 0.9rem !important; font-weight: 600 !important; margin: 0 !important; padding: 0 !important; line-height: 1.45 !important; }
.ec-ph span { font-size: 0.8rem; color: var(--ec-muted); }
.ec-foot { font-size: 0.8rem; color: var(--ec-muted); margin-top: -0.2rem; }
.ec-foot b, .ec-range .lbl b { font-weight: 600; color: var(--ec-ink); }

/* threshold bullet */
.ec-bullet { position: relative; height: 0.7rem; border-radius: 99px; background: var(--ec-line); margin: 0.9rem 0 0.35rem; }
.ec-bullet .fill { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 99px; }
.ec-bullet .mark { position: absolute; top: -0.35rem; bottom: -0.35rem; width: 2px; background: currentColor; }
.ec-bullet .mark i { padding: 0 0.3rem; background: var(--ec-page); position: absolute; top: -1.15rem; transform: translateX(-50%); font-size: 0.8rem; font-style: normal; white-space: nowrap; color: var(--ec-muted); }
.ec-bullet-leg { display: flex; justify-content: space-between; font-size: 0.8rem; color: var(--ec-muted); }

/* status words */
.ec-pos { color: var(--ec-pos); } .ec-neg { color: var(--ec-neg); } .ec-warn { color: var(--ec-warn); }
.ec-svg { display: inline-block; vertical-align: -0.18em; flex-shrink: 0; }

/* ledger table */
.ec-table table { width: 100%; border-collapse: collapse; font-size: 0.82rem; }
.ec-table th { text-align: right; font-weight: 600; padding: 0.35rem 0.5rem; border-bottom: 1.5px solid color-mix(in srgb, currentColor 55%, transparent); }
.ec-table th:first-child, .ec-table td:first-child { text-align: left; padding-left: 0; }
.ec-table td { text-align: right; padding: 0.36rem 0.5rem; font-family: var(--ec-mono); font-variant-numeric: tabular-nums; border-bottom: 1px solid var(--ec-line); }
.ec-table td:first-child { font-family: var(--ec-sans); }
.ec-table tr.ec-total td { font-weight: 600; background: var(--ec-soft); }

/* ---------- Assistant ---------- */
.ec-hero { display: flex; gap: 0.9rem; align-items: center; padding: 0.2rem 0 0.1rem; }
.ec-hero .ic { width: 2.6rem; height: 2.6rem; border-radius: 0.8rem; display: grid; place-items: center; background: color-mix(in srgb, var(--ec-blue) 14%, transparent); color: var(--ec-blue); flex-shrink: 0; }
.ec-hero h2 { font-size: 1.15rem !important; font-weight: 650 !important; margin: 0 !important; padding: 0 !important; }
.ec-hero p { margin: 0.1rem 0 0; font-size: 0.84rem; color: var(--ec-muted); }
.ec-steps { display: flex; gap: 0.4rem; flex-wrap: wrap; margin-top: 0.2rem; }
.ec-step { font-size: 0.8rem; padding: 0.2rem 0.6rem; border-radius: 99px; border: 1px solid var(--ec-line); }
.ec-step.ok { border-color: color-mix(in srgb, var(--ec-blue) 50%, transparent); color: var(--ec-blue); }
.ec-step.need { border-color: color-mix(in srgb, var(--ec-warn) 60%, transparent); color: var(--ec-warn); }
.ec-step.bad { border-color: color-mix(in srgb, var(--ec-neg) 55%, transparent); color: var(--ec-neg); }
/* assistant: interactive cards */
.ec-wiz { display: flex; justify-content: space-between; align-items: center; gap: 1rem; flex-wrap: wrap; margin-bottom: 0.5rem; }
.ec-wiz h2 { letter-spacing: -0.01em; font-size: 1.25rem !important; font-weight: 650 !important; margin: 0 !important; padding: 0 !important; }
.ec-wiz p { margin: 0.15rem 0 0; font-size: 0.85rem; color: var(--ec-muted); }
.ec-steps2 { display: flex; align-items: center; gap: 0.4rem; }
.ec-steps2 i { width: 1.4rem; height: 1px; background: var(--ec-line); }
.ec-steps2 .s { font-size: 0.8rem; font-weight: 600; padding: 0.25rem 0.7rem; border-radius: 99px; border: 1px solid var(--ec-line); color: var(--ec-muted); }
.ec-steps2 .s.on { color: #fff; border-color: transparent; background: var(--ec-pos-solid); }
.ec-steps2 .s.on.need { background: var(--ec-warn-solid); } .ec-steps2 .s.on.bad { background: var(--ec-neg-solid); }

.st-key-eca_lista { height: auto !important; flex: 0 0 auto !important; padding: 0.15rem 0.35rem 0.3rem 0.1rem; }
.st-key-eca_lista *:not(input):not(textarea) { flex-shrink: 0 !important; }
.st-key-eca_lista [data-testid="stVerticalBlock"] { gap: 0.85rem !important; }
.st-key-eca_lista [data-testid="stHorizontalBlock"] { gap: 0.9rem !important; }
[class*="st-key-ecc_"] { padding: 0.95rem 1.05rem !important; }
.st-key-eca_lado { height: auto !important; }

[class*="st-key-ecc_"] {
  border-radius: 0.95rem !important; background: var(--ec-soft); border-left-width: 4px !important;
  transition: border-color .15s ease, box-shadow .15s ease, transform .15s ease; height: auto !important; min-height: auto !important;
}
[class*="st-key-ecc_"]:hover { box-shadow: 0 6px 18px -10px rgba(0,0,0,.25); }
@media (prefers-reduced-motion: no-preference) { [class*="st-key-ecc_"]:hover { transform: translateY(-1px); } [class*="st-key-ecl_"]:hover { transform: translateY(-2px); } }
[class*="st-key-ecc_ok_"] { border-left-color: var(--ec-pos) !important; }
[class*="st-key-ecc_own_"] { border-left-color: var(--ec-blue) !important; }
[class*="st-key-ecc_need_"] { border-left-color: var(--ec-warn) !important; background: color-mix(in srgb, var(--ec-warn) 6%, transparent); }
[class*="st-key-ecc_bad_"] { border-left-color: var(--ec-neg) !important; background: color-mix(in srgb, var(--ec-neg) 6%, transparent); }
[class*="st-key-ecc_"] [data-testid="stVerticalBlock"] { gap: 0.45rem !important; }
[class*="st-key-ecc_"] [data-testid="stNumberInputStepDown"], [class*="st-key-ecc_"] [data-testid="stNumberInputStepUp"] { display: none !important; }
[class*="st-key-ecc_"] [data-testid="stNumberInput"] input { font-family: var(--ec-mono) !important; font-size: 0.9rem !important; }
[class*="st-key-ecc_"] label p { font-size: 0.8rem !important; color: var(--ec-muted); }
[class*="st-key-ecc_"] [data-testid="stToggle"] label p, [class*="st-key-ecc_"] [data-testid="stCheckbox"] label p { font-size: 0.8rem !important; opacity: 0.85; }

.ec-card-h { display: flex; align-items: flex-start; gap: 0.7rem; margin-bottom: 0.6rem; }
.ec-card-h .t { flex: 1; min-width: 0; display: flex; flex-direction: column; line-height: 1.3; }
.ec-card-h .t b { font-size: 0.9rem; font-weight: 650; }
.ec-card-h .why { font-size: 0.8rem; color: var(--ec-warn); }
.ec-ic {
  font-family: 'Material Symbols Rounded' !important; font-size: 1.15rem; line-height: 1; flex-shrink: 0;
  width: 2rem; height: 2rem; border-radius: 0.6rem; display: grid; place-items: center;
  color: var(--ec-blue); background: color-mix(in srgb, var(--ec-blue) 12%, transparent);
}
.ec-big { font-family: var(--ec-mono); font-size: 1.4rem; font-weight: 600; letter-spacing: -0.02em; line-height: 1.25;
  margin: 0.1rem 0 0.55rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ec-big.txt { font-size: 1rem; }
.ec-range { margin-bottom: 0.45rem; }
.ec-card-f { font-size: 0.8rem; color: var(--ec-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.ec-range { padding: 0.35rem 0 0.1rem; }
.ec-range .bar { position: relative; height: 0.5rem; border-radius: 99px; background: var(--ec-line); }
.ec-range .span { position: absolute; top: 0; bottom: 0; border-radius: 99px; background: color-mix(in srgb, var(--ec-blue) 55%, transparent); }
.ec-range .pt { position: absolute; top: 50%; width: 0.95rem; height: 0.95rem; border-radius: 99px; transform: translate(-50%, -50%); background: var(--ec-blue); border: 2px solid var(--ec-page); box-shadow: 0 0 0 1px var(--ec-blue); }
.ec-range .lbl { display: flex; justify-content: space-between; margin-top: 0.45rem; font-size: 0.8rem; color: var(--ec-muted); }
.ec-range .lbl b { font-family: var(--ec-mono); font-size: 0.85rem; }

.ec-badge { display: inline-block; font-size: 0.8rem; font-weight: 600; padding: 0.18rem 0.55rem; border-radius: 99px; white-space: nowrap; flex-shrink: 0; }
.ec-badge.ok { color: var(--ec-pos); background: color-mix(in srgb, var(--ec-pos) 12%, transparent); }
.ec-badge.own { color: var(--ec-blue); background: color-mix(in srgb, var(--ec-blue) 12%, transparent); }
.ec-badge.need { color: var(--ec-warn); background: color-mix(in srgb, var(--ec-warn) 15%, transparent); }
.ec-badge.bad { color: var(--ec-neg); background: color-mix(in srgb, var(--ec-neg) 12%, transparent); white-space: normal; max-width: 9rem; text-align: right; }

.ec-prog { display: flex; align-items: center; gap: 0.8rem; }
.ec-prog b { display: block; font-size: 0.95rem; }
.ec-prog span { font-size: 0.8rem; color: var(--ec-muted); }
.ec-ring circle { transition: stroke-dasharray .4s ease; }
.ec-err { font-size: 0.8rem; color: var(--ec-neg); line-height: 1.5; }
.st-key-btn_confirmar button { min-height: 3rem; border-radius: 0.75rem !important; }
.st-key-btn_confirmar button p { font-size: 1rem !important; font-weight: 600; }
.st-key-ec_ctx [data-testid="stPopover"] button { min-height: 1.75rem !important; padding: 0.1rem 0.7rem !important; border-radius: 99px !important; }
.st-key-ec_ctx [data-testid="stPopover"] button p { font-size: 0.8rem !important; }
[data-testid="stSegmentedControl"] button p, [data-testid="stButtonGroup"] button p { font-size: 0.8rem !important; }
.ec-fix { font-size: 0.8rem; padding: 0.35rem 0; border-bottom: 1px solid var(--ec-line); }
.ec-fix code { font-size: 0.8rem; }

/* explanations */
.ec-reco { display: flex; gap: 0.45rem; align-items: flex-start; font-size: 0.8rem; line-height: 1.45;
  padding: 0.45rem 0.6rem; border-radius: 0.6rem; background: color-mix(in srgb, var(--ec-blue) 7%, transparent); }
.ec-reco > span:not(.ec-reco-ic), .ec-q, .ec-card-h .t { flex-shrink: 1 !important; min-width: 0; overflow-wrap: anywhere; }
.ec-reco.big { font-size: 0.86rem; padding: 0.8rem 0.9rem; }
.ec-reco-ic { font-family: 'Material Symbols Rounded' !important; font-size: 1.05rem; line-height: 1.2; color: var(--ec-warn); flex-shrink: 0; }
.ec-q { font-size: 0.8rem; color: var(--ec-muted); line-height: 1.45; }
.ec-conv { font-size: 0.8rem; padding: 0.25rem 0.55rem; border-radius: 0.5rem; display: inline-block;
  background: color-mix(in srgb, var(--ec-pos) 10%, transparent); color: var(--ec-pos); }
[class*="st-key-ecc_"] [data-testid="stPopover"] button, [class*="st-key-ecq_"] [data-testid="stPopover"] button {
  min-height: 1.7rem !important; padding: 0.05rem 0.6rem !important; border-radius: 99px !important; border-style: dashed !important; }
[class*="st-key-ecc_"] [data-testid="stPopover"] button p { font-size: 0.8rem !important; }

/* home: three options */
[class*="st-key-ecl_"] { border-radius: 1rem !important; min-height: 16rem; padding: 1.1rem 1.15rem !important; transition: transform .15s ease, box-shadow .15s ease, border-color .15s ease; }
[class*="st-key-ecl_"]:hover { box-shadow: 0 10px 28px -16px rgba(0,0,0,.35); border-color: color-mix(in srgb, var(--ec-blue) 45%, transparent) !important; }
[class*="st-key-ecl_"] { justify-content: space-between !important; }
.ec-opt { display: flex; flex-direction: column; gap: 0.35rem; }
.stApp .ec-opt h3 { font-size: 1.12rem !important; font-weight: 700 !important; margin: 0.4rem 0 0 !important; padding: 0 !important; line-height: 1.3; }
.ec-opt > span:not(.ec-opt-ic) { font-size: 0.84rem; color: var(--ec-muted); line-height: 1.45; }
.ec-opt-ic { font-family: 'Material Symbols Rounded' !important; font-size: 1.7rem; line-height: 1; width: 3.1rem; height: 3.1rem;
  border-radius: 0.9rem; display: grid; place-items: center; color: var(--ec-blue); background: color-mix(in srgb, var(--ec-blue) 12%, transparent); }
.st-key-ecl_form .ec-opt-ic { color: #fff; background: var(--ec-blue-solid); }
[data-testid="stMarkdownContainer"]:has(> .ec-opt-hint) { margin-bottom: 0 !important; }
.ec-opt-hint { min-height: 2.5rem; display: flex; align-items: center; justify-content: center; box-sizing: border-box; font-size: 0.85rem; color: var(--ec-blue); font-weight: 600; text-align: center; padding: 0.45rem; border-radius: 0.6rem; border: 1.5px dashed color-mix(in srgb, var(--ec-blue) 40%, transparent); }
.ec-or { display: flex; align-items: center; gap: 0.8rem; margin: 0.4rem auto 0; max-width: 22rem; color: var(--ec-muted); font-size: 0.8rem; }
.ec-or::before, .ec-or::after { content: ""; flex: 1; height: 1px; background: currentColor; opacity: 0.35; }

/* form wizard: COCOMO effort indicator */
.ec-effort { display: flex; align-items: center; gap: 0.9rem; padding: 0.7rem 0.9rem; border-radius: 0.9rem; border: 1px solid var(--ec-line); background: var(--ec-soft); }
.ec-effort .g { font-family: var(--ec-mono); font-size: 1.6rem; font-weight: 700; min-width: 5.2rem; text-align: center; }
.ec-effort b { display: block; font-size: 0.95rem; }
.ec-effort span { font-size: 0.8rem; color: var(--ec-muted); }
.ec-effort.ok .g { color: var(--ec-pos); } .ec-effort.pos .g { color: var(--ec-blue); } .ec-effort.bad .g { color: var(--ec-warn); }
[class*="st-key-ecq_f_"] [data-testid="stSlider"] { padding: 0 0.4rem; margin-top: 0.9rem; }
.ec-badge.pos { color: var(--ec-blue); background: color-mix(in srgb, var(--ec-blue) 12%, transparent); }

/* form wizard */
.ec-steps3 { display: flex; align-items: center; gap: 0.35rem; flex-wrap: wrap; }
.ec-steps3 i { width: 1.1rem; height: 1px; background: var(--ec-line); }
.ec-steps3 .s { display: inline-flex; align-items: center; gap: 0.35rem; font-size: 0.8rem; font-weight: 600; color: var(--ec-muted); }
.ec-steps3 .s .n { width: 1.6rem; height: 1.6rem; border-radius: 99px; display: grid; place-items: center; font-size: 0.8rem; border: 1.5px solid currentColor; }
.ec-steps3 .s.on { color: var(--ec-blue); }
.ec-steps3 .s.on .n { background: var(--ec-blue-solid); color: #fff; border-color: var(--ec-blue-solid); }
.ec-steps3 .s.done { color: var(--ec-pos); }
.ec-steps3 .s.done .n { background: var(--ec-pos-solid); color: #fff; border-color: var(--ec-pos-solid); }
.st-key-ecq_cuerpo { flex: 0 0 auto !important; padding: 0.1rem 0.35rem 0.3rem 0.1rem; }
.st-key-ecq_cuerpo *:not(input):not(textarea) { flex-shrink: 0 !important; }
.st-key-ecq_cuerpo [data-testid="stVerticalBlock"] { gap: 0.9rem !important; }
.st-key-ecq_cuerpo [data-testid="stHorizontalBlock"] { gap: 1rem !important; }
[class*="st-key-ecq_"]:not(.st-key-ecq_cuerpo) { padding: 1rem 1.1rem !important; }
[class*="st-key-ecq_"]:not(.st-key-ecq_cuerpo) [data-testid="stVerticalBlock"] { gap: 0.65rem !important; }
.st-key-ecq_cuerpo .ec-effort { margin-bottom: 0.35rem; }
.st-key-ecq_cuerpo [data-testid="stButtonGroup"] { margin: 0.2rem 0 0.35rem; }
.ec-conv { margin: 0.1rem 0 0.35rem; }
.ec-q { margin-top: 0.15rem; }
[class*="st-key-ecq_"]:not(.st-key-ecq_cuerpo) { border-radius: 0.95rem !important; background: var(--ec-soft); height: auto !important; }
[class*="st-key-ecq_"] [data-testid="stNumberInputStepDown"], [class*="st-key-ecq_"] [data-testid="stNumberInputStepUp"] { display: none !important; }
[class*="st-key-ecq_"] [data-testid="stNumberInput"] input { font-family: var(--ec-mono) !important; }
.ec-rv { display: grid; grid-template-columns: 1fr auto 4.2rem; gap: 0.8rem; align-items: center; padding: 0.55rem 0; border-bottom: 1px solid var(--ec-line); font-size: 0.86rem; }
.ec-rv b { font-family: var(--ec-mono); font-weight: 600; text-align: right; }
.ec-rv i { font-size: 0.8rem; color: var(--ec-muted); font-style: normal; text-align: right; }

/* "¿Por qué?" tab */
.ec-why-head { display: flex; gap: 0.9rem; align-items: flex-start; padding: 0.9rem 1rem; border-radius: 0.9rem; border: 1px solid; }
.ec-why-head.pos { border-color: color-mix(in srgb, var(--ec-pos) 40%, transparent); background: color-mix(in srgb, var(--ec-pos) 9%, transparent); }
.ec-why-head.neg { border-color: color-mix(in srgb, var(--ec-neg) 40%, transparent); background: color-mix(in srgb, var(--ec-neg) 9%, transparent); }
.ec-why-head.pos .ic { color: var(--ec-pos); } .ec-why-head.neg .ic { color: var(--ec-neg); }
.ec-why-head h2 { font-size: 1.12rem !important; font-weight: 700 !important; margin: 0 !important; padding: 0 !important; line-height: 1.3; }
.ec-why-head p { margin: 0.3rem 0 0; font-size: 0.86rem; line-height: 1.5; opacity: 0.85; }
.ec-bal { margin-top: 0.8rem; display: flex; flex-direction: column; gap: 0.45rem; }
.ec-bal .row { display: grid; grid-template-columns: 6.8rem 1fr 6.2rem; align-items: center; gap: 0.7rem; font-size: 0.8rem; }
.ec-bal .lbl { color: var(--ec-muted); }
.ec-bal .track { display: flex; height: 0.9rem; border-radius: 99px; overflow: hidden; background: var(--ec-line); gap: 2px; }
.ec-bal .track span { display: block; height: 100%; }
.ec-bal b { text-align: right; font-size: 0.88rem; }
.ec-bal .leg { display: flex; flex-wrap: wrap; gap: 0.3rem 0.9rem; margin-left: 7.5rem; font-size: 0.8rem; color: var(--ec-muted); }
.ec-bal .leg i { font-style: normal; display: inline-flex; align-items: center; gap: 0.3rem; }
.ec-bal .leg b { width: 0.6rem; height: 0.6rem; border-radius: 99px; display: inline-block; }
.ec-why-sure { height: 100%; box-sizing: border-box; padding: 0.9rem 1rem; border-radius: 0.9rem; border: 1px solid var(--ec-line); background: var(--ec-soft); }
.ec-why-sure .t, .ec-step-card .t { font-size: 0.8rem; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; color: var(--ec-muted); }
.ec-why-sure b { display: block; font-size: 1.25rem; margin: 0.2rem 0; }
.ec-why-sure.pos b { color: var(--ec-pos); } .ec-why-sure.neutro b { color: var(--ec-warn); }
.ec-why-sure p, .ec-step-card p { margin: 0; font-size: 0.82rem; line-height: 1.5; opacity: 0.85; }
.ec-step-card { margin-bottom: 0.85rem; padding: 0.85rem 0.95rem; border-radius: 0.9rem; border: 1px solid var(--ec-line); background: var(--ec-soft); border-left: 4px solid var(--ec-line); }
.ec-step-card.pos { border-left-color: var(--ec-pos); } .ec-step-card.neg { border-left-color: var(--ec-neg); }
.ec-step-card b { display: block; font-size: 1.2rem; margin: 0.15rem 0 0.3rem; }
.ec-step-card.pos b { color: var(--ec-pos); } .ec-step-card.neg b { color: var(--ec-neg); }
.st-key-ecw_pasos [data-testid="stVerticalBlock"] { gap: 0.8rem !important; }
/* fill tall screens: cards grow with the window, text scales gently */
.ec-step-card { box-sizing: border-box; }
.ec-step-card p, .ec-why-sure p, .ec-why-list div, .ec-why-head p { font-size: clamp(0.8rem, 1.45vh, 0.98rem) !important; }
.ec-step-card b { font-size: clamp(1.15rem, 2.3vh, 1.6rem) !important; }
.ec-why-head h2 { font-size: clamp(1.1rem, 2vh, 1.4rem) !important; }
.ec-bal .track { height: clamp(0.9rem, 1.6vh, 1.3rem); }
.ec-why-list { padding: 0.9rem 1rem; border-radius: 0.9rem; border: 1px solid var(--ec-line); background: var(--ec-soft); margin-bottom: 0.8rem; }
.ec-why-list h3 { font-size: 0.95rem !important; font-weight: 700 !important; margin: 0 0 0.45rem !important; padding: 0 !important; }
.ec-why-list div { display: flex; gap: 0.55rem; font-size: 0.83rem; line-height: 1.5; padding: 0.35rem 0; border-top: 1px solid var(--ec-line); }
.ec-why-list div:first-of-type { border-top: none; }
.ec-why-list > div > span { color: var(--ec-blue); font-weight: 700; flex-shrink: 0; }
.ec-why-list.rec { background: color-mix(in srgb, var(--ec-blue) 6%, transparent); border-color: color-mix(in srgb, var(--ec-blue) 25%, transparent); }

/* ⓘ hover/focus explanations */
.ec-i { position: relative; display: inline-grid; place-items: center; width: 1.25rem; height: 1.25rem; margin-left: 0.35rem;
  border-radius: 99px; font-size: 0.8rem; font-weight: 700; font-style: italic; font-family: Georgia, serif; cursor: help;
  color: var(--ec-blue); border: 1.5px solid color-mix(in srgb, var(--ec-blue) 65%, transparent); vertical-align: 0.05em;
  text-transform: none; letter-spacing: 0; flex-shrink: 0; }
.ec-i .ec-tipbox { display: none; position: absolute; z-index: 1000; top: calc(100% + 8px); left: 50%; transform: translateX(-50%);
  width: 17rem; max-width: calc(100vw - 2rem); padding: 0.65rem 0.75rem; border-radius: 0.6rem; font: 400 0.8rem/1.5 var(--ec-sans); font-style: normal;
  text-align: left; white-space: normal; color: #F5F7FA; background: #1F2937; border: 1px solid #4B5563; box-shadow: 0 10px 30px -10px rgba(0,0,0,.45); }
.ec-i.der .ec-tipbox { left: auto; right: -0.4rem; transform: none; }
.ec-i:hover .ec-tipbox, .ec-i:focus .ec-tipbox { display: block; }
@media (max-width: 700px) {
  /* on phones the tip spans the screen width instead of overflowing the card */
  .ec-i .ec-tipbox, .ec-i.der .ec-tipbox { position: fixed; left: 1rem; right: 1rem; width: auto; max-width: none; transform: none; }
}
/* tooltips must escape their cards */
.ec-kpi, .ec-verdict, [class*="st-key-ecp_"], .st-key-ec_umbral { overflow: visible !important; }
[data-testid="stMarkdownContainer"]:has(.ec-i) { overflow: visible !important; }
/* lift the hovered card above its neighbours so the tooltip is never covered */
[data-testid="stColumn"]:has(.ec-i:hover), [data-testid="stColumn"]:has(.ec-i:focus),
[data-testid="stElementContainer"]:has(.ec-i:hover), [data-testid="stElementContainer"]:has(.ec-i:focus),
[data-testid="stVerticalBlock"]:has(> * .ec-i:hover), [data-testid="stHorizontalBlock"]:has(.ec-i:hover),
[class*="st-key-ecp_"]:has(.ec-i:hover), .st-key-ec_umbral:has(.ec-i:hover) { position: relative; z-index: 999 !important; overflow: visible !important; }

/* download cards */
.ec-dl { display: grid; grid-template-columns: auto 1fr; column-gap: 0.75rem; row-gap: 0.05rem; align-items: center; }
.ec-dl .ec-dl-ic { grid-row: span 3; margin: 0 !important; }
.ec-dl-ic {
  font-family: 'Material Symbols Rounded' !important; font-size: 1.5rem; line-height: 1;
  width: 2.8rem; height: 2.8rem; font-size: 1.5rem !important; border-radius: 0.75rem; display: grid; place-items: center; margin-bottom: 0.45rem;
  color: var(--ec-blue); background: color-mix(in srgb, var(--ec-blue) 12%, transparent);
}
.ec-dl b { font-size: 0.92rem; }
.ec-dl span:not(.ec-dl-ic) { font-size: 0.8rem; color: var(--ec-muted); }
.ec-dl code { font-size: 0.8rem; justify-self: start; }
[class*="st-key-ecx_"] [data-testid="stVerticalBlock"] { justify-content: space-between; height: 100%; }

/* ---------- Landing ---------- */
.ec-land { text-align: center; padding: max(1.4rem, calc(9vh - 24px)) 0 1.4rem; }
.ec-land h2 { font-size: clamp(1.5rem, 2.6vw, 2.1rem) !important; font-weight: 700 !important; letter-spacing: -0.02em; line-height: 1.2; margin: 0 auto !important; max-width: 34ch; text-wrap: balance; }
.ec-land p { color: var(--ec-muted); font-size: 1rem; line-height: 1.55; margin: 0.9rem auto 0; max-width: 56ch; text-wrap: pretty; }
.ec-cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.9rem; margin: max(1.2rem, 5vh) 0 max(0.8rem, 3vh); }
.ec-card {
  border: 1px solid var(--ec-line); border-radius: 0.9rem; padding: 1.1rem 1.1rem; background: var(--ec-soft);
  min-height: max(7.5rem, 22vh); display: flex; flex-direction: column; justify-content: flex-end; text-align: left;
}
.ec-card .n {
  font-family: var(--ec-mono); font-size: 0.8rem; color: var(--ec-blue); font-weight: 600; margin-bottom: auto;
  width: 1.9rem; height: 1.9rem; border-radius: 0.55rem; display: grid; place-items: center;
  background: color-mix(in srgb, var(--ec-blue) 12%, transparent);
}
.ec-card b { display: block; font-size: 1rem; margin: 0.8rem 0 0.2rem; }
.ec-card span { font-size: 0.82rem; color: var(--ec-muted); }

/* ---------- Keyboard focus, long-text tables, hidden helper iframe ---------- */
.stApp :focus-visible, .ec-i:focus-visible, .ec-tscroll:focus-visible {
  outline: 3px solid var(--ec-focus) !important; outline-offset: 2px;
}
.ec-muted { color: var(--ec-muted); }
.ec-tscroll { overflow-x: auto; }
.ec-ttext { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
.ec-ttext th { position: sticky; top: 0; z-index: 1; background: var(--ec-page); text-align: left; font-weight: 600; padding: 0.4rem 0.6rem;
  border-bottom: 1.5px solid color-mix(in srgb, currentColor 55%, transparent); white-space: nowrap; }
.ec-ttext td { vertical-align: top; text-align: left; padding: 0.45rem 0.6rem; border-bottom: 1px solid var(--ec-line); line-height: 1.45; overflow-wrap: anywhere; }
.ec-ttext td.num { text-align: right; font-family: var(--ec-mono); font-variant-numeric: tabular-nums; white-space: nowrap; }
.ec-ttext td.nw { white-space: nowrap; }
.ec-ttext a { color: var(--ec-blue); text-decoration: underline; }
.ec-table { overflow-x: auto; }
[data-testid="stElementContainer"]:has(> iframe[height="0"]), [data-testid="stElementContainer"]:has(> [data-testid="stIFrame"]) { display: none; }

div[data-testid="stMetric"] { padding: 0.2rem 0; }
div[data-testid="stMetricValue"] > div { font-family: var(--ec-mono) !important; font-size: 1.35rem !important; }

@media (max-width: 900px) { .ec-cards { grid-template-columns: repeat(2, 1fr); } }
/* narrow windows / 200 % zoom: columns wrap instead of squeezing their content */
@media (max-width: 900px) {
  [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; }
  [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] { flex: 1 1 15rem !important; min-width: min(100%, 15rem) !important; }
}
@media (max-width: 700px) { .block-container { padding: 3rem 0.9rem 1rem !important; } .ec-bal .row { grid-template-columns: 5.2rem 1fr 5.2rem; } .ec-bal .leg { margin-left: 0; } }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; animation: none !important; } }
</style>
"""


# Status hues per theme. Every text colour keeps >= 4.5:1 on the page and on its own
# 6-15 % tint; *-solid are fills that carry white text (>= 4.5:1 in both themes).
_PALETA = {
    "light": {
        "color-scheme": "light", "--ec-page": "#F6F7F9", "--ec-ink": "#111827", "--ec-muted": "#4B5563",
        "--ec-pos": "#166534", "--ec-neg": "#991B1B", "--ec-warn": "#92400E", "--ec-blue": "#1D4ED8",
        "--ec-blue-solid": "#1D4ED8", "--ec-pos-solid": "#166534", "--ec-warn-solid": "#92400E",
        "--ec-neg-solid": "#B91C1C", "--ec-focus": "#1D4ED8",
    },
    "dark": {
        "color-scheme": "dark", "--ec-page": "#111418", "--ec-ink": "#E5E7EB", "--ec-muted": "#A1A8B3",
        "--ec-pos": "#4ADE80", "--ec-neg": "#F87171", "--ec-warn": "#FBBF24", "--ec-blue": "#8AB4FF",
        "--ec-blue-solid": "#3A6CDC", "--ec-pos-solid": "#166534", "--ec-warn-solid": "#92400E",
        "--ec-neg-solid": "#B91C1C", "--ec-focus": "#8AB4FF",
    },
}


def _tema_activo() -> str:
    try:
        return "dark" if getattr(st.context.theme, "type", None) == "dark" else "light"
    except Exception:  # noqa: BLE001 -- outside a running app
        return "light"


def aplicar_tema() -> None:
    """Inject the palette for the active theme and the shared stylesheet."""
    variables = "".join(f"{k}: {v}; " for k, v in _PALETA[_tema_activo()].items())
    st.markdown(f"<style>:root {{ {variables} }}</style>" + _CSS, unsafe_allow_html=True)
