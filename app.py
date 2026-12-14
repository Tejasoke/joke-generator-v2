"""
Hugging Face Spaces (Gradio + ZeroGPU) entry point.
Runs dphn/Dolphin3.0-Llama3.2-3B (uncensored) on ZeroGPU (@spaces.GPU),
mounts Gradio at /gradio, and serves the React SPA + FastAPI API on port 7860.
"""

import os
import re
import json
import random
import asyncio
import threading
from pathlib import Path

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

try:
    import spaces
    from spaces.zero.errors import ZeroGPUQuotaExceeded
    HAS_SPACES = True
except ImportError:
    HAS_SPACES = False

    class ZeroGPUQuotaExceeded(Exception):
        pass

    class _SpacesFallback:
        @staticmethod
        def GPU(*d_args, **d_kwargs):
            def decorator(fn):
                return fn
            if d_args and callable(d_args[0]):
                return d_args[0]
            return decorator

    spaces = _SpacesFallback()

import torch
import httpx
import gradio as gr
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from transformers import AutoModelForCausalLM, AutoTokenizer

try:
    from transformers import BitsAndBytesConfig
    HAS_BNB = True
except ImportError:
    BitsAndBytesConfig = None
    HAS_BNB = False

import main as core

# ---------------------------------------------------------------------------
# Model Setup (8B 4-bit on ZeroGPU, with automatic 3B / GPT-2 fallbacks)
# ---------------------------------------------------------------------------
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

DEFAULT_CANDIDATE_MODELS = [
    ("dphn/Dolphin3.0-Llama3.1-8B", True),
    ("dphn/Dolphin3.0-Llama3.2-3B", False),
    ("Qwen/Qwen2.5-3B-Instruct", False),
    ("tejasoke/joke-generator-gpt2", False),
]
_env_model = os.getenv("ZEROGPU_MODEL_ID", "").strip()
CANDIDATE_MODELS = (
    [(_env_model, "8b" in _env_model.lower())] + [c for c in DEFAULT_CANDIDATE_MODELS if c[0] != _env_model]
    if _env_model
    else DEFAULT_CANDIDATE_MODELS
)

load_dtype = torch.bfloat16 if torch.cuda.is_available() or HAS_SPACES else torch.float32
tokenizer = None
model = None
ZEROGPU_MODEL_ID = ""
USING_4BIT = False

if not GROQ_API_KEY:
    for candidate_id, use_4bit in CANDIDATE_MODELS:
        try:
            print(f"[zerogpu] Loading tokenizer & weights for {candidate_id} (4bit={use_4bit})...")
            tok = AutoTokenizer.from_pretrained(candidate_id, use_fast=True)
            if tok.pad_token_id is None:
                tok.pad_token_id = tok.eos_token_id

            if use_4bit and HAS_BNB and (torch.cuda.is_available() or HAS_SPACES):
                bnb_cfg = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_use_double_quant=True,
                    bnb_4bit_compute_dtype=torch.bfloat16,
                )
                mdl = AutoModelForCausalLM.from_pretrained(
                    candidate_id,
                    quantization_config=bnb_cfg,
                    device_map="cuda",
                    torch_dtype=torch.bfloat16,
                )
                USING_4BIT = True
            else:
                mdl = AutoModelForCausalLM.from_pretrained(candidate_id, torch_dtype=load_dtype)
                USING_4BIT = False

            mdl.eval()
            tokenizer = tok
            model = mdl
            ZEROGPU_MODEL_ID = candidate_id
            print(f"[zerogpu] Weights loaded ({ZEROGPU_MODEL_ID}, 4bit={USING_4BIT}).")
            break
        except Exception as exc:
            print(f"[zerogpu] Skipping {candidate_id}: {exc}")

    if model is None or tokenizer is None:
        raise RuntimeError("Failed to load any candidate model on ZeroGPU startup.")
else:
    ZEROGPU_MODEL_ID = f"groq/{GROQ_MODEL}"
    print(f"[zerogpu] Using Groq API ({GROQ_MODEL}) with zero ZeroGPU quota usage.")


