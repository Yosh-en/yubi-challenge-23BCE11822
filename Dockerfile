FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir --default-timeout=100 --retries 10 -r requirements-dev.txt
COPY src ./src
COPY tests ./tests
COPY pytest.ini ./
COPY data ./data
RUN useradd --create-home --uid 10001 auditor && mkdir out && chown auditor out
USER auditor
CMD ["sh", "-c", "python -m pytest -q -p no:cacheprovider && python -m auditor.cli demo --calls 100000 --out out"]
