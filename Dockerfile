FROM mcr.microsoft.com/playwright/python:v1.63.0-noble

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    unzip \
    xvfb \
    pulseaudio \
    dbus \
    dbus-x11 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN if [ "$(dpkg --print-architecture)" = "amd64" ]; then \
      playwright install chrome && playwright install-deps chrome; \
    else \
      playwright install chromium && playwright install-deps chromium; \
    fi

RUN mkdir -p /app/extensions/ubol /app/browser_data /app/data \
    && python3 -c "import io, json, pathlib, urllib.request, zipfile; \
        req = urllib.request.Request('https://api.github.com/repos/uBlockOrigin/uBOL-home/releases/latest', headers={'User-Agent': 'airscrobble-build'}); \
        data = json.loads(urllib.request.urlopen(req, timeout=20).read()); \
        asset = next(a['browser_download_url'] for a in data.get('assets', []) if a['name'].endswith('chromium.zip')); \
        raw = urllib.request.urlopen(urllib.request.Request(asset, headers={'User-Agent': 'airscrobble-build'}), timeout=30).read(); \
        zf = zipfile.ZipFile(io.BytesIO(raw)); \
        dest = pathlib.Path('/app/extensions/ubol'); \
        zf.extractall(dest); \
        manifests = list(dest.rglob('manifest.json')); \
        root = manifests[0].parent if manifests else dest; \
        [p.rename(dest / p.name) for p in list(root.iterdir())] if root != dest else None"

COPY . .

RUN chmod +x /app/entrypoint.sh

EXPOSE 5000

ENTRYPOINT ["/app/entrypoint.sh"]
