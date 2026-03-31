"""
Virtual Try-On Pipeline Orchestrator.
Chains: pose detection → clothing mask → skin inpainting → garment alignment → final SD pass.
"""
import base64
import io
import logging
import os
from typing import Optional

from PIL import Image

logger = logging.getLogger(__name__)


def _resize_image_b64(b64: str, max_dim: int = 768) -> str:
    """Resize image so the longest side is max_dim, preserve aspect ratio."""
    if "," in b64:
        header, data = b64.split(",", 1)
    else:
        header, data = None, b64

    img = Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB")
    w, h = img.size
    if max(w, h) > max_dim:
        scale = max_dim / max(w, h)
        img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    b64_new = base64.b64encode(buf.getvalue()).decode()
    return f"data:image/jpeg;base64,{b64_new}"


def _read_image_as_b64(file_path: str) -> str:
    """Read a local image file and return base64 data URI."""
    with open(file_path, "rb") as f:
        data = f.read()
    ext = os.path.splitext(file_path)[1].lower()
    mime = {
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".png": "image/png", ".webp": "image/webp"
    }.get(ext, "image/jpeg")
    b64 = base64.b64encode(data).decode()
    return f"data:{mime};base64,{b64}"


def run_tryon_pipeline(
    person_image_b64: str,
    garment_image_b64: str,
    use_sd: bool = True,
    sd_steps: int = 25,
    compute_metrics: bool = True,
    max_resolution: int = 768,
) -> dict:
    """
    Run the complete virtual try-on pipeline.

    Pipeline Steps:
    1. Resize inputs to max_resolution for processing
    2. Detect pose (MediaPipe)
    3. Generate clothing mask (GrabCut + pose)
    4. Skin inpainting (Stable Diffusion or OpenCV fallback)
    5. Garment alignment (perspective warp + alpha blend)
    6. Compute evaluation metrics (SSIM, LPIPS, FID)

    Args:
        person_image_b64:  Base64 of the person photo
        garment_image_b64: Base64 of the garment flat-lay
        use_sd:            Use Stable Diffusion inpainting (falls back to OpenCV if unavailable)
        sd_steps:          Number of SD denoising steps (lower = faster)
        compute_metrics:   Whether to compute SSIM/LPIPS metrics
        max_resolution:    Resize images to this max dimension for processing

    Returns dict with:
        {
          "person_image":     original person (b64),
          "garment_image":    original garment (b64),
          "pose_image":       annotated skeleton (b64),
          "mask_image":       clothing binary mask (b64),
          "inpainted_image":  skin-inpainted body (b64),
          "final_image":      garment applied to body (b64),
          "metrics":          { ssim, lpips, fid_approx, quality_score },
          "steps": [...],     ordered pipeline steps log
          "success":          bool,
          "error":            str or null
        }
    """
    from .pose_detection import detect_pose
    from .clothing_mask import generate_clothing_mask
    from .skin_inpainting import inpaint_skin
    from .garment_alignment import align_garment
    from .metrics import compute_all_metrics

    steps = []
    result = {
        "person_image": person_image_b64,
        "garment_image": garment_image_b64,
        "pose_image": None,
        "mask_image": None,
        "inpainted_image": None,
        "final_image": None,
        "metrics": None,
        "steps": steps,
        "success": False,
        "error": None,
    }

    try:
        # --- Step 0: Resize inputs ---
        logger.info("Step 0: Resizing input images...")
        steps.append({"step": 0, "name": "resize", "status": "done"})
        person_proc = _resize_image_b64(person_image_b64, max_resolution)
        garment_proc = _resize_image_b64(garment_image_b64, max_resolution)

        # --- Step 1: Pose Detection ---
        logger.info("Step 1: Detecting pose keypoints...")
        pose_result = detect_pose(person_proc)
        steps.append({
            "step": 1,
            "name": "pose_detection",
            "status": "done" if pose_result["success"] else "warning",
            "detail": "MediaPipe Pose",
        })

        if not pose_result["success"]:
            logger.warning("Pose detection failed; continuing with empty keypoints.")

        keypoints = pose_result.get("keypoints", {})
        pose_image = pose_result.get("pose_image")
        result["pose_image"] = pose_image

        # --- Step 2: Clothing Mask ---
        logger.info("Step 2: Generating clothing mask...")
        mask_result = generate_clothing_mask(person_proc, keypoints)
        steps.append({
            "step": 2,
            "name": "clothing_mask",
            "status": "done" if mask_result["success"] else "warning",
            "detail": "GrabCut + Pose landmarks",
        })

        if not mask_result["success"]:
            logger.warning("Mask generation failed; using full-body fallback.")

        mask_image = mask_result.get("mask_image")
        mask_array = mask_result.get("mask_array")
        result["mask_image"] = mask_image

        # --- Step 3: Skin Inpainting ---
        logger.info(f"Step 3: Skin inpainting (use_sd={use_sd})...")
        if mask_array:
            inpaint_result = inpaint_skin(
                person_proc,
                mask_array,
                num_inference_steps=sd_steps,
                use_sd=use_sd,
            )
        else:
            # No mask available, use person image as-is
            inpaint_result = {"inpainted_image": person_proc, "method": "skip", "success": True}

        steps.append({
            "step": 3,
            "name": "skin_inpainting",
            "status": "done" if inpaint_result["success"] else "warning",
            "detail": f"Method: {inpaint_result.get('method', 'unknown')}",
        })

        inpainted_image = inpaint_result.get("inpainted_image", person_proc)
        result["inpainted_image"] = inpainted_image

        # --- Step 4: Garment Alignment ---
        logger.info("Step 4: Aligning garment onto body...")
        align_result = align_garment(
            inpainted_image,
            garment_proc,
            keypoints,
            blend_alpha=0.93,
        )
        steps.append({
            "step": 4,
            "name": "garment_alignment",
            "status": "done" if align_result["success"] else "warning",
            "detail": "Perspective warp + alpha blend",
        })

        final_image = align_result.get("aligned_image", inpainted_image)
        result["final_image"] = final_image

        # --- Step 5: Evaluation Metrics ---
        if compute_metrics and final_image:
            logger.info("Step 5: Computing evaluation metrics...")
            try:
                metrics = compute_all_metrics(person_proc, final_image)
                result["metrics"] = metrics
                steps.append({
                    "step": 5,
                    "name": "metrics",
                    "status": "done",
                    "detail": f"SSIM={metrics['ssim']:.3f} LPIPS={metrics['lpips']:.3f}",
                })
            except Exception as me:
                logger.error(f"Metrics computation failed: {me}")
                result["metrics"] = {"ssim": 0.0, "lpips": 0.0, "fid_approx": 0.0, "quality_score": 0.0}
        else:
            result["metrics"] = {"ssim": None, "lpips": None, "fid_approx": None, "quality_score": None}

        result["success"] = True
        logger.info("Pipeline completed successfully.")

    except Exception as e:
        logger.error(f"Pipeline error: {e}", exc_info=True)
        result["error"] = str(e)
        result["success"] = False

    return result
