FROM python:3.12-slim

WORKDIR /app
COPY server.py generate_seed.py README.md ./
COPY data/seed.json ./data/seed.json
COPY index.html styles.css ./
COPY js ./js

ENV PORT=8000
ENV HOST=0.0.0.0
EXPOSE 8000

CMD ["python", "server.py"]
