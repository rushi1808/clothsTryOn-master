import os
import asyncio
import base64
import json
import time
import hashlib
from io import BytesIO
from typing import Optional, List
import httpx

# Load .env and .env.local so Python picks up API keys without shell env vars
try:
    from dotenv import load_dotenv
    # Load .env first, then .env.local overrides (Next.js convention)
    load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), '..', '.env'))
    load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), '..', '.env.local'), override=True)
except ImportError:
    pass  # python-dotenv not installed — rely on OS env vars

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai
from google.genai import types as genai_types

# --- Configuration ---
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
KLING_AI_API_KEY = os.environ.get("KLING_AI_API_KEY", "")
KLING_AI_SECRET_KEY = os.environ.get("KLING_AI_SECRET_KEY", "")
KLING_AI_BASE_URL = os.environ.get("KLING_AI_BASE_URL", "https://api-singapore.klingai.com")
SEGMIND_API_KEY = os.environ.get("SEGMIND_API_KEY", "")
BFL_API_KEY = os.environ.get("BFL_API_KEY", "")
LUMA_AI_API_KEY = os.environ.get("LUMA_AI_API_KEY", "")
AWS_ACCESS_KEY_ID = os.environ.get("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY", "")
AMAZON_NOVA_REGION = os.environ.get("AMAZON_NOVA_REGION", "us-east-1")

client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None

app = FastAPI(title="ClothsTryOn AI Service", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "https://clothstryon.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Helper Functions ---

def resolve_image(image_url: Optional[str], base64_image: Optional[str]) -> Optional[str]:
    if image_url:
        try:
            response = httpx.get(image_url, timeout=10)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "image/jpeg")
            b64 = base64.b64encode(response.content).decode()
            return f"data:{content_type};base64,{b64}"
        except Exception as e:
            print(f"Failed to fetch image from URL: {e}")
            return None
    if base64_image:
        return base64_image
    return None


def extract_base64(data_uri: str):
    if data_uri.startswith("data:"):
        parts = data_uri.split(",", 1)
        if len(parts) == 2:
            header = parts[0]
            mime = header.split(";")[0].split(":")[1]
            return parts[1], mime
    return data_uri, "image/jpeg"


def image_to_raw_bytes(data_uri: str) -> bytes:
    raw_b64, _ = extract_base64(data_uri)
    return base64.b64decode(raw_b64)


# --- Kling AI Adapter ---

def _kling_jwt_token() -> str:
    try:
        import jwt as pyjwt
        payload = {
            "iss": KLING_AI_API_KEY,
            "exp": int(time.time()) + 1800,
            "nbf": int(time.time()) - 5,
        }
        return pyjwt.encode(payload, KLING_AI_SECRET_KEY, algorithm="HS256")
    except ImportError:
        # Manual JWT if PyJWT not installed
        header = base64.urlsafe_b64encode(b'{"alg":"HS256","typ":"JWT"}').rstrip(b'=').decode()
        payload_data = json.dumps({
            "iss": KLING_AI_API_KEY,
            "exp": int(time.time()) + 1800,
            "nbf": int(time.time()) - 5,
        }).encode()
        payload_enc = base64.urlsafe_b64encode(payload_data).rstrip(b'=').decode()
        sig_input = f"{header}.{payload_enc}".encode()
        import hmac as _hmac
        sig = _hmac.new(KLING_AI_SECRET_KEY.encode(), sig_input, hashlib.sha256).digest()
        sig_enc = base64.urlsafe_b64encode(sig).rstrip(b'=').decode()
        return f"{header}.{payload_enc}.{sig_enc}"


async def kling_tryon(person_data: str, garment_data: str, model: str = "kolors-virtual-try-on-v1-5") -> Optional[str]:
    if not KLING_AI_API_KEY or not KLING_AI_SECRET_KEY:
        return None
    token = _kling_jwt_token()
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    # Convert to raw base64 (no data URI prefix)
    person_b64, _ = extract_base64(person_data)
    garment_b64, _ = extract_base64(garment_data)

    body = {
        "model_name": model,
        "human_image": person_b64,
        "cloth_image": garment_b64,
    }
    try:
        async with httpx.AsyncClient(timeout=30) as http:
            resp = await http.post(f"{KLING_AI_BASE_URL}/v1/images/kolors-virtual-try-on", headers=headers, json=body)
            if resp.status_code != 200:
                print(f"Kling AI submit error: {resp.status_code} {resp.text}")
                return None
            data = resp.json()
            task_id = data.get("data", {}).get("task_id")
            if not task_id:
                return None

        # Poll task
        poll_url = f"{KLING_AI_BASE_URL}/v1/images/kolors-virtual-try-on/{task_id}"
        for _ in range(60):
            await asyncio.sleep(2)
            async with httpx.AsyncClient(timeout=15) as http:
                r = await http.get(poll_url, headers=headers)
                if r.status_code == 200:
                    d = r.json().get("data", {})
                    status = d.get("task_status")
                    if status == "succeed":
                        imgs = d.get("task_result", {}).get("images", [])
                        if imgs:
                            url = imgs[0].get("url")
                            img_resp = await http.get(url)
                            b64 = base64.b64encode(img_resp.content).decode()
                            return f"data:image/jpeg;base64,{b64}"
                    elif status in ("failed", "error"):
                        return None
    except Exception as e:
        print(f"Kling AI error: {e}")
    return None


