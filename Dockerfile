FROM mcr.microsoft.com/playwright/python:v1.63.0-noble

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    MALLOC_ARENA_MAX=2 \
    MALLOC_TRIM_THRESHOLD_=131072

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    unzip \
    xvfb \
    pulseaudio \
    dbus \
    dbus-x11 \
    && ARCH="$(dpkg --print-architecture)" \
    && if [ "$ARCH" = "amd64" ] || [ "$ARCH" = "arm64" ]; then \
         curl -fsSL "https://dl.google.com/linux/direct/google-chrome-stable_current_${ARCH}.deb" -o /tmp/chrome.deb \
         && apt-get install -y --no-install-recommends /tmp/chrome.deb \
         && rm -f /tmp/chrome.deb; \
       fi \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN if [ ! -x /usr/bin/google-chrome ] && [ ! -x /usr/bin/google-chrome-stable ]; then \
      playwright install chromium && playwright install-deps chromium; \
    fi

RUN mkdir -p /app/extensions/ubol /app/browser_data /app/data \
    && python3 -c "import io, json, pathlib, urllib.request, zipfile; \
        req = urllib.request.Request('https://api.github.com/repos/uBlockOrigin/uBOL-home/releases/latest', headers={'User-Agent': 'nowheard-build'}); \
        data = json.loads(urllib.request.urlopen(req, timeout=20).read()); \
        asset = next(a['browser_download_url'] for a in data.get('assets', []) if a['name'].endswith('chromium.zip')); \
        raw = urllib.request.urlopen(urllib.request.Request(asset, headers={'User-Agent': 'nowheard-build'}), timeout=30).read(); \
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
