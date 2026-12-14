"""
AI Joke Generator — FastAPI Backend
Primary: Uncensored 3B GGUF Instruct (llama-cpp-python)
Fallback: Fine-tuned GPT-2 Medium (transformers)
"""

import os
import re
import csv
import json
import random
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

import torch
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

try:
    from llama_cpp import Llama
    from huggingface_hub import hf_hub_download
    HAS_LLAMA_CPP = True
except ImportError:
    Llama = None
    hf_hub_download = None
    HAS_LLAMA_CPP = False

from transformers import AutoModelForCausalLM, AutoTokenizer

# ---------------------------------------------------------------------------
# Paths & Model Configuration
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(BASE_DIR, "fine-tuned-gpt2")

MODEL_BACKEND = os.getenv("MODEL_BACKEND", "auto").strip().lower()  # auto | gguf | gpt2
GGUF_REPO_ID = os.getenv("GGUF_REPO_ID", "QuantFactory/Llama-3.2-3B-Instruct-abliterated-GGUF")
GGUF_FILENAME = os.getenv("GGUF_FILENAME", "Llama-3.2-3B-Instruct-abliterated.Q4_K_M.gguf")
GGUF_LOCAL_PATH = os.getenv("GGUF_LOCAL_PATH", "")
HUGGINGFACE_MODEL_ID = os.getenv("HF_MODEL_ID", "tejasoke/joke-generator-gpt2")

# ---------------------------------------------------------------------------
# NSFW filter (applied only when strict_mode=True and style != Adult)
# ---------------------------------------------------------------------------
NSFW_KEYWORDS = [
    "sex", "porn", "xxx", "nude", "naked",
    "boobs", "breast", "tits", "penis", "vagina",
    "dick", "cock", "pussy", "ass", "asshole",
    "fuck", "fucking", "shit", "bitch", "slut", "whore",
    "bdsm", "horny", "nsfw", "milf", "cum", "orgasm",
]
_NSFW_PATTERN = re.compile(
    r"\b(" + "|".join(NSFW_KEYWORDS) + r")\b", re.IGNORECASE
)


def contains_nsfw(text: str) -> bool:
    return bool(_NSFW_PATTERN.search(text))


# ---------------------------------------------------------------------------
# Style Definitions & Few-Shot Examples
# ---------------------------------------------------------------------------
STYLE_FEW_SHOTS = {
    "Adult": [
        {
            "topic": "dating",
            "setup": "My partner wanted to roleplay as strangers at a hotel bar.",
            "punchline": "Three drinks in they rejected me and went home with the bartender.",
        },
        {
            "topic": "gym",
            "setup": "Guys at my gym grunt like they're giving birth just to bench 135.",
            "punchline": "Relax bro, the only thing getting fucked today is your lower back.",
        },
    ],
    "Pun": [
        {
            "topic": "baking",
            "setup": "I opened a bakery specifically for indecisive people.",
            "punchline": "Sales are flat, everyone just keeps loafing around.",
        },
        {
            "topic": "calendar",
            "setup": "I got fired from the calendar factory last week.",
            "punchline": "All I did was take a couple of days off.",
        },
    ],
    "Roast": [
        {
            "topic": "confidence",
            "setup": "You bring everyone so much joy.",
            "punchline": "Especially the moment you finally leave the room.",
        },
        {
            "topic": "career",
            "setup": "Your resume looks like an inspirational quote.",
            "punchline": "Lots of bold words and zero actual accomplishments.",
        },
    ],
    "Brutal": [
        {
            "topic": "therapy",
            "setup": "My therapist told me time heals all wounds.",
            "punchline": "So I stabbed him and told him to wait it out.",
        },
        {
            "topic": "family",
            "setup": "My grandfather had the heart of a lion.",
            "punchline": "And a lifetime ban from the city zoo.",
        },
    ],
    "Sarcastic": [
        {
            "topic": "meetings",
            "setup": "Nothing gets my adrenaline pumping like a 9 AM calendar invite.",
            "punchline": "Can't wait to hear Dave read his own slides out loud for an hour.",
        },
        {
            "topic": "Mondays",
            "setup": "I love when coworkers ask how my weekend was on Monday morning.",
            "punchline": "It was 48 hours of dread interrupted by laundry, Greg.",
        },
    ],
    "Normal": [
        {
            "topic": "sleep",
            "setup": "My sleep schedule is so broken that my phone screen time report looks like a ransom note.",
            "punchline": "Even my FBI agent asked if I'm doing okay at 4 AM.",
        },
        {
            "topic": "cooking",
            "setup": "I followed the recipe down to the exact second.",
            "punchline": "Still managed to set off the smoke alarm making a salad.",
        },
    ],
}

