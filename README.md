---
title: Joke Studio
emoji: 🎭
colorFrom: indigo
colorTo: gray
sdk: gradio
sdk_version: 5.16.0
app_file: app.py
pinned: false
---

# Joke Studio — FastAPI + React + Uncensored 3B (ZeroGPU)

An AI joke generator with real-time SSE streaming, powered by **FastAPI**, **React**, **Tailwind CSS v4**, and **Hugging Face ZeroGPU** running `dphn/Dolphin3.0-Llama3.2-3B` (with fallbacks to `Qwen/Qwen2.5-3B-Instruct` and `tejasoke/joke-generator-gpt2`).

- **Creators**: Tejas Oke & Kartikey Singh

---

## Endpoints
- **`/`**: React Studio UI (Light/Dark theme, 6 styles, Safe Filter toggle, session history)
- **`/gradio`**: Gradio UI mounted via `gr.mount_gradio_app` for ZeroGPU integration
- **`/api/generate`** & **`/api/generate-stream`**: JSON & SSE joke generation endpoints
- **`/api/health`** & **`/docs`**: Health check and Swagger API docs
