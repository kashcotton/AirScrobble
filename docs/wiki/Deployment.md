# Deployment

AirScrobble runs natively on both `linux/amd64` and `linux/arm64` (including Raspberry Pi 5, Linux VPS, and NAS) with official Google Chrome, Widevine DRM, and uBlock Origin Lite bundled inside the container image.

## Docker Compose

```sh
git clone https://github.com/kashcotton/AirScrobble.git
cd AirScrobble
cp .env.example .env
```

Edit `.env` to set `DASHBOARD_USERNAME`, `DASHBOARD_PASSWORD`, `FLASK_SECRET_KEY`, and optionally `AIRSCROBBLE_ENCRYPTION_KEY`, then start:

```sh
docker compose up -d --build
```

Open `http://<your-server-ip>:5000` and sign in.

## Coolify

AirScrobble includes [`coolify-compose.yml`](../../coolify-compose.yml) pre-configured for Coolify:

1. In Coolify, click **+ New Resource** → **Public Git Repository** (or **Git Repository with GitHub App**).
2. Enter `https://github.com/kashcotton/AirScrobble`.
3. Set **Build Pack** to **Docker Compose** and **Docker Compose Location** to `/coolify-compose.yml`.
4. Coolify auto-generates `DASHBOARD_PASSWORD` and `FLASK_SECRET_KEY`, attaches persistent volumes (`/app/data`, `/app/browser_data`), allocates `shm_size: 1gb` for Chrome, and routes HTTPS to port `5000`.
5. Assign your domain under **Domains** and click **Deploy**.

### Raspberry Pi 5 Behind a VPS Reverse Proxy (Tailscale / Headscale)

To keep your home IP hidden while running AirScrobble on a Raspberry Pi 5:

1. Deploy AirScrobble on your Pi 5 in Coolify with **Domains** left blank.
2. Under **Environment Variables**, set `BIND_IP=<PI_MESH_IP>` (e.g. `100.64.0.1`) and `HOST_PORT=5000`.
3. Verify from your VPS: `curl -I http://<PI_MESH_IP>:5000/health` returns `200 OK`.
4. In Cloudflare DNS, point your subdomain (e.g. `air.yourdomain.com`) to your VPS IP with proxy (orange cloud) enabled and SSL mode set to **Full (strict)**.
5. In Coolify on your VPS (**Servers → VPS → Proxy → Dynamic Configurations → + Add**), route `Host(\`air.yourdomain.com\`)` to `http://<PI_MESH_IP>:5000`.

## Portainer

Deploy [`portainer-stack.yml`](../../portainer-stack.yml) as a Portainer Stack using the multi-arch image `ghcr.io/kashcotton/airscrobble:latest`. Always replace the default password and secret key before deploying.

## Self-Hosting the Auth Portal (Cloudflare Pages)

The `web/` folder is a static Cloudflare Pages site with a Pages Function (`web/functions/api/token.js`) that signs MusicKit ES256 JWTs using Web Crypto:

1. Connect your fork in Cloudflare Dashboard → **Workers & Pages → Pages**.
2. Set **Framework preset** to `None`, **Build command** empty, **Build output directory** to `.`, and **Root directory** to `web`.
3. Add **Secret** variables under **Settings → Variables and Secrets**: `APPLE_TEAM_ID`, `APPLE_KEY_ID`, `APPLE_PRIVATE_KEY`.
4. Redeploy and confirm `/api/token` returns `{"ok":true,"token":"eyJ..."}`.
