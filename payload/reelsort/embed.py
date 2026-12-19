"""SigLIP embeddings so shots can be searched with plain text."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image
from transformers import AutoModel, AutoProcessor

from .video import read_frames, spread

MODEL = "google/siglip-base-patch16-224"
EMBEDDINGS = "embeddings.npz"


def _device() -> str:
    if torch.backends.mps.is_available():
        return "mps"
    return "cuda" if torch.cuda.is_available() else "cpu"


def _load():
    device = _device()
    model = AutoModel.from_pretrained(MODEL).to(device).eval()
    return model, AutoProcessor.from_pretrained(MODEL), device


def _unit(x: torch.Tensor) -> np.ndarray:
    return torch.nn.functional.normalize(x, dim=-1).cpu().numpy()


def _features(out) -> torch.Tensor:
    # transformers 5 returns an output object here; older versions a tensor.
    return out if isinstance(out, torch.Tensor) else out.pooler_output


def build_index(manifest: dict, out: Path, frames_per_shot: int = 3) -> int:
    model, processor, device = _load()
    ids, vectors = [], []
    for shot in manifest["shots"]:
        if shot.get("drop"):
            continue
        frames = read_frames(shot["file"], spread(shot["start"], shot["end"], frames_per_shot), max_side=448)
        if not frames:
            continue
        images = [Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)) for f in frames]
        with torch.no_grad():
            feats = _features(model.get_image_features(**processor(images=images, return_tensors="pt").to(device)))
        # One vector per shot: the mean of its frame embeddings.
        vectors.append(_unit(feats.mean(dim=0, keepdim=True))[0])
        ids.append(shot["id"])
    np.savez(out / EMBEDDINGS, ids=np.array(ids), vectors=np.array(vectors, dtype=np.float32))
    return len(ids)


def search(out: Path, query: str, top: int = 10) -> list[tuple[str, float]]:
    path = out / EMBEDDINGS
    if not path.exists():
        raise SystemExit(f"No index at {path}. Run `reelsort index` first.")
    data = np.load(path)
    model, processor, device = _load()
    # SigLIP was trained with max-length padding; other padding hurts results.
    inputs = processor(text=[query], padding="max_length", return_tensors="pt").to(device)
    with torch.no_grad():
        text = _unit(_features(model.get_text_features(**inputs)))[0]
    scores = data["vectors"] @ text
    order = np.argsort(-scores)[:top]
    return [(str(data["ids"][i]), float(scores[i])) for i in order]
