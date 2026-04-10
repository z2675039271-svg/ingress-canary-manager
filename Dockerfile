FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
COPY config.example.yaml ./config.yaml
RUN useradd -m icm && chown -R icm:icm /app
USER icm
CMD ["python", "-m", "icm", "--help"]
