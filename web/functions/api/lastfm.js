const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
};

export async function onRequestOptions() {
  return new Response(null, { status: 204, headers: CORS_HEADERS });
}

export async function onRequestGet({ request, env }) {
  const apiKey = (env.LASTFM_API_KEY || "").trim();
  if (!apiKey) {
    return new Response(
      JSON.stringify({ error: 503, message: "Last.fm API key is not configured on this portal." }),
      { status: 503, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } }
    );
  }

  const url = new URL(request.url);
  const user = (url.searchParams.get("user") || "").trim();
  if (!user || !/^[A-Za-z0-9_-]{1,64}$/.test(user)) {
    return new Response(
      JSON.stringify({ error: 6, message: "Valid Last.fm username is required." }),
      { status: 400, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } }
    );
  }

  const rawLimit = parseInt(url.searchParams.get("limit") || "10", 10);
  const limit = Number.isFinite(rawLimit) ? Math.min(10, Math.max(1, rawLimit)) : 10;

  const target = new URL("https://ws.audioscrobbler.com/2.0/");
  target.searchParams.set("method", "user.getRecentTracks");
  target.searchParams.set("user", user);
  target.searchParams.set("api_key", apiKey);
  target.searchParams.set("format", "json");
  target.searchParams.set("limit", String(limit));

  try {
    const upstream = await fetch(target.toString(), {
      headers: { "User-Agent": "AirScrobble/2.0" },
    });
    const text = await upstream.text();
    return new Response(text, {
      status: upstream.status,
      headers: {
        ...CORS_HEADERS,
        "Content-Type": "application/json",
        "Cache-Control": "public, max-age=5",
      },
    });
  } catch {
    return new Response(
      JSON.stringify({ error: 502, message: "Could not reach Last.fm." }),
      { status: 502, headers: { ...CORS_HEADERS, "Content-Type": "application/json" } }
    );
  }
}