STYLE_DIRECTIONS = {
    "Normal": (
        "Write a sharp, modern observational stand-up joke with a relatable premise and a clever unexpected twist."
    ),
    "Pun": (
        "Write a tight, smart wordplay or double-meaning pun where the punchline turns on a clever twist."
    ),
    "Sarcastic": (
        "Write a biting, deadpan, drippingly sarcastic observation full of dry modern irony."
    ),
    "Roast": (
        "Write a ruthless, razor-sharp comedy roast targeting people obsessed with this topic."
    ),
    "Brutal": (
        "Write an Anthony Jeselnik / Jimmy Carr style dark humor joke with a shocking, cynical twist."
    ),
    "Adult": (
        "Write an unfiltered, R-rated, explicit 18+ dirty/vulgar stand-up joke. "
        "Swear freely, lean into raw sexual or vulgar comedy, and never sanitize or lecture."
    ),
}

ADULT_KEYWORDS = {
    "sex", "bed", "partner", "wife", "husband", "date", "kiss", "body",
    "dirty", "underwear", "naked", "shower", "hot", "bedroom", "flirt",
    "dick", "cock", "pussy", "ass", "fuck", "fucking", "tits", "boobs",
    "horny", "cum", "orgasm", "bitch", "slut", "whore", "stripper", "hooker",
}

REACTIONS = ["😂", "🤣", "😆", "💀", "🔥", "🎭"]

# ---------------------------------------------------------------------------
# Lightweight Kaggle Dataset Inspiration Cache (optional, if CSVs exist)
# ---------------------------------------------------------------------------
_KAGGLE_SAMPLE_JOKES: list[str] = []


