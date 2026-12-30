FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 HF_HOME=/tmp/hf
RUN apt-get update && apt-get -y upgrade && apt-get clean && rm -rf /var/lib/apt/lists/*
WORKDIR /app
# CPU-only PyTorch (the default wheel on PyPI is the huge CUDA build)
RUN python -m pip install --no-cache-dir --upgrade \
    pip \
    "setuptools>=78.1.1" \
    "jaraco.context>=6.1.0" \
    "wheel>=0.46.2"
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install -r requirements.txt
# Bake the small LLM into the image => no internet needed at runtime, and Trivy scans it too
RUN python -c "from transformers import AutoTokenizer, AutoModelForSeq2SeqLM as M; n='google/flan-t5-small'; AutoTokenizer.from_pretrained(n).save_pretrained('/opt/model'); M.from_pretrained(n).save_pretrained('/opt/model')"
COPY app.py sla.py llm.py ./
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin appuser && mkdir /data && chown 10001 /data
USER 10001
EXPOSE 8080 9100
# 1 worker + threads: the LLM is loaded once, SQLite writes stay simple, metrics stay consistent
CMD ["gunicorn", "--workers", "1", "--threads", "4", "--timeout", "180", "--bind", "0.0.0.0:8080", "app:app"]
