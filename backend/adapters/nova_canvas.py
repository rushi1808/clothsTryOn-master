"""
Amazon Nova Canvas Virtual Try-On Adapter
Based on OpenTryOn project - https://github.com/tryonlabs/opentryon
"""

import base64
import json
import os
import io
import logging
from typing import Optional

logger = logging.getLogger(__name__)

def _pil_or_bytes(data):
    """Try to return PIL Image. Falls back gracefully if PIL not installed."""
    try:
        from PIL import Image
        if isinstance(data, Image.Image):
            return data
        buf = io.BytesIO(data)
        return Image.open(buf)
    except ImportError:
        return data


class AmazonNovaCanvasVTONAdapter:
    """
    Virtual Try-On using Amazon Nova Canvas via AWS Bedrock.
    Requires: boto3, AWS credentials in env or .env
    """

    DEFAULT_MODEL_ID = "amazon.nova-canvas-v1:0"
    VALID_REGIONS = ["us-east-1", "ap-northeast-1", "eu-west-1"]

    def __init__(self, region: Optional[str] = None, model_id: Optional[str] = None):
        self.region = region or os.environ.get("AMAZON_NOVA_REGION", "us-east-1")
        self.model_id = model_id or os.environ.get("AMAZON_NOVA_MODEL_ID", self.DEFAULT_MODEL_ID)
        self._client = None

    def _get_client(self):
        if self._client is None:
            try:
                import boto3
            except ImportError:
                raise RuntimeError("boto3 is required for Amazon Nova Canvas. Install with: pip install boto3")
            
            access_key = os.environ.get("AWS_ACCESS_KEY_ID")
            secret_key = os.environ.get("AWS_SECRET_ACCESS_KEY")

            if access_key and secret_key:
                self._client = boto3.client(
                    "bedrock-runtime",
                    region_name=self.region,
                    aws_access_key_id=access_key,
                    aws_secret_access_key=secret_key,
                )
            else:
                # Fall back to default AWS credential chain (CLI, IAM role, etc.)
                self._client = boto3.client("bedrock-runtime", region_name=self.region)

        return self._client

    def _image_to_base64(self, image_input) -> str:
        """Convert file path, data URI, or bytes to raw base64 string."""
        if isinstance(image_input, str):
            if image_input.startswith("data:"):
                return image_input.split(",", 1)[1]
            if os.path.isfile(image_input):
                with open(image_input, "rb") as f:
                    return base64.b64encode(f.read()).decode()
            # Assume it's already raw base64
            return image_input
        if isinstance(image_input, bytes):
            return base64.b64encode(image_input).decode()
        # PIL image
        try:
            from PIL import Image
            import io as _io
            if isinstance(image_input, Image.Image):
                buf = _io.BytesIO()
                image_input.save(buf, format="JPEG")
                return base64.b64encode(buf.getvalue()).decode()
        except ImportError:
            pass
        raise ValueError(f"Unsupported image type: {type(image_input)}")

    def generate(
        self,
        source_image,
        reference_image,
        mask_type: str = "GARMENT",
        garment_class: str = "UPPER_BODY",
        mask_image=None,
        num_images: int = 1,
    ) -> list:
        """
        Generate virtual try-on image(s).
        Returns list of base64-encoded PNG strings.
        """
        client = self._get_client()

        source_b64 = self._image_to_base64(source_image)
        reference_b64 = self._image_to_base64(reference_image)

        body = {
            "taskType": "VIRTUAL_TRY_ON",
            "virtualTryOnParams": {
                "sourceImage": source_b64,
                "referenceImage": reference_b64,
                "maskType": mask_type,
            },
            "imageGenerationConfig": {"numberOfImages": num_images},
        }

        if mask_type == "GARMENT":
            body["virtualTryOnParams"]["garmentClass"] = garment_class
        elif mask_type == "IMAGE" and mask_image:
            body["virtualTryOnParams"]["maskImage"] = self._image_to_base64(mask_image)

        response = client.invoke_model(
            modelId=self.model_id,
            body=json.dumps(body),
            contentType="application/json",
            accept="application/json",
        )

        result = json.loads(response["body"].read())
        images_b64 = []
        for img in result.get("images", []):
            images_b64.append(img)

        return images_b64  # list of raw base64 strings

    def generate_and_decode(
        self,
        source_image,
        reference_image,
        mask_type: str = "GARMENT",
        garment_class: str = "UPPER_BODY",
        mask_image=None,
    ):
        """Returns list of base64 data URIs (data:image/png;base64,...)."""
        images_b64 = self.generate(
            source_image, reference_image, mask_type, garment_class, mask_image
        )
        return [f"data:image/png;base64,{b64}" for b64 in images_b64]
