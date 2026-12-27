FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary :all: -r requirements.txt
COPY vigie vigie
RUN python -m compileall -q vigie && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin vigie && install -d -o vigie -g vigie -m 700 /app/data
USER vigie
VOLUME /app/data
HEALTHCHECK --interval=60s --timeout=5s --start-period=10s CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8391/health', timeout=4)"]
ENTRYPOINT ["python", "-m", "vigie"]
CMD ["config.json"]
