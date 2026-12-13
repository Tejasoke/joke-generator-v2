---
title: Joke Studio
emoji: 🎭
colorFrom: indigo
colorTo: slate
sdk: gradio
sdk_version: 5.16.0
app_file: app.py
pinned: false
---

# Joke Studio — FastAPI + React + Uncensored 3B (ZeroGPU)

An AI joke generator with real-time SSE streaming, powered by **FastAPI**, **React**, **Tailwind CSS v4**, and **Hugging Face ZeroGPU** running `huihui-ai/Qwen2.5-3B-Instruct-abliterated` (with a local Docker GGUF / GPT-2 fallback in `main.py`).

- **Creators**: Tejas Oke & Kartikey Singh

---

## Endpoints
- **`/`**: React Studio UI (Light/Dark theme, 6 styles, Safe Filter toggle, session history)
- **`/gradio`**: Gradio UI mounted via `gr.mount_gradio_app` for ZeroGPU integration
- **`/api/generate`** & **`/api/generate-stream`**: JSON & SSE joke generation endpoints
- **`/api/health`** & **`/docs`**: Health check and Swagger API docs