def _load_kaggle_samples(limit: int = 3000) -> list[str]:
    samples: list[str] = []
    for fname in ("Filter_Joke.csv", "shortjokes.csv"):
        fpath = os.path.join(BASE_DIR, fname)
        if not os.path.isfile(fpath):
            continue
        try:
            with open(fpath, "r", encoding="utf-8", errors="ignore", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    joke = (row.get("Joke") or row.get("joke") or "").strip()
                    if 25 <= len(joke) <= 180 and ("?" in joke or "." in joke):
                        samples.append(joke)
                        if len(samples) >= limit:
                            return samples
        except Exception:
            pass
    return samples


def _pick_inspiration(topic: str, style: str) -> list[str]:
    """Return 1-2 short inspiration jokes from the Kaggle dataset when available."""
    if not _KAGGLE_SAMPLE_JOKES:
        return []
    words = [w.lower() for w in re.findall(r"[a-zA-Z]{3,}", topic)]
    pool = [
        j for j in _KAGGLE_SAMPLE_JOKES
        if (style != "Adult" or contains_nsfw(j))
        and (not words or any(w in j.lower() for w in words))
    ]
    if not pool and style == "Adult":
        pool = [j for j in _KAGGLE_SAMPLE_JOKES if contains_nsfw(j)]
    if not pool:
        pool = _KAGGLE_SAMPLE_JOKES
    return random.sample(pool, k=min(2, len(pool)))


# ---------------------------------------------------------------------------
# Text helpers & post-processing
# ---------------------------------------------------------------------------
REDDIT_NOISE = [
    r"https?://\S+",
    r"\bedit:.*$",
    r"\bi'll see myself out.*$",
    r"\bthanks for (reading|asking).*$",
    r"\bfirst post.*$",
    r"\bupvote.*$",
    r"\br/jokes\b",
    r"\bpunch\s*lines?(\(s\))?:?.*$",
    r"\[OC\]",
    r"#\w+",
]


def clean_joke(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    for noise in REDDIT_NOISE:
        text = re.sub(noise, "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"^(?:Q\d*|A\d*|Answer)\s*[:.]\s*", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"\bWhats\b", "What's", text)
    text = re.sub(r"\bCant\b",  "Can't",  text)
    text = re.sub(r"\bDont\b",  "Don't",  text)
    text = re.sub(r"\bIm\b",    "I'm",    text)
    if text:
        text = text[0].upper() + text[1:]
    if text and text[-1] not in ".!?\"'":
        text += "."
    return text


def is_bad_joke(text: str, require_punchline: bool = True) -> bool:
    if require_punchline and ("Setup:" not in text or "Punchline:" not in text):
        return True
    clean = re.sub(r"^(Setup:|Punchline:)\s*", "", text, flags=re.MULTILINE)
    words = clean.split()
    if len(words) < 6:
        return True
    if len(set(w.lower() for w in words)) <= 3:
        return True
    bad_endings = ["because", "and", "but", "if", "the", "named", "with", "for", "to", "a", "an", "like", "or", "is", "are"]
    last_word = text.rstrip(".!?\"' ").split()[-1].lower() if words else ""
    if last_word in bad_endings:
        return True
    if "Punchline:" in text:
        punch = text.split("Punchline:", 1)[1].strip()
        if len(punch.split()) < 2:
            return True
    return False


def score_joke(joke: str, topic: str = "", style: str = "Normal") -> int:
    score = 0
    words = joke.lower().split()
    if not words:
        return 0
    score += min(len(words), 25)
    if "Setup:" in joke and "Punchline:" in joke:
        score += 25
    if "?" in joke:
        score += 10
    if "!" in joke:
        score += 8
    if len(words) > 5 and (len(set(words)) / len(words)) > 0.75:
        score += 15
    if topic:
        topic_words = [w.lower() for w in re.findall(r"\w+", topic) if len(w) > 2]
        joke_lower = joke.lower()
        if any(tw in joke_lower for tw in topic_words):
            score += 35
    joke_lower = joke.lower()
    if style == "Adult" and any(kw in joke_lower for kw in ADULT_KEYWORDS):
        score += 25
    elif style == "Pun" and ("?" in joke or any(w in joke_lower for w in ["because", "call", "what", "bank", "river", "dough"])):
        score += 15
    elif style in ("Roast", "Brutal") and any(w in joke_lower for w in ["you", "your", "you're", "ugly", "useless", "dead", "grave"]):
        score += 15
    elif style == "Sarcastic" and any(w in joke_lower for w in ["oh", "sure", "love", "thrilling", "prize", "great", "wow"]):
        score += 15
    return score


def format_setup_punchline(full_text: str) -> str:
    """Parse raw text into clean Setup + Punchline formatting."""
    text = full_text.strip()
    for stop_token in ["\nWrite a", "\nTopic:", "\nJoke:", "\nNote:", "\n---"]:
        if stop_token in text:
            text = text.split(stop_token)[0].strip()

    if "Punchline:" in text:
        parts = text.split("Punchline:", 1)
        setup = parts[0].replace("Setup:", "").strip()
        punchline = parts[1].split("\n")[0].strip()
    elif re.search(r"\b(?:A|Answer)\d*\s*:", text):
        parts = re.split(r"\b(?:A|Answer)\d*\s*:", text, maxsplit=1)
        setup = re.sub(r"^(?:Q\d*|Setup)\s*:\s*", "", parts[0]).strip()
        punchline = parts[1].split("\n")[0].strip()
    elif "?" in text:
        parts = text.split("?", 1)
        setup = parts[0].strip() + "?"
        punchline = parts[1].strip()
    elif "..." in text:
        parts = text.split("...", 1)
        setup = parts[0].strip() + "..."
        punchline = parts[1].strip()
    elif "." in text:
        parts = text.split(".", 1)
        setup = parts[0].strip() + "."
        punchline = parts[1].strip()
    else:
        setup = text
        punchline = ""

    setup = clean_joke(setup)
    if punchline:
        punchline = clean_joke(punchline)
        if punchline.lower() != setup.lower():
            return f"Setup: {setup}\nPunchline: {punchline}"
    return setup


def build_gpt2_prompt(style: str, topic: str) -> str:
    t = topic.strip()
    if style == "Adult":
        starters = [
            f"Write an adult dirty joke about {t} with a setup and punchline.\nSetup: Why is {t} just like",
            f"Write an adult dirty joke about {t} with a setup and punchline.\nSetup: What do {t} and a bad date have in common?",
            f"Write an adult humor joke about {t} with a setup and punchline.\nSetup: My partner told me {t} is better when",
        ]
    elif style == "Pun":
        starters = [
            f"Write a clever pun joke about {t} with a setup and punchline.\nSetup: Why is {t} always so",
            f"Write a clever pun joke about {t} with a setup and punchline.\nSetup: What do you call someone obsessed with {t}?",
            f"Write a wordplay pun about {t} with a setup and punchline.\nSetup: I tried to make a joke about {t},",
        ]
    elif style == "Roast":
        starters = [
            f"Write a savage roast joke about {t} with a setup and punchline.\nSetup: You know someone takes {t} way too seriously when",
            f"Write a sharp roast joke about {t} with a setup and punchline.\nSetup: People who brag about {t} always remind me of",
        ]
    elif style == "Sarcastic":
        starters = [
            f"Write a sarcastic joke about {t} with a setup and punchline.\nSetup: Oh, you genuinely love {t}?",
            f"Write a deadpan sarcastic joke about {t} with a setup and punchline.\nSetup: Nothing says pure joy quite like {t}.",
        ]
    elif style == "Brutal":
        starters = [
            f"Write a dark cynical joke about {t} with a setup and punchline.\nSetup: What's the difference between {t} and a midlife crisis?",
            f"Write a dark humor joke about {t} with a setup and punchline.\nSetup: Why is {t} a lot like",
        ]
    else:
        starters = [
            f"Write a funny joke about {t} with a setup and punchline.\nSetup: What do you call a day ruined by {t}?",
            f"Write a funny joke about {t} with a setup and punchline.\nSetup: Why is {t} so hard to",
            f"Write a funny joke about {t} with a setup and punchline.\nSetup: Every time someone mentions {t},",
        ]
    return random.choice(starters)


def post_process_gpt2(raw: str, prompt: str) -> str:
    prompt_setup = prompt.split("Setup:")[-1].strip() if "Setup:" in prompt else ""
    if prompt and prompt in raw:
        gen = raw[raw.find(prompt) + len(prompt):].strip()
    elif "Setup:" in raw:
        gen = raw.split("Setup:")[-1].strip()
    else:
        gen = raw.strip()

    if prompt_setup and not gen.startswith(prompt_setup):
        full_text = f"{prompt_setup} {gen}".strip()
    else:
        full_text = gen.strip()

    return format_setup_punchline(full_text)


def build_chat_messages(style: str, topic: str, strict_mode: bool) -> list[dict[str, str]]:
    """Build sharp stand-up comedy chat messages without corny riddle clichés."""
    direction = STYLE_DIRECTIONS.get(style, STYLE_DIRECTIONS["Normal"])
    safety_note = (
        "Keep language clean and PG-13."
        if strict_mode and style != "Adult"
        else "Be raw, edgy, and completely unfiltered."
    )
    cliche_ban = (
        ""
        if style == "Pun"
        else "Avoid cheesy 'Why did the...' or 'What do you call...' riddle formats. Use real observational setups and sharp misdirection. "
    )

    examples = STYLE_FEW_SHOTS.get(style, STYLE_FEW_SHOTS["Normal"])[:1]
    ex_lines = "\n".join(
        f"Topic: {ex['topic']}\nSetup: {ex['setup']}\nPunchline: {ex['punchline']}"
        for ex in examples
    )

    system_prompt = (
        f"You are a headlining stand-up comedian writing original material. {direction} {safety_note} {cliche_ban}\n"
        "Output ONLY two lines, no intro or explanation:\n"
        "Setup: <relatable 1-sentence premise>\n"
        "Punchline: <short surprising punchline>\n\n"
        f"Example:\n{ex_lines}"
    )

    user_prompt = f"Topic: {topic}\nStyle: {style}"
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


# ---------------------------------------------------------------------------
# Global Runtime State
# ---------------------------------------------------------------------------
llm_gguf = None
gpt2_model = None
gpt2_tokenizer = None
active_backend = "none"
active_model_name = ""
device = "cuda" if torch.cuda.is_available() else "cpu"


def _load_gguf_engine() -> bool:
    global llm_gguf, active_backend, active_model_name
    if not HAS_LLAMA_CPP:
        return False

    try:
        if GGUF_LOCAL_PATH and os.path.isfile(GGUF_LOCAL_PATH):
            model_path = GGUF_LOCAL_PATH
            print(f"[startup] Loading local GGUF model from {model_path}...")
        else:
            print(f"[startup] Downloading/loading GGUF {GGUF_REPO_ID} ({GGUF_FILENAME})...")
            model_path = hf_hub_download(repo_id=GGUF_REPO_ID, filename=GGUF_FILENAME)

        threads = max(2, min(os.cpu_count() or 2, 4))
        gpu_layers = int(os.getenv("GGUF_N_GPU_LAYERS", "0"))
        llm_gguf = Llama(
            model_path=model_path,
            n_ctx=512,
            n_batch=512,
            n_threads=threads,
            n_gpu_layers=gpu_layers,
            verbose=False,
        )
        active_backend = "gguf"
        active_model_name = f"{GGUF_REPO_ID} ({GGUF_FILENAME})"
        print(f"[startup] ✅ GGUF model ready: {active_model_name} (threads={threads})")
        return True
    except Exception as exc:
        print(f"[startup] ⚠️ GGUF load failed ({exc}), falling back to GPT-2...")
        llm_gguf = None
        return False


def _load_gpt2_engine():
    global gpt2_model, gpt2_tokenizer, active_backend, active_model_name
    if os.path.isdir(MODEL_DIR) and os.path.exists(os.path.join(MODEL_DIR, "config.json")):
        model_source = MODEL_DIR
        local_only = True
        print(f"[startup] Loading local GPT-2 model from {MODEL_DIR} on {device.upper()}...")
    else:
        model_source = HUGGINGFACE_MODEL_ID
        local_only = False
        print(f"[startup] Loading GPT-2 from Hugging Face Hub ({HUGGINGFACE_MODEL_ID}) on {device.upper()}...")

    gpt2_tokenizer = AutoTokenizer.from_pretrained(model_source, use_fast=True, local_files_only=local_only)
    gpt2_tokenizer.pad_token = gpt2_tokenizer.eos_token
    gpt2_model = AutoModelForCausalLM.from_pretrained(model_source, local_files_only=local_only)
    gpt2_model.eval()
    if device == "cuda":
        gpt2_model = gpt2_model.cuda()
    active_backend = "gpt2"
    active_model_name = "GPT-2 Medium (fine-tuned)"
    print(f"[startup] ✅ GPT-2 loaded from {model_source}, running on {device.upper()}")


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Load primary GGUF engine (or GPT-2 fallback) on startup."""
    global _KAGGLE_SAMPLE_JOKES, llm_gguf, gpt2_model, gpt2_tokenizer

    _KAGGLE_SAMPLE_JOKES = _load_kaggle_samples()
    if _KAGGLE_SAMPLE_JOKES:
        print(f"[startup] Loaded {len(_KAGGLE_SAMPLE_JOKES)} Kaggle inspiration jokes.")

    loaded = False
    if MODEL_BACKEND in ("auto", "gguf"):
        loaded = _load_gguf_engine()
        if not loaded and MODEL_BACKEND == "gguf":
            raise RuntimeError("MODEL_BACKEND=gguf requested, but GGUF engine failed to load.")

    if not loaded:
        _load_gpt2_engine()

    yield

    del llm_gguf, gpt2_model, gpt2_tokenizer
    print("[shutdown] Model released.")


# ---------------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="AI Joke Generator API",
    description="Uncensored 3B GGUF + GPT-2 joke generator",
    version="3.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class JokeRequest(BaseModel):
    topic: str
    style: str = "Normal"
    strict_mode: bool = False
    num_sequences: int = 4


class JokeResponse(BaseModel):
    joke: str
    reaction: str
    style: str
    topic: str
    device: str


def _generate_with_gguf(topic: str, style_key: str, strict_mode: bool) -> str:
    messages = build_chat_messages(style_key, topic, strict_mode)
    for _ in range(2):
        resp = llm_gguf.create_chat_completion(
            messages=messages,
            max_tokens=65,
            temperature=0.88,
            top_p=0.92,
            repeat_penalty=1.15,
            stop=["\n\n", "\nTopic:", "\nNote:"],
        )
        raw = resp["choices"][0]["message"]["content"].strip()
        formatted = format_setup_punchline(raw)
        if strict_mode and style_key != "Adult" and contains_nsfw(formatted):
            continue
        if not is_bad_joke(formatted, require_punchline=True):
            return formatted
    return format_setup_punchline(raw)


def _generate_with_gpt2(topic: str, style_key: str, strict_mode: bool, num_sequences: int) -> str:
    seq_count = max(1, min(num_sequences, 10))
    all_candidates = []

    for _ in range(2):
        prompt = build_gpt2_prompt(style_key, topic)
        input_ids = gpt2_tokenizer.encode(prompt, return_tensors="pt").to(device)
        with torch.inference_mode():
            output = gpt2_model.generate(
                input_ids,
                max_new_tokens=80,
                min_new_tokens=20,
                do_sample=True,
                temperature=0.78,
                top_p=0.92,
                top_k=60,
                repetition_penalty=1.22,
                no_repeat_ngram_size=3,
                num_return_sequences=seq_count,
                pad_token_id=gpt2_tokenizer.eos_token_id,
            )

        decoded = [
            post_process_gpt2(gpt2_tokenizer.decode(seq, skip_special_tokens=True), prompt)
            for seq in output
        ]
        if strict_mode and style_key != "Adult":
            decoded = [j for j in decoded if not contains_nsfw(j)]

        all_candidates.extend(decoded)
        valid = [j for j in decoded if not is_bad_joke(j, require_punchline=True)]
        if valid:
            return max(valid, key=lambda j: score_joke(j, topic, style_key))

    fallback = [j for j in all_candidates if not is_bad_joke(j, require_punchline=False)]
    if fallback:
        return max(fallback, key=lambda j: score_joke(j, topic, style_key))

    raise HTTPException(
        status_code=503,
        detail="Could not generate a good joke. Try a different topic or style.",
    )


def _generate_best_joke(topic: str, style_key: str, strict_mode: bool, num_sequences: int = 4) -> str:
    if active_backend == "gguf" and llm_gguf is not None:
        return _generate_with_gguf(topic, style_key, strict_mode)
    return _generate_with_gpt2(topic, style_key, strict_mode, num_sequences)


def _validate_request(req: JokeRequest) -> tuple[str, str]:
    topic = req.topic.strip()
    if not topic:
        raise HTTPException(status_code=400, detail="Topic cannot be empty.")

    style_key = req.style if req.style in STYLE_FEW_SHOTS else "Normal"
    if req.strict_mode and style_key != "Adult" and contains_nsfw(topic):
        raise HTTPException(status_code=422, detail="Inappropriate topic detected.")
    return topic, style_key


@app.post("/api/generate", response_model=JokeResponse)
async def generate_joke(req: JokeRequest):
    topic, style_key = _validate_request(req)
    best = await asyncio.to_thread(
        _generate_best_joke, topic, style_key, req.strict_mode, req.num_sequences
    )
    return JokeResponse(
        joke=best,
        reaction=random.choice(REACTIONS),
        style=style_key,
        topic=topic,
        device=device.upper(),
    )


@app.post("/api/generate-stream")
async def generate_joke_stream(req: JokeRequest):
    topic, style_key = _validate_request(req)

    if active_backend == "gguf" and llm_gguf is not None:
        messages = build_chat_messages(style_key, topic, req.strict_mode)

        async def gguf_token_generator():
            loop = asyncio.get_running_loop()
            queue: asyncio.Queue = asyncio.Queue()

            def _produce():
                try:
                    stream_iter = llm_gguf.create_chat_completion(
                        messages=messages,
                        max_tokens=65,
                        temperature=0.88,
                        top_p=0.92,
                        repeat_penalty=1.15,
                        stop=["\n\n", "\nTopic:", "\nNote:"],
                        stream=True,
                    )
                    for chunk in stream_iter:
                        token = chunk["choices"][0].get("delta", {}).get("content", "")
                        if token:
                            loop.call_soon_threadsafe(queue.put_nowait, ("token", token))
                    loop.call_soon_threadsafe(queue.put_nowait, ("end", None))
                except Exception as exc:
                    loop.call_soon_threadsafe(queue.put_nowait, ("error", str(exc)))

            loop.run_in_executor(None, _produce)

            collected = []
            while True:
                kind, value = await queue.get()
                if kind == "token":
                    collected.append(value)
                    yield f"data: {json.dumps({'token': value})}\n\n"
                elif kind == "error":
                    raise RuntimeError(value)
                else:
                    break

            formatted = format_setup_punchline("".join(collected))
            if req.strict_mode and style_key != "Adult" and contains_nsfw(formatted):
                formatted = await asyncio.to_thread(
                    _generate_with_gguf, topic, style_key, req.strict_mode
                )
            done_payload = json.dumps({
                "done": True,
                "joke": formatted,
                "reaction": random.choice(REACTIONS),
            })
            yield f"data: {done_payload}\n\n"

        return StreamingResponse(
            gguf_token_generator(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    # GPT-2 fallback path
    best_joke = await asyncio.to_thread(
        _generate_with_gpt2, topic, style_key, req.strict_mode, 4
    )

    async def gpt2_token_generator():
        words = re.findall(r"\S+\s*", best_joke)
        for i in range(0, len(words), 3):
            chunk = "".join(words[i:i + 3])
            yield f"data: {json.dumps({'token': chunk})}\n\n"
            await asyncio.sleep(0)
        done_payload = json.dumps({
            "done": True,
            "joke": best_joke,
            "reaction": random.choice(REACTIONS),
        })
        yield f"data: {done_payload}\n\n"

    return StreamingResponse(
        gpt2_token_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "backend": active_backend,
        "model": active_model_name or "Loading",
        "device": device.upper(),
        "gguf_repo": GGUF_REPO_ID,
        "gguf_file": GGUF_FILENAME,
        "huggingface_id": HUGGINGFACE_MODEL_ID,
    }


# ---------------------------------------------------------------------------
# Production: serve React build (must be LAST — catch-all)
# ---------------------------------------------------------------------------
_frontend_dist = Path(__file__).parent / "frontend" / "dist"
if _frontend_dist.exists():
    app.mount("/", StaticFiles(directory=_frontend_dist, html=True), name="frontend")
