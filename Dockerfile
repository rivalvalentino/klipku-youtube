FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 user
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=user app.py README.md ./
COPY --chown=user templates templates
COPY --chown=user static static
RUN mkdir -p clips && chown -R user:user /app
USER user
ENV HOME=/home/user PORT=5000
EXPOSE 5000
CMD ["sh", "-c", "gunicorn --workers 1 --threads 8 --timeout 600 --bind 0.0.0.0:${PORT:-5000} app:app"]