@spaces.GPU(duration=10)
def _run_gpu_generation(topic: str, style_key: str, strict_mode: bool) -> str:
    """Execute inference on ZeroGPU (or local CPU/CUDA fallback)."""
    target_device = "cuda" if torch.cuda.is_available() else "cpu"
    if not USING_4BIT and next(model.parameters()).device.type != target_device:
        model.to(target_device)

    if getattr(tokenizer, "chat_template", None):
        messages = core.build_chat_messages(style_key, topic, strict_mode)
        prompt_text = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
    else:
        prompt_text = core.build_gpt2_prompt(style_key, topic)
    inputs = tokenizer(prompt_text, return_tensors="pt").to(target_device)

    with torch.inference_mode():
        output = model.generate(
            **inputs,
            max_new_tokens=70,
            min_new_tokens=12,
            do_sample=True,
            temperature=0.9,
            top_p=0.92,
            repetition_penalty=1.15,
            stop_strings=["\n\n", "\nTopic:", "\nNote:"],
            tokenizer=tokenizer,
            pad_token_id=tokenizer.pad_token_id,
        )
    gen_ids = output[0][inputs["input_ids"].shape[1]:]
    raw = tokenizer.decode(gen_ids, skip_special_tokens=True).strip()
    return core.format_setup_punchline(raw)


def _run_groq_generation(topic: str, style_key: str, strict_mode: bool) -> str:
    """Optional 70B generation via Groq free tier if GROQ_API_KEY Space Secret is set."""
    messages = core.build_chat_messages(style_key, topic, strict_mode)
    resp = httpx.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
        json={
            "model": GROQ_MODEL,
            "messages": messages,
            "max_tokens": 90,
            "temperature": 0.9,
            "top_p": 0.95,
        },
        timeout=20.0,
    )
    resp.raise_for_status()
    raw = resp.json()["choices"][0]["message"]["content"].strip()
    return core.format_setup_punchline(raw)


_cpu_fallback_lock = threading.Lock()


def _run_cpu_gpt2_fallback(topic: str, style_key: str, strict_mode: bool) -> str:
    """Unlimited CPU fallback when ZeroGPU daily quota is exceeded."""
    with _cpu_fallback_lock:
        if core.gpt2_model is None or core.gpt2_tokenizer is None:
            core._load_gpt2_engine()
    return core._generate_with_gpt2(topic, style_key, strict_mode, num_sequences=3)


def _generate_or_raise(topic: str, style_key: str, strict_mode: bool) -> str:
    if GROQ_API_KEY:
        joke = _run_groq_generation(topic, style_key, strict_mode)
        if strict_mode and style_key != "Adult" and core.contains_nsfw(joke):
            joke = _run_groq_generation(topic, style_key, strict_mode)
        return joke

    try:
        joke = _run_gpu_generation(topic, style_key, strict_mode)
        if strict_mode and style_key != "Adult" and core.contains_nsfw(joke):
            joke = _run_gpu_generation(topic, style_key, strict_mode)
    except ZeroGPUQuotaExceeded as quota_err:
        print(f"[zerogpu] Quota reached, switching to CPU GPT-2 fallback: {quota_err}", flush=True)
        try:
            joke = _run_cpu_gpt2_fallback(topic, style_key, strict_mode)
        except Exception as fallback_err:
            raise HTTPException(
                status_code=429,
                detail="ZeroGPU quota exceeded. Log into Hugging Face for more quota or try again later.",
            ) from fallback_err

    if not joke:
        raise HTTPException(
            status_code=503,
            detail="Could not generate a good joke. Try a different topic or style.",
        )
    return joke


# ---------------------------------------------------------------------------
# FastAPI App & API Routes
# ---------------------------------------------------------------------------
api = FastAPI(
    title="Joke Studio API (ZeroGPU)",
    description="Uncensored 3B Llama-3.2 joke generator running on Hugging Face ZeroGPU",
    version="3.1.0",
)

api.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@api.post("/api/generate", response_model=core.JokeResponse)
async def generate_joke(req: core.JokeRequest):
    topic, style_key = core._validate_request(req)
    joke = await asyncio.to_thread(_generate_or_raise, topic, style_key, req.strict_mode)
    return core.JokeResponse(
        joke=joke,
        reaction=random.choice(core.REACTIONS),
        style=style_key,
        topic=topic,
        device="ZEROGPU" if HAS_SPACES else ("CUDA" if torch.cuda.is_available() else "CPU"),
    )


