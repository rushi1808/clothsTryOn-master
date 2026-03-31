import os
import sys
import logging

# Configure logging to show progress
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("Warmup")

print("="*60)
print(" NANO BANANA AI - FULL MODEL INITIALIZATION ")
print("="*60)

try:
    import torch
    print(f"Python Version: {sys.version}")
    print(f"PyTorch Version: {torch.__version__}")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Target Device: {device.upper()}")
    if device == "cuda":
        print(f"GPU Name: {torch.cuda.get_device_name(0)}")
except ImportError:
    print("CRITICAL: PyTorch not found. Please install torch.")
    sys.exit(1)

print("\nStep 1: Initializing Stable Diffusion Inpainting Pipeline...")
print("Note: This will download ~5GB of data if not already cached.\n")

sys.path.append(os.path.join(os.getcwd(), 'backend'))

try:
    from pipeline.skin_inpainting import _load_pipeline
    pipe = _load_pipeline()
    if pipe:
        print("\nSUCCESS: Model loaded and ready.")
        print(f"Pipeline saved in: {os.path.expanduser('~/.cache/huggingface/hub')}")
    else:
        print("\nFAILURE: Model initialization failed. Check logs.")
except Exception as e:
    print(f"\nERROR during initialization: {e}")

print("\n" + "="*60)
print(" INITIALIZATION COMPLETE ")
print("="*60)
