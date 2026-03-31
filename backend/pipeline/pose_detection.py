"""
Pose Detection using MediaPipe Pose.
Extracts 33 body landmarks and returns keypoints + annotated visualization.
"""
import base64
import io
import logging
from typing import Optional, Tuple

import cv2
import os
import mediapipe as mp
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

# MediaPipe landmark indices of interest
LANDMARK_INDICES = {
    "nose": 0,
    "left_eye": 2,
    "right_eye": 5,
    "left_ear": 7,
    "right_ear": 8,
    "left_shoulder": 11,
    "right_shoulder": 12,
    "left_elbow": 13,
    "right_elbow": 14,
    "left_wrist": 15,
    "right_wrist": 16,
    "left_hip": 23,
    "right_hip": 24,
    "left_knee": 25,
    "right_knee": 26,
    "left_ankle": 27,
    "right_ankle": 28,
}

# OpenPose-compatible joint connections for visualization
SKELETON_CONNECTIONS = [
    ("left_shoulder", "right_shoulder"),
    ("left_shoulder", "left_elbow"),
    ("left_elbow", "left_wrist"),
    ("right_shoulder", "right_elbow"),
    ("right_elbow", "right_wrist"),
    ("left_shoulder", "left_hip"),
    ("right_shoulder", "right_hip"),
    ("left_hip", "right_hip"),
    ("left_hip", "left_knee"),
    ("left_knee", "left_ankle"),
    ("right_hip", "right_knee"),
    ("right_knee", "right_ankle"),
]

CONNECTION_COLORS = [
    (255, 0, 0), (255, 85, 0), (255, 170, 0),
    (255, 255, 0), (170, 255, 0), (85, 255, 0),
    (0, 255, 0), (0, 255, 85), (0, 255, 170),
    (0, 255, 255), (0, 170, 255), (0, 85, 255),
]


def decode_image(base64_str: str) -> np.ndarray:
    """Decode base64 image string to numpy array (BGR)."""
    if "," in base64_str:
        base64_str = base64_str.split(",", 1)[1]
    img_bytes = base64.b64decode(base64_str)
    img_pil = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    return cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)


def encode_image(img: np.ndarray, fmt: str = "JPEG") -> str:
    """Encode numpy array (BGR or RGB) to base64 data URI."""
    if img.ndim == 3 and img.shape[2] == 3:
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    else:
        img_rgb = img
    pil_img = Image.fromarray(img_rgb.astype(np.uint8))
    buf = io.BytesIO()
    pil_img.save(buf, format=fmt)
    b64 = base64.b64encode(buf.getvalue()).decode()
    mime = "image/jpeg" if fmt == "JPEG" else "image/png"
    return f"data:{mime};base64,{b64}"


def detect_pose(image_base64: str) -> dict:
    """
    Run MediaPipe Pose Landmarker (Tasks API) on the given base64 image.
    Works on Python 3.13 where legacy solutions is missing.
    """
    from mediapipe.tasks import python
    from mediapipe.tasks.python import vision

    model_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "pose_landmarker_heavy.task")
    
    try:
        img_bgr = decode_image(image_base64)
        h, w = img_bgr.shape[:2]
        img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        
        # Initialize Pose Landmarker
        base_options = python.BaseOptions(model_asset_path=model_path)
        options = vision.PoseLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.IMAGE,
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
            output_segmentation_masks=True,
        )

        with vision.PoseLandmarker.create_from_options(options) as landmarker:
            # Convert PIL/numpy to MediaPipe Image
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=img_rgb)
            results = landmarker.detect(mp_image)

        if not results.pose_landmarks:
            logger.warning("No pose landmarks detected.")
            return {"keypoints": {}, "pose_image": None, "success": False}

        # Extract named keypoints (equivalent to legacy LANDMARK_INDICES)
        keypoints = {}
        all_lms = results.pose_landmarks[0] # Take first pose
        for name, idx in LANDMARK_INDICES.items():
            lm = all_lms[idx]
            keypoints[name] = [
                float(lm.x),   # normalized 0-1
                float(lm.y),
                float(lm.z),
                float(lm.visibility),
            ]

        # Draw skeleton on black canvas (OpenPose-style)
        canvas = np.zeros((h, w, 3), dtype=np.uint8)
        for i, (a, b) in enumerate(SKELETON_CONNECTIONS):
            if a not in keypoints or b not in keypoints:
                continue
            ax, ay = int(keypoints[a][0] * w), int(keypoints[a][1] * h)
            bx, by = int(keypoints[b][0] * w), int(keypoints[b][1] * h)
            color = CONNECTION_COLORS[i % len(CONNECTION_COLORS)]
            cv2.line(canvas, (ax, ay), (bx, by), color, 3, cv2.LINE_AA)

        # Draw keypoints
        for name, kp in keypoints.items():
            cx, cy = int(kp[0] * w), int(kp[1] * h)
            cv2.circle(canvas, (cx, cy), 6, (255, 255, 255), -1)
            cv2.circle(canvas, (cx, cy), 8, (0, 0, 0), 1)

        pose_image_b64 = encode_image(canvas, "PNG")

        return {
            "keypoints": keypoints,
            "pose_image": pose_image_b64,
            "image_size": [w, h],
            "success": True,
        }

    except Exception as e:
        logger.error(f"Pose detection error: {e}", exc_info=True)
        return {"keypoints": {}, "pose_image": None, "success": False, "error": str(e)}