# --- Segmind Adapter ---

async def segmind_tryon(person_data: str, garment_data: str, category: str = "Upper body") -> Optional[str]:
    if not SEGMIND_API_KEY:
        return None
    person_b64, _ = extract_base64(person_data)
    garment_b64, _ = extract_base64(garment_data)
    headers = {"x-api-key": SEGMIND_API_KEY, "Content-Type": "application/json"}
    body = {
        "model_image": person_b64,
        "cloth_image": garment_b64,
        "category": category,
        "num_inference_steps": 25,
        "guidance_scale": 2,
        "seed": -1,
    }
    try:
        async with httpx.AsyncClient(timeout=120) as http:
            resp = await http.post("https://api.segmind.com/v1/try-on-diffusion", headers=headers, json=body)
            if resp.status_code == 200:
                b64 = base64.b64encode(resp.content).decode()
                return f"data:image/jpeg;base64,{b64}"
            print(f"Segmind error: {resp.status_code} {resp.text[:200]}")
    except Exception as e:
        print(f"Segmind error: {e}")
    return None


# --- Amazon Nova Canvas Adapter ---

async def nova_canvas_tryon(person_data: str, garment_data: str, garment_class: str = "UPPER_BODY") -> Optional[str]:
    if not AWS_ACCESS_KEY_ID or not AWS_SECRET_ACCESS_KEY:
        return None
    try:
        import boto3
        bedrock = boto3.client(
            "bedrock-runtime",
            region_name=AMAZON_NOVA_REGION,
            aws_access_key_id=AWS_ACCESS_KEY_ID,
            aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
        )
        person_b64, _ = extract_base64(person_data)
        garment_b64, _ = extract_base64(garment_data)
        body = json.dumps({
            "taskType": "VIRTUAL_TRY_ON",
            "virtualTryOnParams": {
                "sourceImage": person_b64,
                "referenceImage": garment_b64,
                "maskType": "GARMENT",
                "garmentClass": garment_class,
            }
        })
        resp = bedrock.invoke_model(
            modelId=os.environ.get("AMAZON_NOVA_MODEL_ID", "amazon.nova-canvas-v1:0"),
            body=body,
            contentType="application/json",
            accept="application/json",
        )
        result = json.loads(resp["body"].read())
        images = result.get("images", [])
        if images:
            return f"data:image/jpeg;base64,{images[0]}"
    except ImportError:
        print("boto3 not installed — Nova Canvas unavailable")
    except Exception as e:
        print(f"Nova Canvas error: {e}")
    return None


# --- FLUX.2 PRO Adapter ---

async def flux2_tryon(person_data: str, garment_data: str, prompt_suffix: str = "") -> Optional[str]:
    if not BFL_API_KEY:
        return None
    person_b64, _ = extract_base64(person_data)
    garment_b64, _ = extract_base64(garment_data)
    headers = {"x-key": BFL_API_KEY, "Content-Type": "application/json"}
    prompt = f"Virtual fashion try-on: person wearing the garment from the reference image. Preserve face and body. High quality editorial fashion photo.{' ' + prompt_suffix if prompt_suffix else ''}"
    body = {
        "prompt": prompt,
        "image_prompt": person_b64,
        "width": 768,
        "height": 1024,
    }
    try:
        async with httpx.AsyncClient(timeout=60) as http:
            resp = await http.post("https://api.bfl.ml/v1/flux-pro-1.1", headers=headers, json=body)
            if resp.status_code != 200:
                print(f"FLUX.2 submit error: {resp.status_code}")
                return None
            data = resp.json()
            task_id = data.get("id")
            if not task_id:
                return None
            # Poll
            for _ in range(30):
                await asyncio.sleep(2)
                r = await http.get(f"https://api.bfl.ml/v1/get_result?id={task_id}", headers=headers)
                if r.status_code == 200:
                    rd = r.json()
                    if rd.get("status") == "Ready":
                        url = rd.get("result", {}).get("sample")
                        if url:
                            img_r = await http.get(url)
                            b64 = base64.b64encode(img_r.content).decode()
                            return f"data:image/jpeg;base64,{b64}"
                    elif rd.get("status") in ("Error", "Failed"):
                        return None
    except Exception as e:
        print(f"FLUX.2 error: {e}")
    return None


# --- Luma AI Image Adapter ---

