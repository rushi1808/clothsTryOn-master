"""
ClothsTryOn – Python Flask Backend
Virtual Try-On Pipeline Server

Endpoints:
  POST /tryon           – Full pipeline (person + garment → result)
  POST /detect-pose     – MediaPipe pose keypoints only
  POST /generate-mask   – Clothing mask only
  GET  /health          – Health check
"""
import base64
import io
import logging
import os

from flask import Flask, jsonify, request
from flask_cors import CORS

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("app")

app = Flask(__name__)

# Allow requests from the Next.js dev server
CORS(
    app,
    origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://clothstryon.com",
    ],
    supports_credentials=True,
)

# Config from environment
MAX_CONTENT_MB = int(os.environ.get("MAX_CONTENT_MB", "20"))
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_MB * 1024 * 1024

USE_SD = os.environ.get("USE_SD", "false").lower()   # Default to false for speed/stability
SD_STEPS = int(os.environ.get("SD_STEPS", "25"))


def _determine_use_sd() -> bool:
    if USE_SD == "true":
        return True
    if USE_SD == "false":
        return False
    # "auto" — use SD only if CUDA available
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        return False


def _b64_from_file(file) -> str:
    """Convert uploaded file-storage object to base64 data URI."""
    data = file.read()
    mime = file.mimetype or "image/jpeg"
    b64 = base64.b64encode(data).decode()
    return f"data:{mime};base64,{b64}"


def _b64_from_json_field(payload: dict, key: str) -> str | None:
    """Extract base64 from JSON request (supports raw base64 or data URI)."""
    val = payload.get(key)
    if not val:
        return None
    if isinstance(val, str) and (val.startswith("data:") or len(val) > 100):
        return val
    return None


# ─────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────

@app.get("/health")
def health():
    try:
        import torch
        gpu = torch.cuda.is_available()
        gpu_name = torch.cuda.get_device_name(0) if gpu else None
    except ImportError:
        gpu = False
        gpu_name = None

    return jsonify({
        "status": "ok",
        "gpu": gpu,
        "gpu_name": gpu_name,
        "use_sd": _determine_use_sd(),
        "sd_steps": SD_STEPS,
        "max_content_mb": MAX_CONTENT_MB,
    })


@app.post("/detect-pose")
def detect_pose_route():
    """
    Detect body pose from person image.
    Accept: multipart/form-data (person_image) OR JSON (person_image: base64)
    """
    from pipeline.pose_detection import detect_pose

    person_b64 = _extract_image("person_image")
    if not person_b64:
        return jsonify({"error": "person_image is required"}), 400

    result = detect_pose(person_b64)
    return jsonify(result)


@app.post("/generate-mask")
def generate_mask_route():
    """
    Generate clothing mask from person image + optional keypoints JSON.
    Accept: multipart/form-data (person_image) OR JSON (person_image, keypoints)
    """
    from pipeline.clothing_mask import generate_clothing_mask
    from pipeline.pose_detection import detect_pose

    person_b64 = _extract_image("person_image")
    if not person_b64:
        return jsonify({"error": "person_image is required"}), 400

    # Optionally accept pre-computed keypoints
    if request.is_json:
        payload = request.get_json(force=True)
        keypoints = payload.get("keypoints", {})
    else:
        keypoints = {}

    if not keypoints:
        pose_result = detect_pose(person_b64)
        keypoints = pose_result.get("keypoints", {})

    result = generate_clothing_mask(person_b64, keypoints)
    return jsonify(result)


@app.post("/tryon")
def tryon_route():
    """
    Full virtual try-on pipeline.
    Accept: multipart/form-data (person_image, garment_image, [use_sd, sd_steps])
         OR JSON { person_image: base64, garment_image: base64, ... }

    Returns JSON with all pipeline step images + metrics.
    """
    from pipeline.tryon_pipeline import run_tryon_pipeline

    person_b64 = _extract_image("person_image")
    garment_b64 = _extract_image("garment_image")

    if not person_b64:
        return jsonify({"error": "person_image is required"}), 400
    if not garment_b64:
        return jsonify({"error": "garment_image is required"}), 400

    # Pipeline options
    use_sd_override = _extract_option("use_sd")
    sd_steps_override = _extract_option("sd_steps")

    use_sd = _determine_use_sd()
    if use_sd_override is not None:
        use_sd = use_sd_override.lower() == "true"

    sd_steps = SD_STEPS
    if sd_steps_override is not None:
        try:
            sd_steps = int(sd_steps_override)
        except ValueError:
            pass

    logger.info(f"Starting try-on pipeline (use_sd={use_sd}, sd_steps={sd_steps})")
    result = run_tryon_pipeline(
        person_image_b64=person_b64,
        garment_image_b64=garment_b64,
        use_sd=use_sd,
        sd_steps=sd_steps,
        compute_metrics=True,
        max_resolution=768,
    )

    status_code = 200 if result.get("success") else 500
    return jsonify(result), status_code


