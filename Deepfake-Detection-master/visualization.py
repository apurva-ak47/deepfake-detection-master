# ============================================================
# visualization.py — All Charts and Visual Outputs
# ============================================================
# Color tokens MUST stay in sync with app.py's CSS variables:
#   REAL_COLOR  = "#3fb950"   (GitHub green)
#   FAKE_COLOR  = "#f85149"   (GitHub red)
#   ACCENT_BLUE = "#388bfd"   (GitHub blue)
#   BG_COLOR    = "#0d1117"
#   CARD_COLOR  = "#161b22"
#   BORDER      = "#30363d"
#   TEXT_COLOR  = "#e6edf3"
#   MUTED_COLOR = "#8b949e"
# ============================================================

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import networkx as nx
import torch
import torch.nn.functional as F
import cv2

# ── Unified palette (mirrors app.py CSS) ─────────────────────
REAL_COLOR  = "#3fb950"   # GitHub green
FAKE_COLOR  = "#f85149"   # GitHub red
ACCENT_BLUE = "#388bfd"   # GitHub blue
BG_COLOR    = "#0d1117"
CARD_COLOR  = "#161b22"
CARD2_COLOR = "#1c2128"
BORDER      = "#30363d"
TEXT_COLOR  = "#e6edf3"
MUTED_COLOR = "#8b949e"
GRID_COLOR  = "#21262d"

# ── Global rc params ─────────────────────────────────────────
plt.rcParams.update({
    "figure.facecolor"  : BG_COLOR,
    "axes.facecolor"    : CARD_COLOR,
    "axes.edgecolor"    : BORDER,
    "axes.labelcolor"   : MUTED_COLOR,
    "axes.labelsize"    : 9,
    "axes.titlesize"    : 11,
    "axes.titleweight"  : "bold",
    "axes.titlecolor"   : TEXT_COLOR,
    "axes.titlepad"     : 12,
    "xtick.color"       : MUTED_COLOR,
    "ytick.color"       : MUTED_COLOR,
    "xtick.labelsize"   : 7.5,
    "ytick.labelsize"   : 7.5,
    "text.color"        : TEXT_COLOR,
    "grid.color"        : GRID_COLOR,
    "grid.alpha"        : 0.3,
    "legend.framealpha" : 0.9,
    "legend.facecolor"  : CARD2_COLOR,
    "legend.edgecolor"  : BORDER,
    "legend.fontsize"   : 8,
    "figure.dpi"        : 110,
})


# ── 1. Frame Strip ───────────────────────────────────────────
def plot_frame_strip(frames, preds, max_show=12):
    show_frames = frames[:max_show]
    show_preds  = preds[:max_show]
    n = len(show_frames)

    fig, axes = plt.subplots(1, n, figsize=(n * 2.1, 3.2))
    fig.patch.set_facecolor(BG_COLOR)
    if n == 1:
        axes = [axes]

    for i, (frame, pred) in enumerate(zip(show_frames, show_preds)):
        ax    = axes[i]
        label = "FAKE" if pred == 1 else "REAL"
        color = FAKE_COLOR if pred == 1 else REAL_COLOR

        ax.imshow(frame)
        ax.axis("off")
        ax.set_title(f"F{i}\n{label}", color=color, fontsize=7.5,
                     fontweight="bold", pad=4)

        for spine in ax.spines.values():
            spine.set_visible(True)
            spine.set_edgecolor(color)
            spine.set_linewidth(2.5)

        ax.text(0.5, 0.04, label, transform=ax.transAxes,
                ha="center", va="bottom", fontsize=6.5, fontweight="bold",
                color=BG_COLOR,
                bbox=dict(facecolor=color, edgecolor="none",
                          boxstyle="round,pad=0.25", alpha=0.9))

    plt.tight_layout(pad=0.4)
    return fig


# ── 2. Confidence Bars ──────────────────────────────────────
def plot_confidence_bars(probs, preds):
    n          = len(probs)
    fake_probs = [p[1] * 100 for p in probs]
    colors     = [FAKE_COLOR if p == 1 else REAL_COLOR for p in preds]

    fig, ax = plt.subplots(figsize=(max(11, n * 0.65), 4.5))
    fig.patch.set_facecolor(BG_COLOR)

    bars = ax.bar(range(n), fake_probs, color=colors,
                  edgecolor="#ffffff15", linewidth=0.4, width=0.72, zorder=3)

    ax.axhline(y=50, color=MUTED_COLOR, linestyle="--",
               linewidth=1.1, label="Decision threshold (50%)", zorder=4)

    ax.set_xlabel("Frame Index", labelpad=8)
    ax.set_ylabel("P(Fake) %", labelpad=8)
    ax.set_title("Per-Frame Fake Probability")
    ax.set_xlim(-0.5, n - 0.5)
    ax.set_ylim(0, 115)
    ax.grid(axis="y", alpha=0.2, zorder=0)

    for bar, fp, pred in zip(bars, fake_probs, preds):
        ax.text(bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 1.5,
                "F" if pred == 1 else "R",
                ha="center", fontsize=6.5, fontweight="bold",
                color=TEXT_COLOR, zorder=5)

    real_p = mpatches.Patch(color=REAL_COLOR, label="REAL frame")
    fake_p = mpatches.Patch(color=FAKE_COLOR, label="FAKE frame")
    ax.legend(handles=[real_p, fake_p], loc="upper right")

    plt.tight_layout()
    return fig


