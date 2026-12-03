"""Upload the IncidentIQ-RCA LoRA adapter to Kaggle Models (account: paritoshk).

Run from ~/Downloads/incidentiq-v3/release:
    ~/.hf-venv/bin/pip install -U kagglehub
    ~/.hf-venv/bin/python kaggle_upload.py

Credentials: kagglehub.login() asks for your Kaggle username and API key
(kaggle.com -> Settings -> API -> Create New Token). Nothing is stored in this repo.
A newly created Kaggle model is private until you make it public on kaggle.com.
"""
from pathlib import Path

import kagglehub

HANDLE = "paritoshk/incidentiq-rca-qwen3.5-4b-lora/transformers/v1"
MODEL_DIR = Path(__file__).resolve().parent / "hf"

assert (MODEL_DIR / "adapter_model.safetensors").exists(), f"adapter not found in {MODEL_DIR}"

kagglehub.login()
kagglehub.model_upload(
    handle=HANDLE,
    local_model_dir=str(MODEL_DIR),
    license_name="Apache 2.0",
    version_notes=(
        "LoRA adapter (r=32, alpha=64) for Qwen/Qwen3.5-4B, trained with Adaption AutoScientist "
        "run ffabfe58. Same files as huggingface.co/paritoshuk/IncidentIQ-RCA-Qwen3.5-4B-LoRA."
    ),
)
print("Done:", "https://www.kaggle.com/models/" + HANDLE.rsplit("/", 2)[0])