async def luma_tryon(person_data: str, garment_data: str) -> Optional[str]:
    if not LUMA_AI_API_KEY:
        return None
    try:
        from lumaai import LumaAI
        luma = LumaAI(auth_token=LUMA_AI_API_KEY)
        person_b64, _ = extract_base64(person_data)
        garment_b64, _ = extract_base64(garment_data)
        generation = luma.generations.image.create(
            prompt="Virtual fashion try-on: the person is wearing the garment shown in the reference. Keep face, pose, background identical. High-end fashion editorial quality.",
            model="photon-1",
            image_ref=[
                {"url": f"data:image/jpeg;base64,{person_b64}", "weight": 0.85},
                {"url": f"data:image/jpeg;base64,{garment_b64}", "weight": 0.7},
            ],
        )
        # Poll
        for _ in range(30):
            time.sleep(3)
            gen = luma.generations.get(id=generation.id)
            if gen.state == "completed":
                url = gen.assets.image
                img_resp = httpx.get(url, timeout=30)
                b64 = base64.b64encode(img_resp.content).decode()
                return f"data:image/jpeg;base64,{b64}"
            elif gen.state == "failed":
                return None
    except ImportError:
        print("lumaai not installed")
    except Exception as e:
        print(f"Luma AI error: {e}")
    return None


# --- Gemini Try-On ---

async def gemini_tryon(person_data: str, products: list) -> Optional[str]:
    if not client:
        return None
    try:
        raw_b64, mime = extract_base64(person_data)
        product_descs = [f"{p.get('brand', '')} {p.get('name', '')}" for p in products]
        prompt = f"Virtual Try-On fashion photo. Outfit to wear: {', '.join(product_descs)}. Preserve the person's face and body structure. High quality. Safety: No nudity."
        contents = [prompt, genai_types.Part.from_bytes(data=base64.b64decode(raw_b64), mime_type=mime)]
        for product in products:
            if product.get("imageUrl"):
                prod_data = resolve_image(product["imageUrl"], None)
                if prod_data:
                    p_b64, p_mime = extract_base64(prod_data)
                    contents.append(f"Garment reference: {product.get('name', '')}")
                    contents.append(genai_types.Part.from_bytes(data=base64.b64decode(p_b64), mime_type=p_mime))
        response = client.models.generate_content(model="gemini-2.0-flash-exp", contents=contents)
        for part in response.candidates[0].content.parts:
            if hasattr(part, "inline_data") and part.inline_data:
                encoded = base64.b64encode(part.inline_data.data).decode()
                return f"data:{part.inline_data.mime_type};base64,{encoded}"
    except Exception as e:
        print(f"Gemini tryon error: {e}")
    return None


async def gemini_tryon_with_garment(person_data: str, garment_data: str) -> Optional[str]:
    if not client:
        return None
    try:
        raw_b64, mime = extract_base64(person_data)
        g_b64, g_mime = extract_base64(garment_data)
        prompt = "Virtual Try-On: Show the person wearing the garment from the second image. Preserve the person's face, skin tone, body structure and pose exactly. Replace only the clothing with the garment. High quality editorial fashion photo. No nudity."
        contents = [
            prompt,
            genai_types.Part.from_bytes(data=base64.b64decode(raw_b64), mime_type=mime),
            "Garment to wear:",
            genai_types.Part.from_bytes(data=base64.b64decode(g_b64), mime_type=g_mime),
        ]
        response = client.models.generate_content(
            model="gemini-2.0-flash-exp",
            contents=contents,
            config=genai_types.GenerateContentConfig(response_modalities=["IMAGE", "TEXT"])
        )
        for part in response.candidates[0].content.parts:
            if hasattr(part, "inline_data") and part.inline_data:
                encoded = base64.b64encode(part.inline_data.data).decode()
                return f"data:{part.inline_data.mime_type};base64,{encoded}"
    except Exception as e:
        print(f"Gemini garment tryon error: {e}")
    return None


# --- Models ---

class EnhancePhotoRequest(BaseModel):
    imageUrl: Optional[str] = None
    base64Image: Optional[str] = None


class TryOnRequest(BaseModel):
    userPhotoUrl: Optional[str] = None
    userPhotoBase64: Optional[str] = None
    products: Optional[List[dict]] = []
    provider: Optional[str] = "gemini"


class TryOnMultiRequest(BaseModel):
    personImageUrl: Optional[str] = None
    personImageBase64: Optional[str] = None
    garmentImageUrl: Optional[str] = None
    garmentImageBase64: Optional[str] = None
    provider: Optional[str] = "gemini"
    category: Optional[str] = "Upper body"
    garmentClass: Optional[str] = "UPPER_BODY"


class ChatRequest(BaseModel):
    history: List[dict]
    message: str
    outfitContext: str = ""
    closetInventory: str = ""


class SearchRequest(BaseModel):
    query: str
    gender: Optional[str] = None


class AnalyzeItemRequest(BaseModel):
    imageUrl: Optional[str] = None
    base64Image: Optional[str] = None


class GenerateStealLookRequest(BaseModel):
    userPhotoUrl: Optional[str] = None
    inspirationPhotoUrl: Optional[str] = None
    userPhoto: Optional[str] = None
    inspirationPhoto: Optional[str] = None
    mode: str = "full"


class Generate360ViewRequest(BaseModel):
    imageUrl: Optional[str] = None
    imageBase64: Optional[str] = None


class DetectSizeRequest(BaseModel):
    imageUrl: Optional[str] = None
    base64Image: Optional[str] = None


# --- Endpoints ---