# ── 3. GNN Graph ────────────────────────────────────────────
def plot_gnn_graph(features_np, preds, probs, knn_k=5):
    feats  = torch.tensor(features_np)
    n      = feats.size(0)
    norm   = F.normalize(feats, p=2, dim=1)
    sim    = torch.mm(norm, norm.t())
    sim.fill_diagonal_(-float("inf"))
    k_act  = min(knn_k, n - 1)
    _, top = sim.topk(k_act, dim=1)
    sim.fill_diagonal_(0)
    row = torch.arange(n).unsqueeze(1).expand(-1, k_act).reshape(-1)
    col = top.reshape(-1)

    G = nx.Graph()
    for i in range(n): G.add_node(i)
    edges_added = set()
    for i in range(row.size(0)):
        s, d = int(row[i]), int(col[i])
        if (min(s, d), max(s, d)) not in edges_added:
            G.add_edge(s, d, weight=float(sim[s, d]))
            edges_added.add((min(s, d), max(s, d)))

    node_colors = [FAKE_COLOR if preds[i] == 1 else REAL_COLOR for i in range(n)]
    node_labels = {
        i: f"F{i}\n{'FK' if preds[i]==1 else 'RE'}\n{max(probs[i])*100:.0f}%"
        for i in range(n)
    }

    fig, ax = plt.subplots(figsize=(8.5, 7.5))
    fig.patch.set_facecolor(BG_COLOR)
    ax.set_facecolor(BG_COLOR)

    pos = nx.spring_layout(G, seed=42, k=2.5)
    nx.draw_networkx_edges(G, pos, ax=ax, edge_color=ACCENT_BLUE,
                           width=1.5, alpha=0.45, arrows=False)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_color=node_colors,
                           node_size=1350, alpha=0.93,
                           linewidths=1.5, edgecolors="#ffffff25")
    nx.draw_networkx_labels(G, pos, labels=node_labels, ax=ax,
                            font_size=5.5, font_color="white",
                            font_weight="bold")

    real_p = mpatches.Patch(color=REAL_COLOR, label="REAL frame")
    fake_p = mpatches.Patch(color=FAKE_COLOR, label="FAKE frame")
    ax.legend(handles=[real_p, fake_p], loc="upper left")
    ax.set_title(f"k-NN Feature Graph  (k={knn_k})  ·  {n} nodes, {G.number_of_edges()} edges")
    ax.axis("off")
    plt.tight_layout()
    return fig