@api.post("/api/generate-stream")
async def generate_joke_stream(req: core.JokeRequest):
    topic, style_key = core._validate_request(req)
    joke = await asyncio.to_thread(_generate_or_raise, topic, style_key, req.strict_mode)

    async def token_generator():
        words = re.findall(r"\S+\s*", joke)
        for i in range(0, len(words), 3):
            chunk = "".join(words[i:i + 3])
            yield f"data: {json.dumps({'token': chunk})}\n\n"
            await asyncio.sleep(0)
        done_payload = json.dumps({
            "done": True,
            "joke": joke,
            "reaction": random.choice(core.REACTIONS),
        })
        yield f"data: {done_payload}\n\n"

    return StreamingResponse(
        token_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@api.get("/api/health")
async def health():
    active_device = (
        "GROQ-70B" if GROQ_API_KEY
        else ("ZEROGPU" if HAS_SPACES else ("CUDA" if torch.cuda.is_available() else "CPU"))
    )
    return {
        "status": "ok",
        "backend": "groq" if GROQ_API_KEY else ("zerogpu" if HAS_SPACES else "transformers"),
        "model": ZEROGPU_MODEL_ID,
        "device": active_device,
    }


# ---------------------------------------------------------------------------
# Gradio Interface (mounted at /gradio so ZeroGPU registers @spaces.GPU)
# ---------------------------------------------------------------------------
def gradio_generate(topic: str, style: str, strict_mode: bool) -> str:
    cleaned = (topic or "").strip()
    if not cleaned:
        return "Please enter a topic first."
    style_key = style if style in core.STYLE_FEW_SHOTS else "Normal"
    if strict_mode and style_key != "Adult" and core.contains_nsfw(cleaned):
        return "Inappropriate topic detected while Safe Filter is enabled."
    return _generate_or_raise(cleaned, style_key, strict_mode)


with gr.Blocks(title="Joke Studio — Gradio ZeroGPU") as demo:
    gr.Markdown("# Joke Studio (ZeroGPU)")
    gr.Markdown("Main React UI is served at `/`. Use this Gradio view directly if needed.")
    with gr.Row():
        topic_in = gr.Textbox(label="Topic", placeholder="e.g. gym culture, job interviews...")
        style_in = gr.Dropdown(
            choices=list(core.STYLE_FEW_SHOTS.keys()),
            value="Normal",
            label="Style",
        )
        strict_in = gr.Checkbox(value=False, label="Safe Content Filter")
    run_btn = gr.Button("Generate Joke", variant="primary")
    joke_out = gr.Textbox(label="Generated Joke", lines=4)
    run_btn.click(fn=gradio_generate, inputs=[topic_in, style_in, strict_in], outputs=joke_out)


_frontend_dist = Path(__file__).resolve().parent / "frontend" / "dist"
_index_html = _frontend_dist / "index.html"
print(f"[zerogpu] Frontend dist: {_frontend_dist} (index_exists={_index_html.exists()})", flush=True)

if (_frontend_dist / "assets").is_dir():
    api.mount("/assets", StaticFiles(directory=_frontend_dist / "assets"), name="frontend-assets")


@api.get("/")
async def serve_root():
    if _index_html.is_file():
        return FileResponse(_index_html)
    return RedirectResponse(url="/gradio")


@api.get("/favicon.svg")
async def serve_favicon():
    fav = _frontend_dist / "favicon.svg"
    if fav.is_file():
        return FileResponse(fav, media_type="image/svg+xml")
    raise HTTPException(status_code=404, detail="Not found")


@api.get("/icons.svg")
async def serve_icons():
    icons = _frontend_dist / "icons.svg"
    if icons.is_file():
        return FileResponse(icons, media_type="image/svg+xml")
    raise HTTPException(status_code=404, detail="Not found")


app = gr.mount_gradio_app(api, demo, path="/gradio", ssr_mode=False)


if __name__ == "__main__":
    # Trigger a throwaway local launch so ZeroGPU registers @spaces.GPU before uvicorn starts
    if HAS_SPACES:
        try:
            demo.launch(
                prevent_thread_lock=True,
                server_name="127.0.0.1",
                server_port=7861,
                quiet=True,
                show_error=False,
                ssr_mode=False,
            )
        except Exception as exc:
            print(f"[zerogpu] Throwaway launch notice: {exc}", flush=True)

    port = int(os.getenv("PORT", "7860"))
    uvicorn.run(app, host="0.0.0.0", port=port, reload=False)
