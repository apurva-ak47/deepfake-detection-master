# ============================================================
# inference.py — Video Processing + Inference Pipeline
# ============================================================

import cv2
import torch
import torch.nn.functional as F
import numpy as np
from torchvision import transforms
from typing import List, Tuple, Dict

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

preprocess = transforms.Compose([
    transforms.ToPILImage(),
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406],
                         std =[0.229, 0.224, 0.225]),
])


def extract_frames(video_path: str, frame_skip: int = 10) -> Tuple[List, Dict]:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    total_fc = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps      = cap.get(cv2.CAP_PROP_FPS) or 25.0
    width    = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height   = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    metadata = {
        "total_frames" : total_fc,
        "fps"          : round(fps, 1),
        "duration"     : round(total_fc / fps, 2),
        "resolution"   : f"{width}×{height}",
        "frame_skip"   : frame_skip,
    }

    frames, frame_indices, idx = [], [], 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if idx % frame_skip == 0:
            frames.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            frame_indices.append(idx)
        idx += 1
    cap.release()

    metadata["selected_frames"] = len(frames)
    metadata["frame_indices"]   = frame_indices
    return frames, metadata


def run_inference(model, frames: List, batch_size: int = 16,
                  progress_callback=None) -> Tuple[np.ndarray, List]:
    all_probs    = []
    all_features = []
    total_batches = (len(frames) + batch_size - 1) // batch_size

    for i, start in enumerate(range(0, len(frames), batch_size)):
        batch   = frames[start: start + batch_size]
        tensors = torch.stack([preprocess(f) for f in batch]).to(DEVICE)

        with torch.no_grad():
            feats  = model.cnn(tensors)
            logits = model(tensors)
            probs  = F.softmax(logits, dim=1).cpu().numpy()

        all_probs.extend(probs)
        all_features.append(feats.cpu().numpy())

        if progress_callback:
            progress_callback((i + 1) / total_batches)

        del tensors, logits
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    return np.array(all_probs), all_features


def compute_final_result(probs: np.ndarray) -> Dict:
    preds         = np.argmax(probs, axis=1)
    real_count    = int(np.sum(preds == 0))
    fake_count    = int(np.sum(preds == 1))
    total         = len(preds)
    avg_real_conf = float(np.mean(probs[:, 0])) * 100
    avg_fake_conf = float(np.mean(probs[:, 1])) * 100
    final_label   = "FAKE" if fake_count > real_count else "REAL"
    confidence    = avg_fake_conf if final_label == "FAKE" else avg_real_conf

    return {
        "final_label"    : final_label,
        "confidence"     : round(confidence, 2),
        "real_count"     : real_count,
        "fake_count"     : fake_count,
        "total"          : total,
        "avg_real_conf"  : round(avg_real_conf, 2),
        "avg_fake_conf"  : round(avg_fake_conf, 2),
        "per_frame_preds": preds.tolist(),
        "per_frame_probs": probs.tolist(),
    }
