"""Tiny local LLM (google/flan-t5-small, ~80M params, CPU only) that writes a short narrative.
The model files are baked into the Docker image at /opt/model, so no internet is needed at runtime."""
import os
import threading

_lock = threading.Lock()
_tok = None
_model = None


def _load():
    global _tok, _model
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    torch.set_num_threads(int(os.getenv("TORCH_THREADS", "2")))
    path = os.getenv("MODEL_PATH", "/opt/model")
    _tok = AutoTokenizer.from_pretrained(path)
    _model = AutoModelForSeq2SeqLM.from_pretrained(path)
    _model.eval()


def narrate(facts: str) -> str:
    if os.getenv("LLM_ENABLED", "true").lower() != "true":
        raise RuntimeError("LLM disabled")
    with _lock:
        if _model is None:
            _load()
        prompt = "Summarize the reliability status of this service for an on-call engineer: " + facts
        inputs = _tok(prompt, return_tensors="pt", truncation=True, max_length=512)
        ids = _model.generate(**inputs, max_new_tokens=96, num_beams=2)
        return _tok.decode(ids[0], skip_special_tokens=True).strip()
