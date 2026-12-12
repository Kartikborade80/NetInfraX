FROM python:3.12-slim
WORKDIR /collector
RUN pip install --no-cache-dir uv
COPY collector/pyproject.toml collector/uv.lock ./
RUN uv sync --frozen --no-dev
COPY collector/ ./
ENV PATH="/collector/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1
CMD ["python", "-m", "agent.main"]