@app.post("/nano-banana")
def nano_banana_route():
    """
    Local Nano Banana AI implementation.
    Generates clothing based on prompt using local Stable Diffusion.
    """
    from pipeline.pose_detection import detect_pose
    from pipeline.clothing_mask import generate_clothing_mask
    from pipeline.skin_inpainting import inpaint_skin

    person_b64 = _extract_image("person_image")
    prompt = _extract_option("prompt") or "fashion outfit, high quality"
    
    if not person_b64:
        return jsonify({"error": "person_image is required"}), 400

    logger.info(f"Nano Banana: Local generation for prompt: '{prompt}'")
    
    try:
        # 1. Detect Pose to find where clothes are
        pose_res = detect_pose(person_b64)
        if not pose_res.get("success"):
            return jsonify({"error": "Pose detection failed"}), 500
            
        # 2. Create Mask of current clothing area
        mask_res = generate_clothing_mask(person_b64, pose_res.get("keypoints", {}))
        if not mask_res.get("success"):
            return jsonify({"error": "Mask generation failed"}), 500
            
        # 3. Inpaint new clothing with User Prompt
        # We override the default negative/positive prompts for garment generation
        neg_prompt = "bare skin, nude, body parts, deformed, low quality, blurry, face changes"
        
        inpaint_res = inpaint_skin(
            person_image_b64=person_b64,
            mask_array_b64=mask_res["mask_array"],
            prompt=prompt + ", professional studio photography, highly detailed",
            negative_prompt=neg_prompt,
            use_sd=True, # Nano Banana demands high quality SD
            num_inference_steps=SD_STEPS
        )
        
        if not inpaint_res.get("success"):
            return jsonify({"error": "Local AI generation failed", "detail": inpaint_res.get("error")}), 500
            
        return jsonify({
            "generatedImage": inpaint_res["inpainted_image"],
            "method": "local_sd_inpainting"
        })
        
    except Exception as e:
        logger.error(f"Nano Banana Local Error: {e}", exc_info=True)
        return jsonify({"error": "Internal AI error", "detail": str(e)}), 500


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def _extract_image(field_name: str) -> str | None:
    """
    Get base64 image from either multipart file upload or JSON body.
    """
    # 1. Multipart file
    if request.files and field_name in request.files:
        f = request.files[field_name]
        if f.filename:
            return _b64_from_file(f)

    # 2. JSON body
    if request.is_json or request.content_type == "application/json":
        payload = request.get_json(force=True, silent=True) or {}
        val = payload.get(field_name)
        if val:
            return val

    # 3. Form data (base64 string in form field)
    val = request.form.get(field_name)
    if val:
        return val

    return None


def _extract_option(field_name: str) -> str | None:
    """Get a string option from form data or JSON body."""
    if request.form:
        val = request.form.get(field_name)
        if val is not None:
            return val
    if request.is_json:
        payload = request.get_json(force=True, silent=True) or {}
        val = payload.get(field_name)
        if val is not None:
            return str(val)
    return None


@app.errorhandler(413)
def too_large(e):
    return jsonify({"error": f"File too large. Max size: {MAX_CONTENT_MB}MB"}), 413


@app.errorhandler(Exception)
def handle_exception(e):
    logger.error(f"Unhandled exception: {e}", exc_info=True)
    return jsonify({"error": "Internal server error", "detail": str(e)}), 500


@app.route('/health', methods=['GET'])
def health_check():
    import torch
    return jsonify({
        "status": "healthy",
        "service": "cloths-tryon-pipeline",
        "gpu_available": torch.cuda.is_available(),
        "device": str(torch.device("cuda" if torch.cuda.is_available() else "cpu"))
    })


if __name__ == "__main__":
    port = int(os.environ.get("FLASK_PORT", 5555))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    logger.info(f"Starting ClothsTryOn backend on port {port} (debug={debug})")
    app.run(host="0.0.0.0", port=port, debug=debug)