@app.get("/list-providers")
async def list_providers():
    """Return which AI providers are configured."""
    providers = [
        {
            "id": "gemini",
            "name": "Gemini Flash",
            "label": "⚡ Gemini Flash",
            "available": bool(GEMINI_API_KEY),
            "description": "Google Gemini 2.0 Flash (fast)"
        },
        {
            "id": "kling",
            "name": "Kling AI",
            "label": "🤖 Kling AI",
            "available": bool(KLING_AI_API_KEY and KLING_AI_SECRET_KEY),
            "description": "Kolors Virtual Try-On (high quality)"
        },
        {
            "id": "segmind",
            "name": "Segmind",
            "label": "🎨 Segmind",
            "available": bool(SEGMIND_API_KEY),
            "description": "Try-On Diffusion API"
        },
        {
            "id": "nova",
            "name": "Nova Canvas",
            "label": "☁️ Nova Canvas",
            "available": bool(AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY),
            "description": "Amazon Nova Canvas (AWS Bedrock)"
        },
        {
            "id": "flux2",
            "name": "FLUX.2 Pro",
            "label": "🔥 FLUX.2 Pro",
            "available": bool(BFL_API_KEY),
            "description": "BFL FLUX.2 [PRO] high quality"
        },
        {
            "id": "luma",
            "name": "Luma AI",
            "label": "✨ Luma Photon",
            "available": bool(LUMA_AI_API_KEY),
            "description": "Luma AI Photon-1 image model"
        },
    ]
    return {"providers": providers}


@app.post("/enhance-photo")
async def enhance_photo(req: EnhancePhotoRequest):
    image_data = resolve_image(req.imageUrl, req.base64Image)
    if not image_data:
        raise HTTPException(status_code=400, detail="No image provided")
    if not client:
        return {"enhancedImage": image_data}
    try:
        raw_b64, mime = extract_base64(image_data)
        response = client.models.generate_content(
            model="gemini-2.0-flash-exp",
            contents=[
                "Enhance this photo to a professional fashion studio quality. Preserve face identity. High resolution. Safety: No nudity.",
                genai_types.Part.from_bytes(data=base64.b64decode(raw_b64), mime_type=mime)
            ]
        )
        for part in response.candidates[0].content.parts:
            if hasattr(part, "inline_data") and part.inline_data:
                encoded = base64.b64encode(part.inline_data.data).decode()
                return {"enhancedImage": f"data:{part.inline_data.mime_type};base64,{encoded}"}
    except Exception as e:
        print(f"Enhance photo error: {e}")
    return {"enhancedImage": image_data}


@app.post("/generate-tryon")
async def generate_tryon(req: TryOnRequest):
    """Generate virtual try-on — supports multiple AI providers."""
    import asyncio
    image_data = resolve_image(req.userPhotoUrl, req.userPhotoBase64)
    if not image_data:
        raise HTTPException(status_code=400, detail="No user photo provided")

    provider = (req.provider or "gemini").lower()
    result_image = None

    # Gemini is the default/fallback
    if provider == "gemini" or not provider:
        result_image = await gemini_tryon(image_data, req.products or [])
    # Other providers need a garment image from product URL
    elif provider in ("kling", "segmind", "nova", "flux2", "luma"):
        garment_data = None
        if req.products and len(req.products) > 0:
            first = req.products[0]
            garment_data = resolve_image(first.get("imageUrl"), None)

        if garment_data:
            if provider == "kling":
                result_image = await kling_tryon(image_data, garment_data)
            elif provider == "segmind":
                cat = "Upper body"
                if req.products:
                    cat_map = {"bottom": "Lower body", "one-piece": "Dress"}
                    cat = cat_map.get(req.products[0].get("category", ""), "Upper body")
                result_image = await segmind_tryon(image_data, garment_data, cat)
            elif provider == "nova":
                gc_map = {"bottom": "LOWER_BODY", "one-piece": "FULL_BODY", "shoes": "FOOTWEAR"}
                gc = "UPPER_BODY"
                if req.products:
                    gc = gc_map.get(req.products[0].get("category", ""), "UPPER_BODY")
                result_image = await nova_canvas_tryon(image_data, garment_data, gc)
            elif provider == "flux2":
                result_image = await flux2_tryon(image_data, garment_data)
            elif provider == "luma":
                result_image = await luma_tryon(image_data, garment_data)

        # Fallback to Gemini if provider failed or no garment image
        if not result_image:
            print(f"Provider {provider} failed or no garment — falling back to Gemini")
            result_image = await gemini_tryon(image_data, req.products or [])

    if not result_image:
        return {"generatedImage": image_data}
    return {"generatedImage": result_image}


