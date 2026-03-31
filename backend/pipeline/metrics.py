"""
Evaluation Metrics: SSIM, LPIPS, and simplified FID.
Used to quantify the quality of virtual try-on results.
"""
import base64
import io
import logging

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)


def _decode_pil(b64: str) -> Image.Image:
    if "," in b64:
        b64 = b64.split(",", 1)[1]
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")


def _to_numpy_gray(img: Image.Image, size=(256, 256)) -> np.ndarray:
    return np.array(img.resize(size).convert("L"), dtype=np.float32) / 255.0


def _to_numpy_rgb(img: Image.Image, size=(256, 256)) -> np.ndarray:
    return np.array(img.resize(size), dtype=np.float32) / 255.0


def compute_ssim(img1_b64: str, img2_b64: str) -> float:
    """
    Structural Similarity Index between two images.
    Returns a value in [-1, 1] (higher = more similar).
    """
    try:
        from skimage.metrics import structural_similarity as ssim

        img1 = _to_numpy_gray(_decode_pil(img1_b64))
        img2 = _to_numpy_gray(_decode_pil(img2_b64))

        score = ssim(img1, img2, data_range=1.0)
        return float(round(score, 4))
    except Exception as e:
        logger.error(f"SSIM error: {e}")
        return 0.0


def compute_lpips(img1_b64: str, img2_b64: str) -> float:
    """
    Learned Perceptual Image Patch Similarity (LPIPS).
    Returns a value in [0, 1] (lower = more similar perceptually).
    """
    try:
        import torch
        import lpips as lpips_lib

        lpips_fn = lpips_lib.LPIPS(net="alex")
        lpips_fn.eval()

        def to_tensor(b64: str):
            img = _to_numpy_rgb(_decode_pil(b64))
            # Convert to [-1, 1] range, shape [1, 3, H, W]
            t = torch.tensor(img).permute(2, 0, 1).unsqueeze(0).float()
            return t * 2.0 - 1.0

        t1 = to_tensor(img1_b64)
        t2 = to_tensor(img2_b64)

        with torch.no_grad():
            score = lpips_fn(t1, t2).item()

        return float(round(score, 4))
    except ImportError:
        logger.warning("lpips not installed, using SSIM-based approximation.")
        # Approximate as 1 - SSIM as a reasonable proxy
        ssim_val = compute_ssim(img1_b64, img2_b64)
        return float(round(1.0 - ssim_val, 4))
    except Exception as e:
        logger.error(f"LPIPS error: {e}")
        return 0.5


def compute_fid_approx(img1_b64: str, img2_b64: str) -> float:
    """
    Approximated FID using feature statistics comparison.
    True FID requires many images; this is a per-pair approximation.
    Returns a distance (lower = more similar).
    """
    try:
        from scipy.linalg import sqrtm

        def extract_features(b64: str) -> np.ndarray:
            arr = _to_numpy_rgb(_decode_pil(b64), size=(64, 64))
            return arr.flatten()

        f1 = extract_features(img1_b64)
        f2 = extract_features(img2_b64)

        mu1, mu2 = f1.mean(), f2.mean()
        sigma1, sigma2 = np.var(f1), np.var(f2)

        # Fréchet distance (simplified scalar version)
        fid = (mu1 - mu2) ** 2 + sigma1 + sigma2 - 2.0 * np.sqrt(sigma1 * sigma2)
        return float(round(max(0.0, fid), 4))
    except Exception as e:
        logger.error(f"FID approx error: {e}")
        return 0.0


def compute_all_metrics(original_b64: str, result_b64: str) -> dict:
    """
    Compute SSIM, LPIPS, and approximate FID between original and generated image.

    Returns:
        {
          "ssim": float,    # 0-1, higher = better
          "lpips": float,   # 0-1, lower = better  
          "fid_approx": float,  # lower = better
          "quality_score": float  # composite 0-100
        }
    """
    ssim_val = compute_ssim(original_b64, result_b64)
    lpips_val = compute_lpips(original_b64, result_b64)
    fid_val = compute_fid_approx(original_b64, result_b64)

    # Composite quality score (0-100)
    q = (ssim_val * 50 + (1.0 - min(lpips_val, 1.0)) * 50)
    quality_score = float(round(max(0.0, min(100.0, q)), 1))

    return {
        "ssim": ssim_val,
        "lpips": lpips_val,
        "fid_approx": float(round(fid_val, 2)),
        "quality_score": quality_score,
    }
