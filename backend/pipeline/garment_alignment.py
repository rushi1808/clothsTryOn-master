"""
Garment Alignment and Blending.
Warps the garment image onto the body using pose keypoints,
then blends it onto the inpainted person image.
"""
import base64
import io
import logging
import math
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image

from .pose_detection import decode_image, encode_image

logger = logging.getLogger(__name__)


def _decode_pil(b64: str) -> Image.Image:
    if "," in b64:
        b64 = b64.split(",", 1)[1]
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGBA")


def _decode_pil_rgb(b64: str) -> Image.Image:
    if "," in b64:
        b64 = b64.split(",", 1)[1]
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")


def _encode_pil(img: Image.Image, fmt: str = "JPEG") -> str:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format=fmt)
    b64 = base64.b64encode(buf.getvalue()).decode()
    mime = "image/jpeg" if fmt == "JPEG" else "image/png"
    return f"data:{mime};base64,{b64}"


def _remove_garment_background(garment_bgr: np.ndarray) -> np.ndarray:
    """
    Remove white/light background from a flat-lay garment image.
    Returns BGRA with transparent background.
    """
    # Convert to RGBA
    garment_rgba = cv2.cvtColor(garment_bgr, cv2.COLOR_BGR2BGRA)
    h, w = garment_bgr.shape[:2]

    # Create a mask for non-white pixels (background assumed to be very light)
    hsv = cv2.cvtColor(garment_bgr, cv2.COLOR_BGR2HSV)
    # White: low saturation, high value
    white_mask = cv2.inRange(hsv, np.array([0, 0, 200]), np.array([180, 40, 255]))
    # Near-white or very light grey
    light_mask = cv2.inRange(garment_bgr, np.array([220, 220, 220]), np.array([255, 255, 255]))
    bg_mask = cv2.bitwise_or(white_mask, light_mask)

    # Flood-fill from corners to get true background
    flood_mask = np.zeros((h + 2, w + 2), np.uint8)
    img_copy = garment_bgr.copy()
    for corner in [(0, 0), (0, h - 1), (w - 1, 0), (w - 1, h - 1)]:
        cv2.floodFill(img_copy, flood_mask, corner, 0, loDiff=(20, 20, 20), upDiff=(20, 20, 20))

    flood_bg = (flood_mask[1:-1, 1:-1] * 255).astype(np.uint8)
    final_bg = cv2.bitwise_or(bg_mask, flood_bg)

    # Clean up
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    final_bg = cv2.morphologyEx(final_bg, cv2.MORPH_OPEN, kernel, iterations=1)
    final_bg = cv2.dilate(final_bg, kernel, iterations=1)

    # Set background alpha to 0
    garment_rgba[:, :, 3] = cv2.bitwise_not(final_bg)

    # Smooth edges
    alpha = garment_rgba[:, :, 3].astype(float)
    alpha = cv2.GaussianBlur(alpha, (5, 5), 0)
    garment_rgba[:, :, 3] = alpha.astype(np.uint8)

    return garment_rgba


def _compute_garment_target_region(keypoints: dict, img_w: int, img_h: int) -> Tuple:
    """
    Compute the four corners of the target region where the garment should be placed.
    Returns (top_left, top_right, bottom_right, bottom_left) in pixel coordinates.
    """
    ls = keypoints.get("left_shoulder")
    rs = keypoints.get("right_shoulder")
    lh = keypoints.get("left_hip")
    rh = keypoints.get("right_hip")
    le = keypoints.get("left_elbow")
    re = keypoints.get("right_elbow")

    def to_px(kp):
        return (int(kp[0] * img_w), int(kp[1] * img_h))

    if ls and rs and lh and rh and ls[3] > 0.3 and rs[3] > 0.3:
        # Widen to elbow if available
        left_x_top = int(ls[0] * img_w)
        right_x_top = int(rs[0] * img_w)
        if le and le[3] > 0.3:
            left_x_top = min(left_x_top, int(le[0] * img_w))
        if re and re[3] > 0.3:
            right_x_top = max(right_x_top, int(re[0] * img_w))

        shoulder_y = int((ls[1] + rs[1]) / 2 * img_h)
        # Go slightly above shoulder for collar
        top_y = max(0, shoulder_y - int(img_h * 0.04))

        hip_y = int((lh[1] + rh[1]) / 2 * img_h)
        bottom_y = min(img_h - 1, hip_y + int(img_h * 0.02))

        # Extra padding on sides
        pad = int(img_w * 0.03)
        tl = (max(0, left_x_top - pad), top_y)
        tr = (min(img_w - 1, right_x_top + pad), top_y)
        br = (min(img_w - 1, right_x_top + pad), bottom_y)
        bl = (max(0, left_x_top - pad), bottom_y)
    else:
        # Fallback: use central region
        tw, th = int(img_w * 0.6), int(img_h * 0.55)
        cx, cy = img_w // 2, int(img_h * 0.4)
        tl = (cx - tw // 2, cy - th // 2)
        tr = (cx + tw // 2, cy - th // 2)
        br = (cx + tw // 2, cy + th // 2)
        bl = (cx - tw // 2, cy + th // 2)

    return tl, tr, br, bl


def align_garment(
    inpainted_image_b64: str,
    garment_image_b64: str,
    keypoints: dict,
    blend_alpha: float = 0.92,
) -> dict:
    """
    Warp and blend the garment onto the inpainted person image.

    Args:
        inpainted_image_b64: base64 of the skin-inpainted person body
        garment_image_b64:   base64 of the flat-lay garment
        keypoints:           pose keypoints dict from detect_pose()
        blend_alpha:         garment opacity (0-1)

    Returns:
        {
          "aligned_image": "data:image/jpeg;base64,...",
          "success": bool
        }
    """
    try:
        person_bgr = decode_image(inpainted_image_b64)
        garment_bgr = decode_image(garment_image_b64)
        h, w = person_bgr.shape[:2]

        # Remove garment background
        garment_rgba = _remove_garment_background(garment_bgr)
        gh, gw = garment_rgba.shape[:2]

        # Compute target region on person image
        tl, tr, br, bl = _compute_garment_target_region(keypoints, w, h)

        target_w = max(tr[0] - tl[0], 1)
        target_h = max(bl[1] - tl[1], 1)

        # Source corners of the garment (full garment image)
        src_pts = np.float32([[0, 0], [gw, 0], [gw, gh], [0, gh]])
        dst_pts = np.float32([tl, tr, br, bl])

        # Perspective transform
        M = cv2.getPerspectiveTransform(src_pts, dst_pts)
        warped = cv2.warpPerspective(garment_rgba, M, (w, h), flags=cv2.INTER_LINEAR)

        # Split warped into color + alpha
        warped_bgr = warped[:, :, :3]
        alpha_channel = warped[:, :, 3].astype(float) / 255.0

        # Scale alpha by blend_alpha
        alpha_channel = alpha_channel * blend_alpha

        # Blend garment onto person
        alpha_3 = np.stack([alpha_channel, alpha_channel, alpha_channel], axis=2)
        person_float = person_bgr.astype(float)
        garment_float = warped_bgr.astype(float)

        blended = (garment_float * alpha_3 + person_float * (1.0 - alpha_3)).clip(0, 255).astype(np.uint8)

        return {
            "aligned_image": encode_image(blended, "JPEG"),
            "success": True,
        }

    except Exception as e:
        logger.error(f"Garment alignment error: {e}", exc_info=True)
        return {
            "aligned_image": inpainted_image_b64,
            "success": False,
            "error": str(e),
        }