@app.post("/tryon-multi")
async def tryon_multi(req: TryOnMultiRequest):
    """Two-image try-on: person photo + garment photo → result."""
    import asyncio
    person_data = resolve_image(req.personImageUrl, req.personImageBase64)
    garment_data = resolve_image(req.garmentImageUrl, req.garmentImageBase64)

    if not person_data:
        raise HTTPException(status_code=400, detail="No person image provided")
    if not garment_data:
        raise HTTPException(status_code=400, detail="No garment image provided")

    provider = (req.provider or "gemini").lower()
    result_image = None

    if provider == "kling":
        result_image = await kling_tryon(person_data, garment_data)
    elif provider == "segmind":
        result_image = await segmind_tryon(person_data, garment_data, req.category or "Upper body")
    elif provider == "nova":
        result_image = await nova_canvas_tryon(person_data, garment_data, req.garmentClass or "UPPER_BODY")
    elif provider == "flux2":
        result_image = await flux2_tryon(person_data, garment_data)
    elif provider == "luma":
        result_image = await luma_tryon(person_data, garment_data)
    else:
        result_image = await gemini_tryon_with_garment(person_data, garment_data)

    if not result_image:
        # Gemini fallback
        result_image = await gemini_tryon_with_garment(person_data, garment_data)

    if not result_image:
        return {"generatedImage": person_data}
    return {"generatedImage": result_image}


@app.post("/nano-banana")
async def nano_banana(req: TryOnRequest):
    """Nano Banana AI: text-prompt-based outfit generation."""
    image_data = resolve_image(req.userPhotoUrl, req.userPhotoBase64)
    if not image_data:
        raise HTTPException(status_code=400, detail="No user photo provided")

    prompt_text = req.products[0].get("name", "") if req.products else "stylish fashion outfit"
    provider = (req.provider or "gemini").lower()

    # Try Local Flask Pipeline first
    flask_url = os.environ.get("FLASK_BACKEND_URL", "http://127.0.0.1:5555")
    try:
        async with httpx.AsyncClient(timeout=180) as http_client:
            resp = await http_client.post(
                f"{flask_url}/nano-banana",
                json={"person_image": image_data, "prompt": prompt_text}
            )
            if resp.status_code == 200:
                return resp.json()
    except Exception as e:
        print(f"Local Nano Banana failed: {e}")

    # FLUX.2 provider
    if provider == "flux2" and BFL_API_KEY:
        headers = {"x-key": BFL_API_KEY, "Content-Type": "application/json"}
        raw_b64, _ = extract_base64(image_data)
        body = {
            "prompt": f"{prompt_text}, fashion editorial photography, high quality, professional studio",
            "image_prompt": raw_b64,
            "width": 768,
            "height": 1024,
        }
        try:
            async with httpx.AsyncClient(timeout=60) as http:
                resp = await http.post("https://api.bfl.ml/v1/flux-pro-1.1", headers=headers, json=body)
                if resp.status_code == 200:
                    task_id = resp.json().get("id")
                    if task_id:
                        for _ in range(30):
                            import asyncio
                            await asyncio.sleep(2)
                            r = await http.get(f"https://api.bfl.ml/v1/get_result?id={task_id}", headers=headers)
                            if r.status_code == 200:
                                rd = r.json()
                                if rd.get("status") == "Ready":
                                    url = rd.get("result", {}).get("sample")
                                    if url:
                                        img_r = await http.get(url)
                                        b64 = base64.b64encode(img_r.content).decode()
                                        return {"generatedImage": f"data:image/jpeg;base64,{b64}"}
        except Exception as e:
            print(f"FLUX.2 nano banana error: {e}")

    # Gemini fallback
    if not client:
        return {"generatedImage": image_data}
    try:
        raw_b64, mime = extract_base64(image_data)
        system_prompt = f'NANO BANANA AI Fashion Service: Re-render the person wearing: "{prompt_text}". Preserve face, hair, and body. High-end fashion editorial quality. Safety: No nudity.'
        response = client.models.generate_content(
            model="gemini-2.0-flash-exp",
            contents=[system_prompt, genai_types.Part.from_bytes(data=base64.b64decode(raw_b64), mime_type=mime)]
        )
        for part in response.candidates[0].content.parts:
            if hasattr(part, "inline_data") and part.inline_data:
                encoded = base64.b64encode(part.inline_data.data).decode()
                return {"generatedImage": f"data:{part.inline_data.mime_type};base64,{encoded}"}
    except Exception as e:
        print(f"Nano Banana Gemini error: {e}")
    return {"generatedImage": image_data}


@app.post("/chat-stylist")
async def chat_stylist(req: ChatRequest):
    if not client:
        return {"text": "AI stylist is unavailable — please add your GEMINI_API_KEY."}
    try:
        history_parts = []
        for h in req.history:
            role = "user" if h["role"] == "user" else "model"
            text = " ".join(p["text"] for p in h.get("parts", []))
            history_parts.append(genai_types.Content(role=role, parts=[genai_types.Part.from_text(text=text)]))
        full_message = f"You are a professional fashion stylist AI.\nContext - Currently wearing: {req.outfitContext}\nCloset items: {req.closetInventory}\n\nUser: {req.message}"
        history_parts.append(genai_types.Content(role="user", parts=[genai_types.Part.from_text(text=full_message)]))
        response = client.models.generate_content(model="gemini-1.5-flash", contents=history_parts)
        return {"text": response.text}
    except Exception as e:
        print(f"Chat stylist error: {e}")
        return {"text": "I'm having trouble connecting right now. Please try again."}