# ── 4. Similarity Heatmap ────────────────────────────────────
def plot_similarity_heatmap(features_np, knn_k=5):
    feats = torch.tensor(features_np)
    n     = feats.size(0)
    norm  = F.normalize(feats, p=2, dim=1)
    sim   = torch.mm(norm, norm.t()).numpy()
    np.fill_diagonal(sim, 0)

    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    fig.patch.set_facecolor(BG_COLOR)

    im   = ax.imshow(sim, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
    cbar = plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    plt.setp(cbar.ax.yaxis.get_ticklabels(), color=MUTED_COLOR)

    for i in range(n):
        row_sim    = sim[i].copy(); row_sim[i] = -1
        k_act      = min(knn_k, n - 1)
        kth        = np.sort(row_sim)[::-1][k_act - 1]
        for j in range(n):
            if sim[i, j] >= kth and i != j:
                ax.add_patch(plt.Rectangle(
                    (j - 0.5, i - 0.5), 1, 1,
                    fill=False, edgecolor=ACCENT_BLUE, linewidth=1.8
                ))

    ax.set_xticks(range(n))
    ax.set_yticks(range(n))
    ax.set_xticklabels([f"F{i}" for i in range(n)], fontsize=7, rotation=45)
    ax.set_yticklabels([f"F{i}" for i in range(n)], fontsize=7)
    ax.set_title("Cosine Similarity Matrix  ·  Blue outlines = k-NN edges")

    blue_p = mpatches.Patch(color=ACCENT_BLUE, label=f"Top-{knn_k} neighbours")
    ax.legend(handles=[blue_p], loc="upper right")

    plt.tight_layout()
    return fig


# ── 5. Voting Donut ──────────────────────────────────────────
def plot_voting_donut(real_count, fake_count):
    fig, ax = plt.subplots(figsize=(5.5, 5.5))
    fig.patch.set_facecolor(BG_COLOR)
    ax.set_facecolor(BG_COLOR)

    total  = real_count + fake_count
    sizes  = [real_count, fake_count]
    colors = [REAL_COLOR, FAKE_COLOR]
    labels = [f"REAL\n{real_count}", f"FAKE\n{fake_count}"]

    ax.pie(sizes, colors=colors, labels=labels, startangle=90,
           wedgeprops=dict(width=0.58, edgecolor=BG_COLOR, linewidth=4),
           textprops=dict(color=TEXT_COLOR, fontsize=10.5, fontweight="bold"))

    winner  = "REAL" if real_count >= fake_count else "FAKE"
    w_color = REAL_COLOR if winner == "REAL" else FAKE_COLOR
    ax.text(0, 0.12, winner,  ha="center", va="center",
            fontsize=19, fontweight="bold", color=w_color)
    ax.text(0, -0.18, f"{max(real_count, fake_count)}/{total}",
            ha="center", va="center", fontsize=11, color=MUTED_COLOR)
    ax.set_title("Frame Voting Distribution")
    plt.tight_layout()
    return fig


# ── 6. Confidence Gauge ──────────────────────────────────────
def plot_confidence_gauge(confidence, label):
    fig, ax = plt.subplots(figsize=(5.5, 4))
    fig.patch.set_facecolor(BG_COLOR)
    ax.set_facecolor(BG_COLOR)
    ax.axis("off")

    theta   = np.linspace(np.pi, 0, 300)
    r_outer = 1.0; r_inner = 0.58

    ax.fill_between(np.cos(theta)*r_outer, np.sin(theta)*r_outer,
                    np.cos(theta)*r_inner, np.sin(theta)*r_inner,
                    color=GRID_COLOR, zorder=1)

    fill_end   = np.pi - (confidence/100)*np.pi
    fill_theta = np.linspace(np.pi, fill_end, 300)
    color      = FAKE_COLOR if label == "FAKE" else REAL_COLOR

    ax.fill_between(np.cos(fill_theta)*r_outer, np.sin(fill_theta)*r_outer,
                    np.cos(fill_theta)*r_inner, np.sin(fill_theta)*r_inner,
                    color=color, zorder=2, alpha=0.92)

    mid_r = (r_outer + r_inner) / 2
    ax.plot(np.cos(fill_end)*mid_r, np.sin(fill_end)*mid_r,
            "o", color="white", markersize=7, zorder=3)

    ax.text(0,  0.13, f"{confidence:.1f}%", ha="center", va="center",
            fontsize=27, fontweight="bold", color=color)
    ax.text(0, -0.13, f"{label} VIDEO",     ha="center", va="center",
            fontsize=13, fontweight="bold", color=color)
    ax.text(0, -0.35, "Confidence Score",   ha="center", va="center",
            fontsize=9,  color=MUTED_COLOR)

    ax.set_xlim(-1.25, 1.25); ax.set_ylim(-0.55, 1.25)
    plt.tight_layout()
    return fig


# ── 7. Preprocessing Steps ───────────────────────────────────
def plot_preprocessing_steps(frame_rgb):
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.8))
    fig.patch.set_facecolor(BG_COLOR)

    titles = ["① Original Frame", "② Resized (224 × 224)", "③ Normalized (ImageNet)"]

    axes[0].imshow(frame_rgb)
    resized = cv2.resize(frame_rgb, (224, 224))
    axes[1].imshow(resized)
    norm_img = resized.astype(np.float32) / 255.0
    norm_img = (norm_img - np.array([0.485,0.456,0.406])) / np.array([0.229,0.224,0.225])
    norm_vis = (norm_img - norm_img.min()) / (norm_img.max() - norm_img.min())
    axes[2].imshow(norm_vis)

    for ax, title in zip(axes, titles):
        ax.axis("off")
        ax.set_title(title, color=TEXT_COLOR, fontsize=10, fontweight="bold", pad=8)
        for spine in ax.spines.values():
            spine.set_visible(True)
            spine.set_edgecolor(BORDER)
            spine.set_linewidth(1)

    plt.tight_layout(pad=0.6)
    return fig


# ── 8. Frame Timeline ────────────────────────────────────────
def plot_frame_timeline(frame_indices, preds, total_frames):
    fig, ax = plt.subplots(figsize=(13, 2.2))
    fig.patch.set_facecolor(BG_COLOR)

    ax.barh(0, total_frames, height=0.45, color=GRID_COLOR, edgecolor="none", zorder=1)
    for idx, pred in zip(frame_indices, preds):
        color = FAKE_COLOR if pred == 1 else REAL_COLOR
        ax.barh(0, 1, left=idx, height=0.45, color=color,
                edgecolor="none", zorder=2, alpha=0.88)

    ax.set_xlim(0, total_frames); ax.set_ylim(-0.6, 0.6)
    ax.set_xlabel("Frame Number", labelpad=6)
    ax.set_title(
        f"Temporal Sampling Timeline  ·  {len(frame_indices)} of {total_frames} frames sampled"
    )
    ax.set_yticks([])
    ax.grid(axis="x", alpha=0.2)

    real_p = mpatches.Patch(color=REAL_COLOR, label="REAL")
    fake_p = mpatches.Patch(color=FAKE_COLOR, label="FAKE")
    unsel  = mpatches.Patch(color=GRID_COLOR, label="Not sampled")
    ax.legend(handles=[real_p, fake_p, unsel], loc="upper right")

    plt.tight_layout()
    return fig
