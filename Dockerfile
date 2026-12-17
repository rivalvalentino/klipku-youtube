FROM node:22-slim AS pot-build
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN git clone --single-branch --branch 2.0.2 --depth 1 \
      https://github.com/Brainicism/bgutil-ytdlp-pot-provider.git /opt/bgutil \
    && cd /opt/bgutil/server && npm ci && npx tsc && npm prune --omit=dev

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 user
COPY --from=pot-build /usr/local/bin/node /usr/local/bin/node
COPY --from=pot-build --chown=user /opt/bgutil/server /opt/bgutil/server
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=user app.py editor.py README.md start.sh ./
COPY --chown=user templates templates
COPY --chown=user static static
RUN mkdir -p clips && chown -R user:user /app && chmod +x start.sh
USER user
ENV HOME=/home/user
EXPOSE 5000
CMD ["sh", "start.sh"]