# --- Mock Catalog ---
MOCK_CATALOG = [
    {"id": "m-1",  "name": "Classic Logo Hoodie",      "brand": "Stussy",       "price": "$120", "category": "top",      "description": "Iconic Stussy logo hoodie.",         "imageUrl": "https://images.unsplash.com/photo-1556821840-3a63f15732ce?w=400", "source": "mock"},
    {"id": "m-2",  "name": "Reverse Weave Hoodie",     "brand": "Champion",     "price": "$75",  "category": "top",      "description": "Champion reverse weave hoodie.",     "imageUrl": "https://images.unsplash.com/photo-1578932750294-f5075e85f44a?w=400", "source": "mock"},
    {"id": "m-3",  "name": "Essential Fleece Hoodie",  "brand": "Nike",         "price": "$65",  "category": "top",      "description": "Nike essential fleece hoodie.",      "imageUrl": "https://images.unsplash.com/photo-1509942774463-acf339cf87d5?w=400", "source": "mock"},
    {"id": "m-4",  "name": "Box Logo Hoodie",          "brand": "Supreme",      "price": "$168", "category": "top",      "description": "Supreme box logo hoodie.",           "imageUrl": "https://images.unsplash.com/photo-1620799140408-edc6dcb6d633?w=400", "source": "mock"},
    {"id": "m-5",  "name": "OG Hoodie",                "brand": "Carhartt WIP", "price": "$110", "category": "top",      "description": "Carhartt WIP signature hoodie.",     "imageUrl": "https://images.unsplash.com/photo-1614093302611-8efc4c4b6abc?w=400", "source": "mock"},
    {"id": "m-6",  "name": "Oversized Graphic Tee",    "brand": "Off-White",    "price": "$295", "category": "top",      "description": "Off-White diagonal stripe tee.",     "imageUrl": "https://images.unsplash.com/photo-1583743814966-8936f5b7be1a?w=400", "source": "mock"},
    {"id": "m-7",  "name": "Logo Crew Neck Tee",       "brand": "Polo Ralph Lauren","price": "$45","category": "top",   "description": "Classic Polo RL logo tee.",          "imageUrl": "https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=400", "source": "mock"},
    {"id": "m-8",  "name": "Basic Tee 3-Pack",         "brand": "Uniqlo",       "price": "$29",  "category": "top",      "description": "Uniqlo smooth cotton crew neck tee.", "imageUrl": "https://images.unsplash.com/photo-1503341455253-b2e723bb3dbb?w=400", "source": "mock"},
    {"id": "m-9",  "name": "Detroit Jacket",           "brand": "Carhartt",     "price": "$180", "category": "outerwear","description": "Classic Detroit jacket.",             "imageUrl": "https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=400", "source": "mock"},
    {"id": "m-10", "name": "Varsity Bomber Jacket",    "brand": "Alpha Industries","price": "$250","category":"outerwear","description": "Classic MA-1 varsity bomber.",       "imageUrl": "https://images.unsplash.com/photo-1548883354-94bcfe321cbb?w=400", "source": "mock"},
    {"id": "m-11", "name": "501 Original Jeans",       "brand": "Levi's",       "price": "$110", "category": "bottom",   "description": "Straight leg medium wash jeans.",    "imageUrl": "https://images.unsplash.com/photo-1542272604-787c3835535d?w=400", "source": "mock"},
    {"id": "m-12", "name": "Cargo Pants",              "brand": "Dickies",      "price": "$55",  "category": "bottom",   "description": "Relaxed fit cargo pants.",            "imageUrl": "https://images.unsplash.com/photo-1565084888279-aca607bb7f82?w=400", "source": "mock"},
    {"id": "m-13", "name": "Air Force 1 Low",          "brand": "Nike",         "price": "$110", "category": "shoes",    "description": "Classic Nike Air Force 1 Low.",      "imageUrl": "https://images.unsplash.com/photo-1600185365926-3a2ce3cdb9eb?w=400", "source": "mock"},
    {"id": "m-14", "name": "Stan Smith",               "brand": "Adidas",       "price": "$90",  "category": "shoes",    "description": "Adidas Stan Smith leather sneakers.", "imageUrl": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=400", "source": "mock"},
    {"id": "m-15", "name": "Slip Dress",               "brand": "Reformation",  "price": "$218", "category": "one-piece","description": "Reformation slip midi dress.",        "imageUrl": "https://images.unsplash.com/photo-1496747611176-843222e1e57c?w=400", "source": "mock"},
    {"id": "m-16", "name": "Wrap Dress",               "brand": "DVF",          "price": "$368", "category": "one-piece","description": "DVF iconic wrap dress.",              "imageUrl": "https://images.unsplash.com/photo-1515372039744-b8f02a3ae446?w=400", "source": "mock"},
    {"id": "m-17", "name": "Oxford Button Down",       "brand": "Polo Ralph Lauren","price":"$95","category": "top",     "description": "Crisp cotton oxford shirt.",          "imageUrl": "https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=400", "source": "mock"},
    {"id": "m-18", "name": "Flannel Shirt",            "brand": "Pendleton",    "price": "$110", "category": "top",      "description": "Pendleton wool flannel shirt.",       "imageUrl": "https://images.unsplash.com/photo-1602810318383-e386cc2a3ccf?w=400", "source": "mock"},
    {"id": "m-19", "name": "Bucket Hat",               "brand": "Kangol",       "price": "$55",  "category": "accessory","description": "Iconic Kangol wool bucket hat.",      "imageUrl": "https://images.unsplash.com/photo-1521369909029-2afed882baee?w=400", "source": "mock"},
    {"id": "m-20", "name": "Wide Leg Trousers",        "brand": "Zara",         "price": "$49",  "category": "bottom",   "description": "Wide leg tailored trousers.",         "imageUrl": "https://images.unsplash.com/photo-1594938298603-c8148c4b4f36?w=400", "source": "mock"},
]

CATEGORY_KEYWORDS = {
    "top":      ["hoodie", "tee", "shirt", "blouse", "sweater", "sweatshirt", "top", "polo", "tank", "jersey", "knit", "pullover", "crewneck", "cardigan"],
    "bottom":   ["jeans", "pants", "trousers", "shorts", "skirt", "chino", "legging", "denim", "cargo", "jogger"],
    "outerwear":["jacket", "coat", "blazer", "parka", "vest", "windbreaker", "anorak", "bomber", "overcoat"],
    "shoes":    ["shoe", "sneaker", "boot", "heel", "sandal", "loafer", "trainer", "kicks", "footwear"],
    "one-piece":["dress", "jumpsuit", "romper", "gown", "mini", "midi", "maxi"],
    "accessory":["bag", "hat", "cap", "belt", "scarf", "watch", "sunglasses", "jewelry", "necklace", "bracelet", "earring", "backpack", "wallet", "bandana"],
}

def infer_category_from_query(query: str) -> Optional[str]:
    q = query.lower()
    for cat, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in q for kw in keywords):
            return cat
    return None

