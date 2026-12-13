#!/usr/bin/env python3
"""
Fine-tune GPT-2 Medium on structured Setup / Punchline jokes.

Fixes the preprocessing issues in Datapreprocessing.ipynb:
- Preserves punctuation, capitalization, and apostrophes
- Formats Q&A and two-part jokes as:
    Write a <style> joke about <topic> with a setup and punchline.
    Setup: <setup>
    Punchline: <punchline>
- Recommended to run on a GPU (Google Colab T4 or cloud GPU); CPU works for small runs.

Usage:
    python3 finetune_jokes.py --epochs 3 --max-samples 10000 --output ./fine-tuned-gpt2-v2
"""

import argparse
import csv
import re
from pathlib import Path

import torch
from torch.utils.data import Dataset, DataLoader
from transformers import AutoModelForCausalLM, AutoTokenizer, get_cosine_schedule_with_warmup


NSFW_RE = re.compile(
    r"\b(sex|porn|xxx|nude|naked|boobs|breast|tits|penis|vagina|dick|cock|pussy|ass|asshole|fuck|fucking|shit|bitch|slut|whore|bdsm|horny|nsfw|milf|cum|orgasm)\b",
    re.IGNORECASE,
)


def extract_topic(text: str) -> str:
    """Extract a simple topic hint from the setup sentence."""
    words = re.findall(r"\b[a-zA-Z]{4,}\b", text)
    stop = {"what", "when", "where", "which", "with", "that", "this", "they", "have", "from", "your", "about", "like", "just", "know", "people", "someone", "called", "did", "does"}
    for w in words:
        if w.lower() not in stop:
            return w.lower()
    return "life"


def infer_style(text: str) -> str:
    """Assign a coarse style label matching main.py styles."""
    lower = text.lower()
    if NSFW_RE.search(lower):
        return "adult dirty"
    if "?" in text and any(w in lower for w in ["call", "difference", "bank", "dough", "wurst"]):
        return "clever pun"
    if any(w in lower for w in ["dead", "grave", "funeral", "hell", "kill"]):
        return "dark humor"
    if any(w in lower for w in ["you ", "your ", "ugly", "stupid", "useless"]):
        return "roast"
    return "funny"


def format_joke_example(raw_joke: str) -> str | None:
    """Convert raw joke into structured prompt + Setup/Punchline format."""
    joke = re.sub(r"\s+", " ", raw_joke).strip()
    if len(joke.split()) < 6 or len(joke) > 280:
        return None

    setup, punchline = "", ""
    if "?" in joke:
        q, a = joke.split("?", 1)
        if len(a.strip().split()) >= 2:
            setup = q.strip() + "?"
            punchline = a.strip()
    elif "..." in joke:
        s, p = joke.split("...", 1)
        if len(p.strip().split()) >= 2:
            setup = s.strip() + "..."
            punchline = p.strip()
    elif ". " in joke:
        s, p = joke.split(". ", 1)
        if len(p.strip().split()) >= 2:
            setup = s.strip() + "."
            punchline = p.strip()

    if not setup or not punchline:
        return None

    topic = extract_topic(setup)
    style = infer_style(joke)
    return (
        f"Write a {style} joke about {topic} with a setup and punchline.\n"
        f"Setup: {setup}\n"
        f"Punchline: {punchline}"
    )


def load_training_examples(root_dir: Path, max_samples: int) -> list[str]:
    """
    Load structured examples from Filter_Joke.csv and shortjokes.csv,
    ensuring strong representation of uncensored/vulgar Q&A jokes alongside clean styles.
    """
    buckets: dict[str, list[str]] = {
        "adult dirty": [],
        "clever pun": [],
        "dark humor": [],
        "roast": [],
        "funny": [],
    }
    seen: set[str] = set()

    for filename in ("Filter_Joke.csv", "shortjokes.csv"):
        csv_path = root_dir / filename
        if not csv_path.exists():
            continue
        with csv_path.open("r", encoding="utf-8", errors="ignore", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                raw = row.get("Joke") or row.get("joke") or ""
                formatted = format_joke_example(raw)
                if not formatted or formatted in seen:
                    continue
                seen.add(formatted)
                style = infer_style(raw)
                buckets[style].append(formatted)

    # Interleave buckets so vulgar/adult, pun, dark, roast, and general jokes are all balanced
    examples: list[str] = []
    idx = 0
    while len(examples) < max_samples:
        added = False
        for key in buckets:
            if idx < len(buckets[key]):
                examples.append(buckets[key][idx])
                added = True
                if len(examples) >= max_samples:
                    break
        if not added:
            break
        idx += 1
    return examples


class JokeDataset(Dataset):
    def __init__(self, texts: list[str], tokenizer, max_length: int = 112):
        self.encodings = tokenizer(
            [t + tokenizer.eos_token for t in texts],
            truncation=True,
            padding="max_length",
            max_length=max_length,
            return_tensors="pt",
        )

    def __len__(self) -> int:
        return self.encodings["input_ids"].size(0)

    def __getitem__(self, idx: int) -> dict[str, torch.Tensor]:
        input_ids = self.encodings["input_ids"][idx]
        attention_mask = self.encodings["attention_mask"][idx]
        labels = input_ids.clone()
        labels[attention_mask == 0] = -100
        return {
            "input_ids": input_ids,
            "attention_mask": attention_mask,
            "labels": labels,
        }


def main():
    parser = argparse.ArgumentParser(description="Fine-tune GPT-2 Medium on structured Setup/Punchline jokes.")
    parser.add_argument("--base-model", default="gpt2-medium", help="Base HF model or local dir (default: gpt2-medium)")
    parser.add_argument("--output", default="./fine-tuned-gpt2", help="Output directory for fine-tuned model")
    parser.add_argument("--epochs", type=int, default=3, help="Number of training epochs")
    parser.add_argument("--batch-size", type=int, default=4, help="Training batch size")
    parser.add_argument("--lr", type=float, default=3e-5, help="AdamW learning rate")
    parser.add_argument("--max-samples", type=int, default=12000, help="Max formatted jokes to train on")
    args = parser.parse_args()

    root_dir = Path(__file__).resolve().parent
    examples = load_training_examples(root_dir, args.max_samples)
    if not examples:
        raise RuntimeError("No training jokes found in Filter_Joke.csv or shortjokes.csv")

    device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
    print(f"Loaded {len(examples)} structured jokes | Training on {device.upper()}")

    tokenizer = AutoTokenizer.from_pretrained(args.base_model, use_fast=True)
    tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(args.base_model).to(device)

    dataset = JokeDataset(examples, tokenizer)
    loader = DataLoader(dataset, batch_size=args.batch_size, shuffle=True)

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    total_steps = len(loader) * args.epochs
    scheduler = get_cosine_schedule_with_warmup(optimizer, num_warmup_steps=max(10, total_steps // 10), num_training_steps=total_steps)

    model.train()
    for epoch in range(1, args.epochs + 1):
        running_loss = 0.0
        for step, batch in enumerate(loader, start=1):
            optimizer.zero_grad()
            outputs = model(
                input_ids=batch["input_ids"].to(device),
                attention_mask=batch["attention_mask"].to(device),
                labels=batch["labels"].to(device),
            )
            loss = outputs.loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            running_loss += loss.item()
            if step % 100 == 0 or step == len(loader):
                print(f"Epoch {epoch}/{args.epochs} | Step {step}/{len(loader)} | Loss: {running_loss / step:.4f}")

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(out_dir)
    tokenizer.save_pretrained(out_dir)
    print(f"Saved fine-tuned model to {out_dir}")


if __name__ == "__main__":
    main()

