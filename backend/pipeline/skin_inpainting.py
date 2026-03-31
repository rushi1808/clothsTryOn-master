"""
Skin Inpainting using Stable Diffusion Inpainting Pipeline.
Fills the masked clothing region with realistic skin/body textures.
Uses HuggingFace diffusers library.
"""
import base64
import io
import logging
import os
from typing import Optional

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

# Model to use – falls back gracefully if not available
SD_INPAINT_MODEL = os.environ.get(
    "SD_INPAINT_MODEL",
    "runwayml/stable-diffusion-inpainting"
)

# Lazy-loaded pipeline (singleton)
_sd_pipeline = None
_device = None


def _get_device():
    global _device
    if _device is None:
        try:
            import torch
            _device = "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            _device = "cpu"
    return _device


def _load_pipeline():
    """Load the SD inpainting pipeline once and cache it."""
    global _sd_pipeline
    if _sd_pipeline is not None:
        return _sd_pipeline

    try:
        import torch
        from diffusers import StableDiffusionInpaintPipeline

        device = _get_device()
        dtype = None
        try:
            dtype = torch.float16 if device == "cuda" else torch.float32
        except Exception:
            dtype = None

        logger.info(f"Loading SD inpainting model '{SD_INPAINT_MODEL}' on {device}...")
        kwargs = {}
        if dtype is not None:
            kwargs["torch_dtype"] = dtype

        pipe = StableDiffusionInpaintPipeline.from_pretrained(
            SD_INPAINT_MODEL,
            **kwargs
        )
        pipe = pipe.to(device)
        pipe.safety_checker = None  # disable for fashion use-case

        # Memory optimization
        if device == "cuda":
            try:
                pipe.enable_attention_slicing()
            except Exception:
                pass

        _sd_pipeline = pipe
        logger.info("SD inpainting pipeline loaded successfully.")
        return _sd_pipeline

    except Exception as e:
        logger.error(f"Failed to load SD pipeline: {e}")
        return None


def _decode_pil(base64_str: str) -> Image.Image:
    """Decode base64 image to PIL."""
    if "," in base64_str:
        base64_str = base64_str.split(",", 1)[1]
    img_bytes = base64.b64decode(base64_str)
    return Image.open(io.BytesIO(img_bytes)).convert("RGB")


def _decode_pil_mask(base64_str: str) -> Image.Image:
    """Decode base64 mask to PIL L-mode."""
    if "," in base64_str:
        base64_str = base64_str.split(",", 1)[1]
    img_bytes = base64.b64decode(base64_str)
    return Image.open(io.BytesIO(img_bytes)).convert("L")


def _encode_pil(img: Image.Image, fmt: str = "JPEG") -> str:
    """Encode PIL image to base64 data URI."""
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    b64 = base64.b64encode(buf.getvalue()).decode()
    mime = "image/jpeg" if fmt == "JPEG" else "image/png"
    return f"data:{mime};base64,{b64}"


def _opencv_inpaint_fallback(
    person_image_b64: str, mask_array_b64: str
) -> str:
    """
    Fast CPU fallback using OpenCV Telea inpainting when SD is unavailable.
    """
    import cv2
    from .pose_detection import decode_image, encode_image

    img_bgr = decode_image(person_image_b64)
    mask_pil = _decode_pil_mask(mask_array_b64)
    mask = np.array(mask_pil)

    # Dilate mask slightly for cleaner inpainting
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask_dilated = cv2.dilate(mask, kernel, iterations=2)

    result = cv2.inpaint(img_bgr, mask_dilated, inpaintRadius=7, flags=cv2.INPAINT_TELEA)
    return encode_image(result, "JPEG")


def inpaint_skin(
    person_image_b64: str,
    mask_array_b64: str,
    prompt: str = "bare skin, natural human body, realistic photo, studio lighting",
    negative_prompt: str = "clothing, shirt, blouse, dress, fabric, deformed, face changes",
    num_inference_steps: int = 25,
    guidance_scale: float = 7.5,
    target_size: tuple = (512, 512),
    use_sd: bool = True,
) -> dict:
    """
    Inpaint the masked clothing region with realistic skin using Stable Diffusion.

    Args:
        person_image_b64: base64 of the person image
        mask_array_b64:   base64 of the binary mask (white=clothing to remove)
        prompt:           positive conditioning text
        negative_prompt:  negative conditioning text
        num_inference_steps: SD denoising steps (lower = faster, 20-30 recommended)
        guidance_scale:   classifier-free guidance scale
        target_size:      (width, height) to resize images to for SD processing
        use_sd:           if False, use OpenCV fallback

    Returns:
        {
          "inpainted_image": "data:image/jpeg;base64,...",
          "method": "stable_diffusion" | "opencv",
          "success": bool
        }
    """
    try:
        if not use_sd:
            inpainted = _opencv_inpaint_fallback(person_image_b64, mask_array_b64)
            return {"inpainted_image": inpainted, "method": "opencv", "success": True}

        pipe = _load_pipeline()
        if pipe is None:
            # Fallback to OpenCV
            logger.warning("SD pipeline unavailable, using OpenCV inpainting fallback.")
            inpainted = _opencv_inpaint_fallback(person_image_b64, mask_array_b64)
            return {"inpainted_image": inpainted, "method": "opencv", "success": True}

        # Prepare images at SD-compatible size
        w, h = target_size
        person_pil = _decode_pil(person_image_b64).resize((w, h), Image.LANCZOS)
        mask_pil = _decode_pil_mask(mask_array_b64).resize((w, h), Image.NEAREST)

        # SD inpainting expects mask: white=inpaint, black=keep
        result = pipe(
            prompt=prompt,
            negative_prompt=negative_prompt,
            image=person_pil,
            mask_image=mask_pil,
            num_inference_steps=num_inference_steps,
            guidance_scale=guidance_scale,
        ).images[0]

        # Upscale result back to original person image size
        orig_pil = _decode_pil(person_image_b64)
        result_full = result.resize(orig_pil.size, Image.LANCZOS)

        # Paste result only in the masked region (preserve unmasked areas)
        mask_full = _decode_pil_mask(mask_array_b64).resize(orig_pil.size, Image.NEAREST)
        # Slightly dilate mask for seamless blending
        import cv2
        mask_np = np.array(mask_full)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        mask_np_dilated = cv2.dilate(mask_np, kernel, iterations=1)
        mask_full_dilated = Image.fromarray(mask_np_dilated)

        composite = Image.composite(result_full, orig_pil, mask_full_dilated)
        inpainted_b64 = _encode_pil(composite, "JPEG")

        return {"inpainted_image": inpainted_b64, "method": "stable_diffusion", "success": True}

    except Exception as e:
        logger.error(f"Skin inpainting error: {e}", exc_info=True)
        # Final fallback
        try:
            inpainted = _opencv_inpaint_fallback(person_image_b64, mask_array_b64)
            return {"inpainted_image": inpainted, "method": "opencv_fallback", "success": True}
        except Exception as e2:
            return {"inpainted_image": person_image_b64, "method": "none", "success": False, "error": str(e2)}