def search_mock_catalog(query: str, gender: Optional[str] = None) -> list:
    q = query.lower()
    words = [w for w in q.split() if len(w) > 2]
    matches = []
    for product in MOCK_CATALOG:
        score = 0
        searchable = f"{product['name']} {product['brand']} {product['category']} {product['description']}".lower()
        for word in words:
            if word in searchable:
                score += 1
        if score > 0:
            matches.append((score, product))
    matches.sort(key=lambda x: x[0], reverse=True)
    if not matches:
        cat = infer_category_from_query(query)
        if cat:
            cat_products = [p for p in MOCK_CATALOG if p["category"] == cat]
            return cat_products[:6] if cat_products else MOCK_CATALOG[:6]
        return MOCK_CATALOG[:6]
    return [m[1] for m in matches[:6]]


@app.post("/search-products")
async def search_products(req: SearchRequest):
    searchapi_key = os.environ.get("SEARCHAPI_API_KEY", "")
    products = []
    if searchapi_key:
        full_query = f"{req.query} {req.gender or ''}".strip()
        try:
            async with httpx.AsyncClient(timeout=10) as http_client:
                resp = await http_client.get(
                    "https://www.searchapi.io/api/v1/search",
                    params={"engine": "google_shopping", "q": full_query, "api_key": searchapi_key, "num": 6}
                )
                if resp.status_code == 200:
                    data = resp.json()
                    for i, item in enumerate(data.get("shopping_results", [])[:6]):
                        products.append({
                            "id": f"sp-{i}", "name": item.get("title", ""),
                            "brand": item.get("source", "Unknown"), "price": item.get("price", "Check price"),
                            "category": infer_category_from_query(item.get("title", "")),
                            "description": item.get("snippet", ""), "url": item.get("product_link", ""),
                            "imageUrl": item.get("thumbnail", ""), "source": "search"
                        })
        except Exception as e:
            print(f"SearchAPI error: {e}")
    if not products and GEMINI_API_KEY and client:
        try:
            prompt = f'Generate 6 fashion product suggestions for: "{req.query}" {req.gender or ""}. Return JSON array with fields: name, brand, price (e.g. "$99"), category (top/bottom/shoes/outerwear/one-piece/accessory), description.'
            response = client.models.generate_content(model="gemini-1.5-flash", contents=prompt, config={"response_mime_type": "application/json"})
            items = json.loads(response.text)
            products = [{"id": f"gen-{i}", "source": "generated", "imageUrl": "", **item} for i, item in enumerate(items)]
        except Exception as e:
            print(f"Gemini fallback error: {e}")
    if not products:
        products = search_mock_catalog(req.query, req.gender)
    return {"products": products}


