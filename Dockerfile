FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 appuser

COPY app ./app

ARG GIT_SHA=dev
ENV GIT_SHA=${GIT_SHA} \
    APP_ENV=learn \
    DEVELOPER_NAME=yuj-tanaka \
    AZURE_OPENAI_ENDPOINT=https://ai-csuops3-shared.services.ai.azure.com/openai/v1 \
    AZURE_OPENAI_DEPLOYMENT=gpt-6.2-astra \
    PORT=8080 \
    HOME=/home/appuser

EXPOSE 8080

USER appuser

CMD ["python", "app/server.py"]
