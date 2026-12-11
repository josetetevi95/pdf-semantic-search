# syntax=docker/dockerfile:1
# Single CPU image for ingestion, the API and the built frontend.
# Stages:
#   frontend      Node builds the React app from app/frontend/.
#   dependencies  uv installs the locked runtime dependencies into /app/.venv.
#   model         Downloads the embedding model weights once, at build time.
#   builder       Installs the project itself into the virtual environment.
#   runtime       Receives the virtual environment, the weights and the built
#                 frontend. Node, uv and the dev dependencies stay behind.

# Use the same model for the offline cache and the runtime defaults.
ARG EMBEDDING_MODEL_NAME=intfloat/multilingual-e5-small


FROM node:24-slim AS frontend
WORKDIR /frontend
# Dependencies first: this layer is rebuilt only when the lockfile changes.
COPY app/frontend/package.json app/frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY app/frontend/ ./
RUN npm run build


FROM python:3.12-slim AS dependencies
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /bin/uv
# Compile to bytecode at build time, so containers start without recompiling.
# Copy files instead of hard-linking them from the cache mount, which lives on
# another filesystem. Use the image's Python, never download another one.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Only the two dependency files are visible here, so editing the source code
# does not invalidate this layer (torch alone is a 200 MB download).
# torch comes from PyTorch's CPU-only index, as declared in pyproject.toml.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-dev --no-install-project


FROM dependencies AS model
ARG EMBEDDING_MODEL_NAME
ENV HF_HOME=/opt/huggingface
# Loading the model downloads only the files it needs (about 470 MB) and proves
# that it loads. This stage depends on the dependencies, not on the source code.
RUN /app/.venv/bin/python -c "import sys; from sentence_transformers import SentenceTransformer; SentenceTransformer(sys.argv[1], device='cpu')" "${EMBEDDING_MODEL_NAME}"


FROM dependencies AS builder
COPY pyproject.toml uv.lock README.md ./
COPY app/__init__.py ./app/__init__.py
COPY app/api/ ./app/api/
COPY app/core/ ./app/core/
COPY app/ingestion/ ./app/ingestion/
# Non-editable: the package is copied into the virtual environment, so the
# runtime stage needs neither the Python source tree nor uv.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable


FROM python:3.12-slim AS runtime
ARG EMBEDDING_MODEL_NAME
RUN useradd --create-home --uid 1000 app
WORKDIR /app
RUN install -d -o app -g app /app/storage /app/data/pdfs
COPY --from=model /opt/huggingface /opt/huggingface
COPY --from=builder /app/.venv /app/.venv
COPY --from=frontend /frontend/dist /app/app/frontend/dist
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PDF_SEARCH_STORAGE_DIR=/app/storage \
    PDF_SEARCH_PDFS_DIR=/app/data/pdfs \
    HF_HOME=/opt/huggingface \
    HF_HUB_OFFLINE=1 \
    PDF_SEARCH_EMBEDDING_MODEL_NAME=${EMBEDDING_MODEL_NAME}
USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=30s \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=2).close()"]
# Default command: the API. One worker, because each worker would load its own
# copy of the model. The ingestion command is documented in the README.
CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