@app.post("/analyze-closet-item")
async def analyze_closet_item(req: AnalyzeItemRequest):
    image_data = resolve_image(req.imageUrl, req.base64Image)
    if not image_data:
        raise HTTPException(status_code=400, detail="No image provided")
    if not client:
        return {"item": {"category": "top", "name": "Clothing Item", "brand": "Unknown", "color": "Unknown", "price": "Owned", "source": "closet", "description": "Add GEMINI_API_KEY for auto-analysis."}}
    try:
        raw_b64, mime = extract_base64(image_data)
        prompt = 'Analyze this clothing item. Return valid JSON only: {"category": "top|bottom|shoes|outerwear|one-piece|accessory", "name": "item name", "brand": "brand or Unknown", "color": "color"}'
        response = client.models.generate_content(model="gemini-1.5-flash", contents=[prompt, genai_types.Part.from_bytes(data=base64.b64decode(raw_b64), mime_type=mime)])
        item = json.loads(response.text)
        item["description"] = f"A {item.get('color', '')} {item.get('name', '')} by {item.get('brand', '')}"
        item["price"] = "Owned"
        item["source"] = "closet"
        return {"item": item}
    except Exception as e:
        print(f"Analyze closet item error: {e}")
        return {"item": {"category": "top", "name": "Item", "brand": "Unknown", "color": "Unknown", "price": "Owned", "source": "closet"}}


@app.post("/analyze-inspiration")
async def analyze_inspiration(req: AnalyzeItemRequest):
    image_data = resolve_image(req.imageUrl, req.base64Image)
    if not image_data:
        raise HTTPException(status_code=400, detail="No image provided")
    if not client:
        return {"analysis": None}
    try:
        raw_b64, mime = extract_base64(image_data)
        prompt = 'Analyze this outfit photo. Suggest 3 price tiers. Return JSON: {"totalCost": {"luxury": "$X", "mid": "$X", "budget": "$X"}, "items": [{"category": "top", "luxury": {"name": "...", "brand": "...", "price": "..."}, "mid": {"name": "...", "brand": "...", "price": "..."}, "budget": {"name": "...", "brand": "...", "price": "..."}}]}'
        response = client.models.generate_content(model="gemini-1.5-pro", contents=[prompt, genai_types.Part.from_bytes(data=base64.b64decode(raw_b64), mime_type=mime)])
        analysis = json.loads(response.text)
        return {"analysis": analysis}
    except Exception as e:
        print(f"Analyze inspiration error: {e}")
        return {"analysis": None}


@app.post("/steal-the-look")
async def steal_the_look(req: GenerateStealLookRequest):
    user_data = resolve_image(req.userPhotoUrl, req.userPhoto)
    inspo_data = resolve_image(req.inspirationPhotoUrl, req.inspirationPhoto)
    if not user_data or not inspo_data:
        raise HTTPException(status_code=400, detail="Both user photo and inspiration photo required")
    if not client:
        return {"generatedImage": user_data}
    try:
        user_b64, user_mime = extract_base64(user_data)
        inspo_b64, inspo_mime = extract_base64(inspo_data)
        mode_instructions = {
            "full": "Transfer the complete outfit from the inspiration photo to the person.",
            "top": "Transfer only the upper body clothing from the inspiration photo.",
            "bottom": "Transfer only the lower body clothing from the inspiration photo."
        }
        prompt = f"Virtual fashion styling: {mode_instructions.get(req.mode, mode_instructions['full'])} Preserve face identity. Safety: No nudity."
        response = client.models.generate_content(
            model="gemini-2.0-flash-exp",
            contents=[prompt, genai_types.Part.from_bytes(data=base64.b64decode(user_b64), mime_type=user_mime), "Style inspiration:", genai_types.Part.from_bytes(data=base64.b64decode(inspo_b64), mime_type=inspo_mime)]
        )
        for part in response.candidates[0].content.parts:
            if hasattr(part, "inline_data") and part.inline_data:
                encoded = base64.b64encode(part.inline_data.data).decode()
                return {"generatedImage": f"data:{part.inline_data.mime_type};base64,{encoded}"}
    except Exception as e:
        print(f"Steal the look error: {e}")
    return {"generatedImage": user_data}


@app.post("/detect-size")
async def detect_size(req: DetectSizeRequest):
    if not client:
        return {"size": "M", "measurements": {"chest": "38-40\"", "waist": "30-32\"", "hips": "38-40\""}, "confidence": "low", "note": "Add GEMINI_API_KEY for accurate size detection."}
    image_data = resolve_image(req.imageUrl, req.base64Image)
    if not image_data:
        return {"size": "M", "confidence": "low", "note": "No image provided"}
    try:
        raw_b64, mime = extract_base64(image_data)
        prompt = '''Analyze this person's photo and estimate their clothing size. Return ONLY valid JSON (no markdown):
{"size": "XS|S|M|L|XL|XXL", "measurements": {"chest": "estimate e.g. 38-40\\"", "waist": "estimate e.g. 30-32\\"", "hips": "estimate e.g. 36-38\\""}, "build": "slim|athletic|average|broad", "confidence": "medium"}'''
        response = client.models.generate_content(model="gemini-1.5-flash", contents=[prompt, genai_types.Part.from_bytes(data=base64.b64decode(raw_b64), mime_type=mime)])
        text = response.text.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        return json.loads(text)
    except Exception as e:
        print(f"Detect size error: {e}")
        return {"size": "M", "measurements": {"chest": "38-40\"", "waist": "30-32\"", "hips": "38-40\""}, "confidence": "low"}


@app.get("/health")
async def health():
    return {"status": "ok", "gemini_configured": bool(GEMINI_API_KEY), "version": "2.0.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
