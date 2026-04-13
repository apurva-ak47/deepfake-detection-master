# ============================================================
# DeepGuard — Deepfake Detection Dashboard
# ResNet50 + GraphSAGE GNN Ensemble
# Run: streamlit run app.py
# ============================================================

import os
import tempfile
import time
import numpy as np
import streamlit as st
import torch

# ------------------------------------------------------------
# PAGE CONFIG
# ------------------------------------------------------------
st.set_page_config(
    page_title="DeepGuard — Deepfake Detector",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============================================================
# DESIGN SYSTEM — Single source of truth for all colors
# These MUST match the constants in visualization.py
# ============================================================
# BG_COLOR    = "#0d1117"
# CARD_COLOR  = "#161b22"
# CARD2_COLOR = "#1c2128"
# BORDER      = "#30363d"
# TEXT        = "#e6edf3"
# MUTED       = "#8b949e"
# ACCENT_BLUE = "#388bfd"
# REAL_COLOR  = "#3fb950"   ← GitHub green (consistent with charts)
# FAKE_COLOR  = "#f85149"   ← GitHub red  (consistent with charts)
# WARN_YELLOW = "#d29922"

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

/* ── Background ── */
.stApp { background: #0d1117; }

/* ─────────────────────────────────────────────
   HERO BANNER
───────────────────────────────────────────── */
.dg-hero {
    background: linear-gradient(135deg, #161b22 0%, #1c2128 100%);
    border: 1px solid #30363d;
    border-radius: 16px;
    padding: 2.2rem 2.4rem 1.8rem;
    margin-bottom: 1.8rem;
    position: relative;
    overflow: hidden;
}
.dg-hero::before {
    content:'';
    position:absolute; top:-80px; right:-80px;
    width:260px; height:260px;
    background: radial-gradient(circle, rgba(56,139,253,0.10) 0%, transparent 70%);
    border-radius:50%;
}
.dg-hero-title {
    font-size: 2.2rem;
    font-weight: 700;
    background: linear-gradient(90deg, #388bfd 0%, #3fb950 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    margin: 0; line-height: 1.2;
}
.dg-hero-sub {
    color: #8b949e;
    font-size: 0.92rem;
    margin-top: 0.4rem;
    font-weight: 400;
}
.dg-badge {
    display: inline-flex; align-items: center; gap: 0.4rem;
    background: rgba(56,139,253,0.10);
    border: 1px solid rgba(56,139,253,0.28);
    color: #388bfd;
    font-size: 0.7rem; font-weight: 600;
    padding: 0.2rem 0.65rem;
    border-radius: 20px; margin-top: 1rem;
    text-transform: uppercase; letter-spacing: 0.6px;
}

/* ─────────────────────────────────────────────
   SECTION HEADERS
───────────────────────────────────────────── */
.dg-section {
    display: flex; align-items: center; gap: 0.7rem;
    margin: 2rem 0 0.9rem;
}
.dg-step-badge {
    background: #388bfd;
    color: #0d1117;
    font-size: 0.72rem; font-weight: 700;
    width: 26px; height: 26px;
    border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    flex-shrink: 0;
}
.dg-section h3 { color: #e6edf3; font-size: 1rem; font-weight: 600; margin: 0; }

/* ─────────────────────────────────────────────
   META INFO GRID
───────────────────────────────────────────── */
.dg-meta-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 0.7rem;
    margin: 1rem 0;
}
.dg-meta-card {
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 10px;
    padding: 0.8rem 1rem;
}
.dg-meta-key {
    color: #8b949e; font-size: 0.7rem;
    text-transform: uppercase; letter-spacing: 0.5px; font-weight: 500;
}
.dg-meta-val {
    color: #e6edf3; font-size: 1rem; font-weight: 600; margin-top: 0.15rem;
}

/* ─────────────────────────────────────────────
   RESULT SECTION — Formal Report Layout
───────────────────────────────────────────── */
.dg-report-header {
    display: flex; align-items: center; gap: 0.8rem;
    margin: 0 0 1.2rem;
}
.dg-report-icon {
    font-size: 2rem; line-height: 1;
}
.dg-report-title {
    font-size: 1.5rem; font-weight: 700; margin: 0;
}
.dg-report-sub {
    font-size: 0.82rem; margin-top: 0.15rem; font-weight: 400;
}

/* Fake result card */
.dg-result-fake {
    background: linear-gradient(135deg, rgba(248,81,73,0.12) 0%, rgba(248,81,73,0.04) 100%);
    border: 1.5px solid rgba(248,81,73,0.35);
    border-radius: 14px;
    padding: 1.6rem 2rem;
    margin: 1rem 0;
}
.dg-result-fake .dg-report-title  { color: #f85149; }
.dg-result-fake .dg-report-sub    { color: rgba(248,81,73,0.7); }

/* Real result card */
.dg-result-real {
    background: linear-gradient(135deg, rgba(63,185,80,0.12) 0%, rgba(63,185,80,0.04) 100%);
    border: 1.5px solid rgba(63,185,80,0.35);
    border-radius: 14px;
    padding: 1.6rem 2rem;
    margin: 1rem 0;
}
.dg-result-real .dg-report-title  { color: #3fb950; }
.dg-result-real .dg-report-sub    { color: rgba(63,185,80,0.7); }

/* ─────────────────────────────────────────────
   METRICS — Formal Analysis Table
───────────────────────────────────────────── */
.dg-metrics {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 0.8rem;
    margin: 1.2rem 0;
}
.dg-metric {
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 12px;
    padding: 1.1rem 1.2rem;
    text-align: center;
}
.dg-metric-val {
    font-size: 1.8rem; font-weight: 700; line-height: 1.1; margin-bottom: 0.2rem;
}
.dg-metric-lbl {
    color: #8b949e; font-size: 0.72rem;
    text-transform: uppercase; letter-spacing: 0.5px; font-weight: 500;
}
.col-fake    { color: #f85149; }
.col-real    { color: #3fb950; }
.col-neutral { color: #388bfd; }

/* ─────────────────────────────────────────────
   ANALYSIS SUMMARY TABLE
───────────────────────────────────────────── */
.dg-summary {
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 12px;
    overflow: hidden;
    margin: 1rem 0 1.5rem;
}
.dg-summary-row {
    display: flex;
    border-bottom: 1px solid #21262d;
    padding: 0.7rem 1.2rem;
    align-items: center;
}
.dg-summary-row:last-child { border-bottom: none; }
.dg-summary-key {
    color: #8b949e; font-size: 0.8rem;
    font-weight: 500; width: 220px; flex-shrink: 0;
}
.dg-summary-val {
    color: #e6edf3; font-size: 0.88rem; font-weight: 600;
}

/* ─────────────────────────────────────────────
   UPLOAD / BUTTON / TABS / PROGRESS
───────────────────────────────────────────── */
[data-testid="stFileUploader"] {
    border: 1.5px dashed #30363d !important;
    border-radius: 12px !important;
    background: rgba(22,27,34,0.5) !important;
}
[data-testid="stFileUploader"]:hover {
    border-color: rgba(56,139,253,0.4) !important;
}

.stButton > button {
    background: #388bfd !important;
    color: #0d1117 !important;
    font-weight: 600 !important;
    font-size: 0.9rem !important;
    border: none !important;
    border-radius: 8px !important;
    padding: 0.6rem 2rem !important;
    transition: all 0.2s !important;
    box-shadow: 0 2px 12px rgba(56,139,253,0.25) !important;
}
.stButton > button:hover {
    background: #58a6ff !important;
    transform: translateY(-1px) !important;
    box-shadow: 0 4px 18px rgba(56,139,253,0.4) !important;
}

[data-testid="stTabs"] button            { color: #8b949e !important; font-size: 0.85rem !important; }
[data-testid="stTabs"] button[aria-selected="true"] {
    color: #388bfd !important;
    border-bottom: 2px solid #388bfd !important;
}

[data-testid="stProgress"] > div        { background: #21262d !important; border-radius:8px !important;}
[data-testid="stProgress"] > div > div  { background: #388bfd !important; border-radius:8px !important;}

/* ─────────────────────────────────────────────
   SIDEBAR
───────────────────────────────────────────── */
[data-testid="stSidebar"]               { background: #0d1117 !important; border-right:1px solid #21262d !important; }
[data-testid="stSidebar"] label         { color: #8b949e !important; font-size: 0.8rem !important; }

.dg-model-card {
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 10px;
    padding: 1rem 1.1rem;
    margin-top: 0.5rem;
}
.dg-model-card .row      { margin: 0.4rem 0; }
.dg-model-card .mkey     { color: #8b949e; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.4px; }
.dg-model-card .mval     { color: #e6edf3; font-size: 0.88rem; font-weight: 600; margin-top: 0.05rem; }
.dg-model-card .mval-acc { color: #3fb950; font-size: 0.88rem; font-weight: 700; }

hr { border-color: #21262d !important; margin: 1.4rem 0 !important; }
.stSpinner > div { border-top-color: #388bfd !important; }
</style>
""", unsafe_allow_html=True)

# ------------------------------------------------------------
# FIND PROJECT DIRECTORY
# ------------------------------------------------------------
BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "best_model.pth")

# ------------------------------------------------------------
# IMPORTS
# ------------------------------------------------------------
from model import load_model
from inference import extract_frames, run_inference, compute_final_result, DEVICE
from visualization import (
    plot_frame_strip, plot_confidence_bars, plot_gnn_graph,
    plot_similarity_heatmap, plot_voting_donut, plot_confidence_gauge,
    plot_preprocessing_steps, plot_frame_timeline
)

# ------------------------------------------------------------
# HERO
# ------------------------------------------------------------
st.markdown("""
<div class="dg-hero">
    <div class="dg-hero-title">🛡️ DeepGuard</div>
    <div class="dg-hero-sub">AI-powered video authenticity analysis &nbsp;·&nbsp; ResNet-50 + GraphSAGE ensemble</div>
    <span class="dg-badge">🎯 Celeb-DF v2 &nbsp;·&nbsp; 95.20% Validation Accuracy</span>
</div>
""", unsafe_allow_html=True)

# ------------------------------------------------------------
# SIDEBAR
# ------------------------------------------------------------
with st.sidebar:
    st.markdown("### ⚙️ Settings")
    st.markdown("---")
    frame_skip = st.slider("Frame Skip Interval",   min_value=5,  max_value=30, value=10)
    batch_size = st.slider("Inference Batch Size",  min_value=4,  max_value=32, value=16)
    max_frames_vis = st.slider("Frames to Visualise", min_value=6, max_value=20, value=12)
    st.markdown("---")
    device_str = "GPU (CUDA)" if torch.cuda.is_available() else "CPU"
    st.markdown(f"""
<div class="dg-model-card">
    <div class="row"><div class="mkey">Architecture</div><div class="mval">ResNet-50 + GraphSAGE (k=5)</div></div>
    <div class="row"><div class="mkey">Dataset</div><div class="mval">Celeb-DF v2</div></div>
    <div class="row"><div class="mkey">Accuracy</div><div class="mval-acc">95.20%</div></div>
    <div class="row"><div class="mkey">Device</div><div class="mval">{device_str}</div></div>
</div>""", unsafe_allow_html=True)

# ------------------------------------------------------------
# LOAD MODEL
# ------------------------------------------------------------
@st.cache_resource
def get_model():
    if not os.path.exists(MODEL_PATH):
        return None
    try:
        return load_model(MODEL_PATH, DEVICE)
    except Exception as e:
        return str(e)

with st.spinner("Initialising model..."):
    model = get_model()

if model is None:
    st.error(f"❌  Model file not found at `{MODEL_PATH}`"); st.stop()
elif isinstance(model, str):
    st.error("❌  Model failed to load"); st.code(model); st.stop()
else:
    st.success("✅  Model loaded successfully")

st.markdown("---")

# ------------------------------------------------------------
# UPLOAD
# ------------------------------------------------------------
st.markdown("""
<div class="dg-section">
    <div class="dg-step-badge">↑</div>
    <h3>Upload Video</h3>
</div>""", unsafe_allow_html=True)

uploaded = st.file_uploader("Drag & drop or click to browse — MP4, AVI, MOV, MKV",
                             type=["mp4","avi","mov","mkv"])

if uploaded is None:
    st.info("No video selected. Upload a file to begin analysis.")
    st.stop()

col_btn, _ = st.columns([1, 4])
with col_btn:
    run_btn = st.button("🔍  Run Analysis", use_container_width=True)

if not run_btn:
    st.stop()

# ------------------------------------------------------------
# SAVE TEMP
# ------------------------------------------------------------
with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as tmp:
    tmp.write(uploaded.read())
    video_path = tmp.name

# ------------------------------------------------------------
# STEP 1 — FRAME EXTRACTION
# ------------------------------------------------------------
st.markdown("""<div class="dg-section">
    <div class="dg-step-badge">1</div><h3>Frame Extraction</h3>
</div>""", unsafe_allow_html=True)

with st.spinner("Extracting frames..."):
    frames, meta = extract_frames(video_path, frame_skip)

st.markdown(f"""
<div class="dg-meta-grid">
    <div class="dg-meta-card"><div class="dg-meta-key">Total Frames</div><div class="dg-meta-val">{meta['total_frames']}</div></div>
    <div class="dg-meta-card"><div class="dg-meta-key">Frame Rate</div><div class="dg-meta-val">{meta['fps']} fps</div></div>
    <div class="dg-meta-card"><div class="dg-meta-key">Duration</div><div class="dg-meta-val">{meta['duration']} s</div></div>
    <div class="dg-meta-card"><div class="dg-meta-key">Resolution</div><div class="dg-meta-val">{meta['resolution']}</div></div>
    <div class="dg-meta-card"><div class="dg-meta-key">Frame Skip</div><div class="dg-meta-val">Every {meta['frame_skip']} frames</div></div>
    <div class="dg-meta-card"><div class="dg-meta-key">Sampled Frames</div><div class="dg-meta-val">{meta['selected_frames']}</div></div>
</div>""", unsafe_allow_html=True)

fig = plot_frame_timeline(meta["frame_indices"], [0]*len(frames), meta["total_frames"])
st.pyplot(fig, use_container_width=True)

# ------------------------------------------------------------
# STEP 2 — PREPROCESSING
# ------------------------------------------------------------
st.markdown("""<div class="dg-section">
    <div class="dg-step-badge">2</div><h3>Preprocessing Pipeline</h3>
</div>""", unsafe_allow_html=True)

fig = plot_preprocessing_steps(frames[len(frames)//2])
st.pyplot(fig, use_container_width=True)

# ------------------------------------------------------------
# STEP 3 — INFERENCE
# ------------------------------------------------------------
st.markdown("""<div class="dg-section">
    <div class="dg-step-badge">3</div><h3>Model Inference</h3>
</div>""", unsafe_allow_html=True)

progress = st.progress(0)
def update_progress(p): progress.progress(p)

start = time.time()
probs, features = run_inference(model, frames, batch_size, update_progress)
elapsed = time.time() - start

st.success(f"✅  Inference completed in **{elapsed:.2f} s** across **{len(frames)} frames**")

# ------------------------------------------------------------
# RESULTS — Formal Report
# ------------------------------------------------------------
result     = compute_final_result(probs)
label      = result["final_label"]
confidence = result["confidence"]

st.markdown("---")
st.markdown("""<div class="dg-section">
    <div class="dg-step-badge">4</div><h3>Detection Report</h3>
</div>""", unsafe_allow_html=True)

# ── Primary verdict card ──
if label == "FAKE":
    st.markdown(f"""
    <div class="dg-result-fake">
        <div class="dg-report-header">
            <div class="dg-report-icon">🔴</div>
            <div>
                <div class="dg-report-title">Deepfake Detected</div>
                <div class="dg-report-sub">
                    Majority classification: FAKE &nbsp;·&nbsp; Confidence: {confidence:.2f}%
                </div>
            </div>
        </div>
    </div>""", unsafe_allow_html=True)
else:
    st.markdown(f"""
    <div class="dg-result-real">
        <div class="dg-report-header">
            <div class="dg-report-icon">🟢</div>
            <div>
                <div class="dg-report-title">Authentic Video</div>
                <div class="dg-report-sub">
                    Majority classification: REAL &nbsp;·&nbsp; Confidence: {confidence:.2f}%
                </div>
            </div>
        </div>
    </div>""", unsafe_allow_html=True)

# ── Metric cards ──
fake_pct = round(result['fake_count'] / result['total'] * 100, 1)
real_pct = round(result['real_count'] / result['total'] * 100, 1)

st.markdown(f"""
<div class="dg-metrics">
    <div class="dg-metric">
        <div class="dg-metric-val col-fake">{result['fake_count']}</div>
        <div class="dg-metric-lbl">Fake Frames</div>
    </div>
    <div class="dg-metric">
        <div class="dg-metric-val col-real">{result['real_count']}</div>
        <div class="dg-metric-lbl">Real Frames</div>
    </div>
    <div class="dg-metric">
        <div class="dg-metric-val col-neutral">{result['total']}</div>
        <div class="dg-metric-lbl">Frames Analysed</div>
    </div>
    <div class="dg-metric">
        <div class="dg-metric-val {'col-fake' if label=='FAKE' else 'col-real'}">{confidence:.1f}%</div>
        <div class="dg-metric-lbl">Confidence</div>
    </div>
</div>""", unsafe_allow_html=True)

# ── Structured summary table ──
st.markdown(f"""
<div class="dg-summary">
    <div class="dg-summary-row">
        <div class="dg-summary-key">Final Classification</div>
        <div class="dg-summary-val">{'🔴  FAKE' if label == 'FAKE' else '🟢  REAL'}</div>
    </div>
    <div class="dg-summary-row">
        <div class="dg-summary-key">Confidence Score</div>
        <div class="dg-summary-val">{confidence:.2f}%</div>
    </div>
    <div class="dg-summary-row">
        <div class="dg-summary-key">Fake Frame Ratio</div>
        <div class="dg-summary-val">{result['fake_count']} / {result['total']} &nbsp;({fake_pct}%)</div>
    </div>
    <div class="dg-summary-row">
        <div class="dg-summary-key">Real Frame Ratio</div>
        <div class="dg-summary-val">{result['real_count']} / {result['total']} &nbsp;({real_pct}%)</div>
    </div>
    <div class="dg-summary-row">
        <div class="dg-summary-key">Avg. Fake Probability</div>
        <div class="dg-summary-val">{result['avg_fake_conf']:.2f}%</div>
    </div>
    <div class="dg-summary-row">
        <div class="dg-summary-key">Avg. Real Probability</div>
        <div class="dg-summary-val">{result['avg_real_conf']:.2f}%</div>
    </div>
    <div class="dg-summary-row">
        <div class="dg-summary-key">Inference Duration</div>
        <div class="dg-summary-val">{elapsed:.2f} s over {len(frames)} frames</div>
    </div>
    <div class="dg-summary-row">
        <div class="dg-summary-key">Compute Device</div>
        <div class="dg-summary-val">{'GPU (CUDA)' if torch.cuda.is_available() else 'CPU'}</div>
    </div>
</div>""", unsafe_allow_html=True)

# ------------------------------------------------------------
# VISUAL ANALYSIS TABS
# ------------------------------------------------------------
st.markdown("---")
st.markdown("""<div class="dg-section">
    <div class="dg-step-badge">5</div><h3>Visual Analysis</h3>
</div>""", unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "🎞  Frame Strip",
    "📊  Confidence",
    "🕸  Graph",
    "🌡  Similarity",
    "🗳  Voting"
])

with tab1:
    st.caption("Per-frame classification overlaid on extracted video frames.")
    st.pyplot(plot_frame_strip(frames, result["per_frame_preds"], max_frames_vis),
              use_container_width=True)

with tab2:
    st.caption("P(Fake) probability per sampled frame. Bars above 50% are classified as FAKE.")
    st.pyplot(plot_confidence_bars(result["per_frame_probs"], result["per_frame_preds"]),
              use_container_width=True)

with tab3:
    st.caption("k-NN feature graph (k=5). Nodes coloured by per-frame classification.")
    feat_batch = features[0]
    n_show     = min(16, len(feat_batch))
    st.pyplot(plot_gnn_graph(feat_batch[:n_show],
                             result["per_frame_preds"][:n_show],
                             result["per_frame_probs"][:n_show]),
              use_container_width=True)

with tab4:
    st.caption("Cosine similarity matrix of frame feature vectors. Blue outlines = k-NN edges.")
    feat_batch = features[0]
    n_show     = min(16, len(feat_batch))
    st.pyplot(plot_similarity_heatmap(feat_batch[:n_show]),
              use_container_width=True)

with tab5:
    st.caption("Voting distribution and confidence gauge for the final sequence classification.")
    colA, colB = st.columns(2)
    with colA:
        st.pyplot(plot_voting_donut(result["real_count"], result["fake_count"]),
                  use_container_width=True)
    with colB:
        st.pyplot(plot_confidence_gauge(confidence, label),
                  use_container_width=True)

# ------------------------------------------------------------
# CLEANUP
# ------------------------------------------------------------
os.remove(video_path)