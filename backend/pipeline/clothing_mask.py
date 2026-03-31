"""
Clothing Region Masking using MediaPipe Pose landmarks + GrabCut segmentation.
Generates a binary mask (white = clothing region to remove, black = keep).
"""
import base64
import io
import logging
from typing import Optional, Tuple

import cv2
import mediapipe as mp
import numpy as np
from PIL import Image

from .pose_detection import decode_image, encode_image

logger = logging.getLogger(__name__)


def _get_torso_rect(keypoints: dict, img_w: int, img_h: int, pad: float = 0.05) -> Tuple[int, int, int, int]:
    """
    Compute a bounding rectangle around the upper-body clothing region
    using shoulder and hip keypoints.
    """
    needed = ["left_shoulder", "right_shoulder", "left_hip", "right_hip"]
    pts = []
    for k in needed:
        if k in keypoints:
            kp = keypoints[k]
            if kp[3] > 0.3:  # visibility threshold
                pts.append((kp[0] * img_w, kp[1] * img_h))

    if len(pts) < 2:
        # Fallback to upper-middle region
        x1, y1 = int(img_w * 0.2), int(img_h * 0.15)
        x2, y2 = int(img_w * 0.8), int(img_h * 0.75)
    else:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        pad_x = int((max(xs) - min(xs)) * pad + img_w * pad)
        pad_y = int((max(ys) - min(ys)) * pad + img_h * pad)
        x1 = max(0, int(min(xs)) - pad_x)
        y1 = max(0, int(min(ys)) - pad_y)
        x2 = min(img_w, int(max(xs)) + pad_x)
        y2 = min(img_h, int(max(ys)) + pad_y)

    return x1, y1, x2 - x1, y2 - y1  # x, y, w, h


def generate_clothing_mask(image_base64: str, keypoints: dict) -> dict:
    """
    Generate a clothing segmentation mask using GrabCut seeded with pose keypoints.

    Returns:
        {
          "mask_image": "data:image/png;base64,...",   # binary mask (white=clothing)
          "mask_array": <base64 of single-channel PNG for downstream use>,
          "bbox": [x, y, w, h],
          "success": bool
        }
    """
    try:
        img_bgr = decode_image(image_base64)
        h, w = img_bgr.shape[:2]

        # --- Step 1: GrabCut with torso rect as seed ---
        rect = _get_torso_rect(keypoints, w, h, pad=0.06)
        x, y, rw, rh = rect

        # Clamp rect
        x = max(1, x); y = max(1, y)
        rw = min(rw, w - x - 1); rh = min(rh, h - y - 1)

        bgd_model = np.zeros((1, 65), np.float64)
        fgd_model = np.zeros((1, 65), np.float64)
        mask_gc = np.zeros(img_bgr.shape[:2], np.uint8)

        cv2.grabCut(
            img_bgr, mask_gc, (x, y, rw, rh),
            bgd_model, fgd_model,
            iterCount=5,
            mode=cv2.GC_INIT_WITH_RECT,
        )

        # Pixels marked as definite or probable foreground
        fg_mask = np.where((mask_gc == cv2.GC_FGD) | (mask_gc == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)

        # --- Step 2: Restrict to torso area (exclude legs, head) ---
        torso_rect_mask = np.zeros((h, w), np.uint8)
        # Shoulders to hip zone
        if keypoints:
            ls = keypoints.get("left_shoulder")
            rs = keypoints.get("right_shoulder")
            lh = keypoints.get("left_hip")
            rh_kp = keypoints.get("right_hip")
            le = keypoints.get("left_elbow")
            re = keypoints.get("right_elbow")

            pts_top = []
            pts_bot = []
            if ls: pts_top.append([int(ls[0]*w), int(ls[1]*h)])
            if rs: pts_top.append([int(rs[0]*w), int(rs[1]*h)])
            if lh: pts_bot.append([int(lh[0]*w), int(lh[1]*h)])
            if rh_kp: pts_bot.append([int(rh_kp[0]*w), int(rh_kp[1]*h)])

            # Add elbow pts to widen
            if le: pts_top.append([int(le[0]*w), int(le[1]*h)])
            if re: pts_top.append([int(re[0]*w), int(re[1]*h)])

            if pts_top and pts_bot:
                poly_pts = pts_top + pts_bot[::-1]
                poly = np.array(poly_pts, np.int32)
                # Convex hull of the torso polygon
                hull = cv2.convexHull(poly)
                # Expand hull slightly
                M = cv2.moments(hull)
                if M["m00"] != 0:
                    cx_h = int(M["m10"] / M["m00"])
                    cy_h = int(M["m01"] / M["m00"])
                    scale = 1.15
                    expanded = ((hull[:, 0, :] - [cx_h, cy_h]) * scale + [cx_h, cy_h]).astype(np.int32)
                    expanded = expanded.reshape(-1, 1, 2)
                    cv2.fillPoly(torso_rect_mask, [expanded], 255)
                else:
                    cv2.fillPoly(torso_rect_mask, [hull], 255)
            else:
                # fallback
                torso_rect_mask[y:y+rh, x:x+rw] = 255
        else:
            torso_rect_mask[y:y+rh, x:x+rw] = 255

        # Combine GrabCut result with torso region
        combined_mask = cv2.bitwise_and(fg_mask, torso_rect_mask)

        # --- Step 3: Clean up mask ---
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
        combined_mask = cv2.morphologyEx(combined_mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        combined_mask = cv2.morphologyEx(combined_mask, cv2.MORPH_OPEN, kernel, iterations=1)

        # Fill holes
        contours, _ = cv2.findContours(combined_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            # Keep the largest contour
            largest = max(contours, key=cv2.contourArea)
            cleaned = np.zeros_like(combined_mask)
            cv2.drawContours(cleaned, [largest], -1, 255, cv2.FILLED)
            combined_mask = cleaned

        # --- Step 4: Convert to 3-channel visualization ---
        mask_vis = cv2.cvtColor(combined_mask, cv2.COLOR_GRAY2BGR)
        mask_vis_b64 = encode_image(mask_vis, "PNG")

        # Single-channel for downstream pipeline steps
        pil_mask = Image.fromarray(combined_mask)
        buf = io.BytesIO()
        pil_mask.save(buf, format="PNG")
        mask_array_b64 = base64.b64encode(buf.getvalue()).decode()

        return {
            "mask_image": mask_vis_b64,
            "mask_array": f"data:image/png;base64,{mask_array_b64}",
            "bbox": [int(x), int(y), int(rw), int(rh)],
            "success": True,
        }

    except Exception as e:
        logger.error(f"Clothing mask error: {e}", exc_info=True)
        return {"mask_image": None, "mask_array": None, "bbox": None, "success": False, "error": str(e)}
