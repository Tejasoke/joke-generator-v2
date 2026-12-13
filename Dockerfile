# Stage 1: Build React frontend
FROM node:20-alpine AS frontend-builder
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: FastAPI + Uncensored 3B GGUF (llama.cpp) + GPT-2 fallback
FROM python:3.10-slim

# Install curl for healthcheck and build tools in case llama-cpp-python needs source build on ARM64
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    cmake \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user (required by Hugging Face Spaces)
RUN useradd -m -u 1000 user

WORKDIR /home/user/app

# Install pip, CPU-only PyTorch, llama-cpp-python (prebuilt CPU wheel when available), and remaining deps
COPY requirements.txt .
ENV CMAKE_ARGS="-DGGML_NATIVE=OFF"
RUN pip install --no-cache-dir --timeout=300 --retries=15 --upgrade pip typing_extensions
RUN pip install --no-cache-dir --timeout=300 --retries=15 torch --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir --timeout=300 --retries=15 --prefer-binary llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
RUN pip install --no-cache-dir --timeout=300 --retries=15 -r requirements.txt

# Copy FastAPI backend, curated Kaggle joke samples (139 KB), and built React SPA
COPY --chown=user:user main.py Filter_Joke.csv ./
COPY --chown=user:user --from=frontend-builder /frontend/dist ./frontend/dist

RUN mkdir -p /home/user/.cache/huggingface \
    && chown -R user:user /home/user/app /home/user/.cache

USER user
ENV HOME=/home/user \
    PATH="/home/user/.local/bin:$PATH" \
    HF_HOME=/home/user/.cache/huggingface \
    PORT=7860 \
    MODEL_BACKEND=auto \
    GGUF_REPO_ID=QuantFactory/Llama-3.2-3B-Instruct-abliterated-GGUF \
    GGUF_FILENAME=Llama-3.2-3B-Instruct-abliterated.Q4_K_M.gguf \
    HF_MODEL_ID=tejasoke/joke-generator-gpt2

EXPOSE 7860

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-7860}"]
