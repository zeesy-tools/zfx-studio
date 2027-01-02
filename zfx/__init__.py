"""ZFX Studio native engine (original code, MIT). No network or API key is needed to render."""
__version__ = "0.7.1"
import os
# onnxruntime (speech detection) reports usage to Microsoft unless told not to, and reads this when it loads; the second line is for Hugging Face
os.environ["ORT_DISABLE_TELEMETRY"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
