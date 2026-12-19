(() => {
  const W = 1080;
  const H = 1920;
  const FONT = '-apple-system, BlinkMacSystemFont, "SF Pro Display", "Helvetica Neue", Helvetica, Arial, sans-serif';
  const font = (weight, size) => `${weight} ${size}px ${FONT}`;
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const easeOut = (t) => 1 - Math.pow(1 - clamp(t), 3);
  const easeInOut = (t) => { t = clamp(t); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
  const spring = (t) => { t = clamp(t); return t >= 1 ? 1 : 1 - Math.exp(-6.5 * t) * Math.cos(10.5 * t); };
  const local = (t, start, len) => clamp((t - start) / len);
  const fmt = (n) => Number(n || 0).toLocaleString();
  const fmtHour = (h) => (h % 12 || 12) + (h < 12 ? ' AM' : ' PM');
  const rad = (d) => (d * Math.PI) / 180;

  function loadImage(src) {
    return new Promise((resolve) => {
      if (!src) { resolve(null); return; }
      const img = new Image();
      img.crossOrigin = 'anonymous';
      img.decoding = 'async';
      const done = (v) => { clearTimeout(timer); resolve(v); };
      const timer = setTimeout(() => done(null), 12000);
      img.onload = () => done(img.naturalWidth ? img : null);
      img.onerror = () => done(null);
      img.src = src;
    });
  }

  function isClean(img) {
    try {
      const c = document.createElement('canvas');
      c.width = c.height = 2;
      const g = c.getContext('2d');
      g.drawImage(img, 0, 0, 2, 2);
      g.getImageData(0, 0, 1, 1);
      return true;
    } catch (e) {
      return false;
    }
  }

  function tinted(img, color) {
    if (!img) return null;
    const c = document.createElement('canvas');
    c.width = 256; c.height = 256;
    const g = c.getContext('2d');
    g.drawImage(img, 0, 0, 256, 256);
    g.globalCompositeOperation = 'source-in';
    g.fillStyle = color;
    g.fillRect(0, 0, 256, 256);
    return c;
  }

  function palette(r, gg, b) {
    const y = (0.299 * r + 0.587 * gg + 0.114 * b) / 255;
    const dark = y <= 0.62;
    return {
      bg: `rgb(${r},${gg},${b})`,
      ink: dark ? '#ffffff' : '#111111',
      soft: dark ? 'rgba(255,255,255,0.74)' : 'rgba(17,17,17,0.66)',
      faint: dark ? 'rgba(255,255,255,0.26)' : 'rgba(17,17,17,0.18)',
      dark,
    };
  }

  const FALLBACK = palette(243, 56, 9);
  const BRAND = FALLBACK;

  function swatches(img) {
    if (!img) return [];
    const c = document.createElement('canvas');
    c.width = c.height = 48;
    const g = c.getContext('2d', { willReadFrequently: true });
    g.drawImage(img, 0, 0, 48, 48);
    let px;
    try { px = g.getImageData(0, 0, 48, 48).data; } catch (e) { return []; }
    const buckets = new Map();
    for (let i = 0; i < px.length; i += 4) {
      const r = px[i], gg = px[i + 1], b = px[i + 2];
      const max = Math.max(r, gg, b), min = Math.min(r, gg, b);
      const k = (r >> 5) * 64 + (gg >> 5) * 8 + (b >> 5);
      const e = buckets.get(k) || { n: 0, r: 0, g: 0, b: 0, sat: 0, lum: 0 };
      e.n++; e.r += r; e.g += gg; e.b += b;
      e.sat += max ? (max - min) / max : 0;
      e.lum += (max + min) / 510;
      buckets.set(k, e);
    }
    const ranked = [...buckets.values()].map((e) => {
      const sat = e.sat / e.n;
      const lum = e.lum / e.n;
      return { rgb: [e.r / e.n, e.g / e.n, e.b / e.n].map(Math.round), score: e.n * (0.3 + sat * 1.6) * (lum > 0.1 && lum < 0.93 ? 1 : 0.12) };
    }).sort((x, y) => y.score - x.score);
    const picked = [];
    for (const r of ranked) {
      if (r.score < 4) break;
      if (picked.every((p) => dist(p, r.rgb) > 70)) picked.push(r.rgb);
      if (picked.length === 5) break;
    }
    return picked;
  }

  function dist(a, b) {
    return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  }

  function chooser() {
    let prev = null;
    return (imgs) => {
      const pool = imgs.filter(Boolean).flatMap((im) => swatches(im));
      let pick = pool.find((rgb) => !prev || dist(rgb, prev) > 110);
      if (!pick && pool.length) pick = pool.reduce((best, rgb) => (!prev || dist(rgb, prev) > dist(best, prev) ? rgb : best), pool[0]);
      if (!pick) return FALLBACK;
      prev = pick;
      return palette(pick[0], pick[1], pick[2]);
    };
  }

  function coverDraw(g, img, x, y, w, h, zoom = 1, fx = 0.5, fy = 0.4) {
    const iw = img.naturalWidth || img.width;
    const ih = img.naturalHeight || img.height;
    const s = Math.max(w / iw, h / ih) * zoom;
    const dw = iw * s;
    const dh = ih * s;
    g.drawImage(img, x + (w - dw) * fx, y + (h - dh) * fy, dw, dh);
  }

  function rr(g, x, y, w, h, r) {
    g.beginPath();
    if (g.roundRect) g.roundRect(x, y, w, h, r);
    else g.rect(x, y, w, h);
  }

  function fitFont(g, str, maxW, size, weight, min = 40) {
    let s = size;
    g.font = font(weight, s);
    while (s > min && g.measureText(str).width > maxW) {
      s -= 4;
      g.font = font(weight, s);
    }
    return s;
  }

  function wrap(g, str, maxW, maxLines) {
    const words = String(str || '').split(/\s+/).filter(Boolean);
    const lines = [];
    let cur = '';
    for (const w of words) {
      const next = cur ? cur + ' ' + w : w;
      if (g.measureText(next).width <= maxW || !cur) cur = next;
      else { lines.push(cur); cur = w; }
    }
    if (cur) lines.push(cur);
    if (lines.length > maxLines) {
      const kept = lines.slice(0, maxLines);
      let last = kept[maxLines - 1];
      while (last.length > 1 && g.measureText(last + '…').width > maxW) last = last.slice(0, -1);
      kept[maxLines - 1] = last + '…';
      return kept;
    }
    return lines;
  }

  function text(g, str, x, y, { size = 48, weight = 700, color = '#fff', align = 'left', alpha = 1, maxW = 0, track = -0.02 } = {}) {
    g.save();
    g.globalAlpha *= alpha;
    g.fillStyle = color;
    g.textAlign = align;
    g.textBaseline = 'alphabetic';
    const s = maxW ? fitFont(g, str, maxW, size, weight, Math.round(size * 0.5)) : size;
    g.font = font(weight, s);
    if ('letterSpacing' in g) g.letterSpacing = Math.round(s * track) + 'px';
    g.fillText(str, x, y);
    g.restore();
    return s;
  }

  function pill(g, str, x, y, { size = 44, fill = '#111', color = '#fff', outline = false, alpha = 1, align = 'left', pop = 1 } = {}) {
    g.save();
    g.font = font(800, size);
    const w = g.measureText(str).width + size * 1.5;
    const h = size * 1.8;
    const left = align === 'center' ? x - w / 2 : align === 'right' ? x - w : x;
    if (pop > 0.001) {
      g.globalAlpha *= alpha * clamp(pop * 1.5);
      const cx = left + w / 2;
      const cy = y + h / 2;
      g.translate(cx, cy);
      g.scale(pop, pop);
      g.translate(-cx, -cy);
      rr(g, left, y, w, h, h / 2);
      if (outline) {
        g.lineWidth = Math.max(3, size * 0.09);
        g.strokeStyle = fill;
        g.stroke();
        g.fillStyle = fill;
      } else {
        g.fillStyle = fill;
        g.fill();
        g.fillStyle = color;
      }
      g.textAlign = 'center';
      g.textBaseline = 'middle';
      g.fillText(str, cx, cy + size * 0.04);
    }
    g.restore();
    return w;
  }

  function monogram(g, name, x, y, s) {
    const grad = g.createLinearGradient(0, y, 0, y + s);
    grad.addColorStop(0, '#A5ABB8');
    grad.addColorStop(1, '#858994');
    g.fillStyle = grad;
    g.fillRect(x, y, s, s);
    const words = String(name || '♪').replace(/^the\s+/i, '').split(/\s+/).filter(Boolean);
    const letters = (words.slice(0, 2).map((w) => [...w][0]).join('') || '♪').toUpperCase();
    g.save();
    g.fillStyle = '#fff';
    g.font = font(600, Math.round(s * 0.4));
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillText(letters, x + s / 2, y + s / 2);
    g.restore();
  }

  function cover(g, img, cx, cy, size, { rot = 0, scale = 1, radius = 0.05, name = '', alpha = 1 } = {}) {
    if (scale <= 0.001) return;
    g.save();
    g.globalAlpha *= alpha * clamp(scale * 2);
    g.translate(cx, cy);
    g.rotate(rad(rot));
    g.scale(scale, scale);
    const r = size * radius;
    g.shadowColor = 'rgba(0,0,0,0.38)';
    g.shadowBlur = size * 0.11;
    g.shadowOffsetY = size * 0.05;
    rr(g, -size / 2, -size / 2, size, size, r);
    g.fillStyle = '#000';
    g.fill();
    g.shadowColor = 'transparent';
    rr(g, -size / 2, -size / 2, size, size, r);
    g.clip();
    if (img) coverDraw(g, img, -size / 2, -size / 2, size, size, 1, 0.5, 0.5);
    else monogram(g, name, -size / 2, -size / 2, size);
    g.restore();
  }

  function disc(g, img, cx, cy, r, { scale = 1, border = '#fff', bw = 0.035, name = '' } = {}) {
    if (scale <= 0.001) return;
    g.save();
    g.globalAlpha *= clamp(scale * 2);
    g.translate(cx, cy);
    g.scale(scale, scale);
    const b = r * bw;
    g.shadowColor = 'rgba(0,0,0,0.35)';
    g.shadowBlur = r * 0.25;
    g.shadowOffsetY = r * 0.12;
    g.beginPath();
    g.arc(0, 0, r + b, 0, Math.PI * 2);
    g.fillStyle = border;
    g.fill();
    g.shadowColor = 'transparent';
    g.beginPath();
    g.arc(0, 0, r, 0, Math.PI * 2);
    g.clip();
    if (img) coverDraw(g, img, -r, -r, r * 2, r * 2, 1, 0.5, 0.28);
    else monogram(g, name, -r, -r, r * 2);
    g.restore();
  }

  function sticker(g, n, cx, cy, r, { pop = 1, fill = '#fff', color = '#111' } = {}) {
    if (pop <= 0.001) return;
    g.save();
    g.translate(cx, cy);
    g.scale(pop, pop);
    g.shadowColor = 'rgba(0,0,0,0.25)';
    g.shadowBlur = r * 0.4;
    g.shadowOffsetY = r * 0.12;
    g.beginPath();
    g.arc(0, 0, r, 0, Math.PI * 2);
    g.fillStyle = fill;
    g.fill();
    g.shadowColor = 'transparent';
    g.fillStyle = color;
    g.font = font(900, Math.round(r * 1.05));
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillText(String(n), 0, r * 0.05);
    g.restore();
  }

  async function prepare(data, opts = {}) {
    const artists = (data.top_artists || []).slice(0, 5);
    const tracks = (data.top_tracks || []).slice(0, 5);
    const album = (data.top_albums || [])[0] || null;
    const artistSrc = opts.artistArt || ((a) => a.image || a.artwork);
    const artSrc = opts.art || ((t) => t.artwork);

    const [artistImgs, trackImgs, albumImg, logo] = await Promise.all([
      Promise.all(artists.map((a) => loadImage(artistSrc(a)))),
      Promise.all(tracks.map((t) => loadImage(artSrc(t)))),
      album ? loadImage(artSrc({ artwork: album.artwork, artist: album.artist, track: album.album })) : Promise.resolve(null),
      loadImage(opts.logoUrl),
    ]);
    const clean = (img) => (img && isClean(img) ? img : null);
    const aImgs = artistImgs.map(clean);
    const tImgs = trackImgs.map(clean);
    const alImg = clean(albumImg);
    const logoClean = clean(logo);
    const logos = { '#ffffff': tinted(logoClean, '#ffffff'), '#111111': tinted(logoClean, '#111111') };

    const label = data.label || 'Replay';
    const minutes = Number(data.minutes || 0);
    const hours = Math.round(minutes / 60);
    const byHour = data.by_hour || [];
    const peak = byHour.length ? byHour.indexOf(Math.max(...byHour)) : -1;
    const appName = opts.appName || 'Nowheard';
    const firstImg = tImgs[0] || aImgs[0] || alImg;
    const scenes = [];
    const tintFor = chooser();
    tintFor([]);

    const intro = BRAND;
    scenes.push({
      dur: 3.0,
      song: 'artist',
      pal: intro,
      draw(g, t) {
        g.fillStyle = intro.bg;
        g.fillRect(0, 0, W, H);
        const fan = [[1, -250, 860, -13, 440], [2, 250, 860, 13, 440], [0, 0, 790, 0, 540]];
        fan.forEach(([i, dx, cy, rot, size], k) => {
          if (!tracks[i]) return;
          const s = spring(local(t, 0.1 + k * 0.12, 0.9));
          cover(g, tImgs[i], W / 2 + dx * s, cy + (1 - s) * 120, size, { rot: rot * s, scale: 0.6 + 0.4 * s, alpha: clamp(s * 3), name: tracks[i].track });
        });
        const a = spring(local(t, 0.55, 0.9));
        text(g, 'Replay', W / 2, 1390 + (1 - a) * 90, { size: 250, weight: 900, align: 'center', color: intro.ink, alpha: clamp(a * 2), track: -0.05 });
        pill(g, label, W / 2, 1450, { size: 46, fill: intro.ink, color: intro.bg, align: 'center', pop: spring(local(t, 0.85, 0.8)) });
        const b = easeOut(local(t, 0.2, 0.6));
        if (logos[intro.ink]) g.drawImage(logos[intro.ink], W / 2 - 50, 210 - (1 - b) * 30, 100, 100);
      },
    });

    const mins = tintFor([tImgs[0], firstImg]);
    scenes.push({
      dur: 3.5,
      song: 'artist',
      pal: mins,
      draw(g, t) {
        g.fillStyle = mins.bg;
        g.fillRect(0, 0, W, H);
        const s = spring(local(t, 0.0, 1.0));
        if (tracks[0]) cover(g, tImgs[0], W / 2 + 20, 700, 700, { rot: -6 * s, scale: 0.7 + 0.3 * s, name: tracks[0].track });
        const n = Math.round(minutes * easeOut(local(t, 0.25, 1.5)));
        const a = easeOut(local(t, 0.2, 0.4));
        text(g, fmt(n), 56, 1440, { size: 400, weight: 900, color: mins.ink, alpha: a, maxW: W - 100, track: -0.06 });
        const w1 = pill(g, 'minutes', 64, 1500, { size: 50, fill: mins.ink, color: mins.bg, pop: spring(local(t, 0.9, 0.8)) });
        if (hours >= 2) pill(g, `≈ ${fmt(hours)} hours`, 64 + w1 + 20, 1500, { size: 50, fill: mins.ink, outline: true, pop: spring(local(t, 1.05, 0.8)) });
        const c = easeOut(local(t, 1.5, 0.6));
        text(g, `${fmt(data.plays)} plays · ${fmt(data.unique_artists)} artists · ${fmt(data.unique_tracks)} songs`, 64, 1780, { size: 38, weight: 600, color: mins.soft, alpha: c, maxW: W - 128 });
      },
    });

    if (artists[0]) {
      const top = artists[0];
      const pal = tintFor([aImgs[0], firstImg]);
      const words = String(top.artist).split(/\s+/);
      const head = words.length > 1 ? words[0] : '';
      const tail = words.length > 1 ? words.slice(1).join(' ') : words[0];
      scenes.push({
        dur: 4.0,
        song: 'artist',
        pal,
        draw(g, t) {
          g.fillStyle = pal.bg;
          g.fillRect(0, 0, W, H);
          text(g, 'Your #1 artist', 64, 250, { size: 40, weight: 700, color: pal.soft, alpha: easeOut(local(t, 0.1, 0.5)) });
          if (head) {
            const a = easeOut(local(t, 0.15, 0.7));
            text(g, head, 40 - (1 - a) * 400, 560, { size: 300, weight: 900, color: pal.ink, maxW: W - 60, track: -0.06 });
          }
          disc(g, aImgs[0], W / 2, 930, 380, { scale: spring(local(t, 0.05, 1.1)), name: top.artist });
          const b = easeOut(local(t, 0.35, 0.7));
          text(g, tail, W - 40 + (1 - b) * 400, 1520, { size: 300, weight: 900, color: pal.ink, align: 'right', maxW: W - 60, track: -0.06 });
          const w1 = pill(g, `${fmt(top.minutes)} min`, 64, 1660, { size: 44, fill: '#fff', color: '#111', pop: spring(local(t, 1.0, 0.8)) });
          pill(g, `${fmt(top.plays)} plays`, 64 + w1 + 18, 1660, { size: 44, fill: '#fff', color: '#111', pop: spring(local(t, 1.12, 0.8)) });
        },
      });
    }

    if (artists.length > 1) {
      const pal = tintFor([aImgs[1], aImgs[2], aImgs[0]]);
      scenes.push({
        dur: 3.5,
        song: 'artist',
        pal,
        draw(g, t) {
          g.fillStyle = pal.bg;
          g.fillRect(0, 0, W, H);
          const a = easeOut(local(t, 0.0, 0.5));
          text(g, 'Your rotation.', 56, 390 + (1 - a) * 40, { size: 140, weight: 900, color: pal.ink, alpha: a, maxW: W - 112, track: -0.05 });
          artists.forEach((ar, i) => {
            const s = spring(local(t, 0.25 + i * 0.12, 0.9));
            const cy = 610 + i * 250;
            g.save();
            g.globalAlpha = clamp(s * 2);
            g.translate((1 - s) * 500, 0);
            disc(g, aImgs[i], 64 + 100, cy, 100, { name: ar.artist, bw: 0.06 });
            sticker(g, i + 1, 64 + 26, cy - 72, 36, { fill: pal.ink, color: pal.bg });
            text(g, ar.artist, 310, cy - 4, { size: 64, weight: 800, color: pal.ink, maxW: W - 380 });
            text(g, `${fmt(ar.minutes)} minutes`, 310, cy + 56, { size: 38, weight: 600, color: pal.soft });
            g.restore();
          });
        },
      });
    }

    if (tracks[0]) {
      const pal = tintFor([tImgs[0], firstImg]);
      const song = tracks[0];
      scenes.push({
        dur: 4.0,
        song: 'top',
        pal,
        draw(g, t) {
          g.fillStyle = pal.bg;
          g.fillRect(0, 0, W, H);
          const s = spring(local(t, 0.0, 1.1));
          cover(g, tImgs[0], W / 2, 820, 800, { rot: -12 + 9 * s, scale: 0.55 + 0.45 * s, name: song.track });
          pill(g, 'Your #1 song', W / 2, 1310, { size: 40, fill: pal.ink, outline: true, align: 'center', pop: spring(local(t, 0.5, 0.8)) });
          const a = easeOut(local(t, 0.6, 0.6));
          const size = fitFont(g, song.track, W - 140, 120, 900, 76);
          g.font = font(900, size);
          const lines = wrap(g, song.track, W - 140, 2);
          lines.forEach((ln, i) => text(g, ln, W / 2, 1520 + i * size * 0.98 + (1 - a) * 40, { size, weight: 900, color: pal.ink, align: 'center', alpha: a, track: -0.04 }));
          const yAfter = 1520 + (lines.length - 1) * size * 0.98;
          const b = easeOut(local(t, 0.85, 0.6));
          text(g, song.artist, W / 2, yAfter + 84, { size: 52, weight: 700, color: pal.soft, align: 'center', alpha: b, maxW: W - 160 });
          pill(g, `${fmt(song.plays)} plays`, W / 2, yAfter + 130, { size: 42, fill: pal.ink, color: pal.bg, align: 'center', pop: spring(local(t, 1.1, 0.8)) });
        },
      });
    }

    if (tracks.length > 1) {
      const pal = tintFor([tImgs[1], tImgs[3], tImgs[0]]);
      const spots = [[340, 900, 500, -4], [810, 790, 350, 5], [800, 1190, 330, -3], [270, 1360, 320, 4], [610, 1520, 290, -6]];
      scenes.push({
        dur: 3.5,
        song: 'top',
        pal,
        draw(g, t) {
          g.fillStyle = pal.bg;
          g.fillRect(0, 0, W, H);
          const a = easeOut(local(t, 0.0, 0.5));
          text(g, 'Songs you', 56, 340 + (1 - a) * 40, { size: 150, weight: 900, color: pal.ink, alpha: a, track: -0.05 });
          text(g, 'wore out.', 56, 480 + (1 - a) * 40, { size: 150, weight: 900, color: pal.ink, alpha: a, track: -0.05 });
          tracks.forEach((tr, i) => {
            const [cx, cy, size, rot] = spots[i];
            const s = spring(local(t, 0.2 + i * 0.11, 0.9));
            const dy = (1 - s) * 200;
            cover(g, tImgs[i], cx, cy + dy, size, { rot: rot * s, scale: 0.5 + 0.5 * s, alpha: clamp(s * 2), name: tr.track });
            sticker(g, i + 1, cx - size / 2 + 6, cy - size / 2 + 6 + dy, 46, { pop: spring(local(t, 0.5 + i * 0.11, 0.7)) });
          });
          const b = easeOut(local(t, 1.2, 0.6));
          text(g, `1. ${tracks[0].track} · ${fmt(tracks[0].plays)} plays`, 64, 1820, { size: 38, weight: 700, color: pal.ink, alpha: b, maxW: W - 128 });
        },
      });
    }

    if (album) {
      const pal = tintFor([alImg, firstImg]);
      scenes.push({
        dur: 3.0,
        song: 'second',
        pal,
        draw(g, t) {
          g.fillStyle = pal.bg;
          g.fillRect(0, 0, W, H);
          const s = spring(local(t, 0.0, 1.0));
          const out = easeOut(local(t, 0.45, 0.9));
          g.save();
          g.translate(W / 2 - 60 + out * 230, 780);
          g.rotate(t * 1.6);
          g.shadowColor = 'rgba(0,0,0,0.35)';
          g.shadowBlur = 50;
          g.beginPath();
          g.arc(0, 0, 330, 0, Math.PI * 2);
          g.fillStyle = '#111';
          g.fill();
          g.shadowColor = 'transparent';
          g.strokeStyle = 'rgba(255,255,255,0.07)';
          g.lineWidth = 2;
          for (let r = 140; r < 325; r += 12) { g.beginPath(); g.arc(0, 0, r, 0, Math.PI * 2); g.stroke(); }
          g.beginPath();
          g.arc(0, 0, 110, 0, Math.PI * 2);
          g.fillStyle = pal.bg;
          g.fill();
          g.beginPath();
          g.arc(0, 0, 12, 0, Math.PI * 2);
          g.fillStyle = '#111';
          g.fill();
          g.restore();
          cover(g, alImg, W / 2 - 110, 780, 660, { rot: -3 * s, scale: 0.6 + 0.4 * s, radius: 0.03, name: album.album });
          pill(g, 'Top album', 64, 1260, { size: 40, fill: pal.ink, outline: true, pop: spring(local(t, 0.5, 0.8)) });
          const a = easeOut(local(t, 0.6, 0.6));
          const size = fitFont(g, album.album, W - 128, 130, 900, 80);
          g.font = font(900, size);
          const lines = wrap(g, album.album, W - 128, 2);
          lines.forEach((ln, i) => text(g, ln, 60, 1490 + i * size * 0.98 + (1 - a) * 40, { size, weight: 900, color: pal.ink, alpha: a, track: -0.045 }));
          const yAfter = 1490 + (lines.length - 1) * size * 0.98;
          const b = easeOut(local(t, 0.9, 0.6));
          text(g, `${album.artist} · ${fmt(album.minutes)} minutes`, 64, yAfter + 90, { size: 44, weight: 700, color: pal.soft, alpha: b, maxW: W - 128 });
        },
      });
    }

    if (peak >= 0 && byHour.some((x) => x > 0)) {
      const pal = tintFor([tImgs[2], tImgs[4], tImgs[3], alImg]);
      const max = Math.max(1, ...byHour);
      scenes.push({
        dur: 2.5,
        song: 'second',
        pal,
        draw(g, t) {
          g.fillStyle = pal.bg;
          g.fillRect(0, 0, W, H);
          const a = easeOut(local(t, 0.0, 0.5));
          text(g, 'You listen most around', 64, 420, { size: 60, weight: 700, color: pal.soft, alpha: a, maxW: W - 128 });
          const s = spring(local(t, 0.1, 0.9));
          text(g, fmtHour(peak), 50, 700 + (1 - s) * 80, { size: 330, weight: 900, color: pal.ink, alpha: clamp(s * 2), maxW: W - 100, track: -0.06 });
          const left = 64;
          const width = W - 128;
          const gap = 10;
          const bw = (width - gap * 23) / 24;
          const base = 1380;
          byHour.forEach((c, h) => {
            const k = spring(local(t, 0.25 + h * 0.025, 0.8));
            const bh = Math.max(14, (c / max) * 480) * k;
            if (bh <= 0) return;
            g.fillStyle = h === peak ? pal.ink : pal.faint;
            rr(g, left + h * (bw + gap), base - bh, bw, bh, Math.min(bw / 2, bh / 2));
            g.fill();
          });
          ['12 AM', '6 AM', '12 PM', '6 PM'].forEach((l, i) => text(g, l, left + i * 6 * (bw + gap), base + 60, { size: 30, weight: 600, color: pal.soft, alpha: a }));
          if (Number(data.best_streak || 0) > 1) pill(g, `${fmt(data.best_streak)}-day streak`, 64, 1580, { size: 50, fill: pal.ink, color: pal.bg, pop: spring(local(t, 1.0, 0.8)) });
        },
      });
    }

    const outro = BRAND;
    scenes.push({
      dur: 3.0,
      song: 'second',
      pal: outro,
      draw(g, t) {
        g.fillStyle = outro.bg;
        g.fillRect(0, 0, W, H);
        const a = spring(local(t, 0.0, 0.9));
        text(g, "That's your", 56, 420 + (1 - a) * 60, { size: 150, weight: 900, color: outro.ink, alpha: clamp(a * 2), track: -0.05 });
        text(g, 'Replay.', 56, 570 + (1 - a) * 60, { size: 150, weight: 900, color: outro.ink, alpha: clamp(a * 2), track: -0.05 });
        const stats = [[fmt(minutes), 'minutes'], [fmt(data.plays), 'plays'], [fmt(data.unique_artists), 'artists'], [fmt(data.best_streak), 'day streak']];
        stats.forEach(([v, l], i) => {
          const s = spring(local(t, 0.3 + i * 0.1, 0.8));
          if (s <= 0.001) return;
          const x = 64 + (i % 2) * 486;
          const y = 700 + Math.floor(i / 2) * 330;
          const cx = x + 238;
          const cy = y + 150;
          g.save();
          g.globalAlpha = clamp(s * 2);
          g.translate(cx, cy);
          g.rotate(rad((i % 2 ? 2 : -2) * s));
          g.scale(0.6 + 0.4 * s, 0.6 + 0.4 * s);
          g.translate(-cx, -cy);
          rr(g, x, y, 466, 300, 44);
          g.fillStyle = outro.ink;
          g.fill();
          text(g, v, x + 40, y + 170, { size: 120, weight: 900, color: outro.bg, maxW: 390, track: -0.05 });
          text(g, l, x + 42, y + 240, { size: 40, weight: 700, color: outro.bg, alpha: 0.8 });
          g.restore();
        });
        tracks.forEach((tr, i) => {
          const s = spring(local(t, 0.8 + i * 0.07, 0.7));
          cover(g, tImgs[i], 64 + 87 + i * 190, 1520, 168, { rot: (i % 2 ? 4 : -4), scale: s, radius: 0.08, name: tr.track });
        });
        const c = easeOut(local(t, 1.4, 0.6));
        text(g, `Made with ${appName}`, W / 2, H - 110, { size: 34, weight: 700, color: outro.soft, align: 'center', alpha: c });
      },
    });

    const TARGET = opts.duration || 30;
    const raw = scenes.reduce((n, sc) => n + sc.dur, 0);
    const stretch = Math.min(2, TARGET / raw);
    scenes.forEach((sc) => { sc.dur *= stretch; });
    const starts = [];
    let total = 0;
    scenes.forEach((sc) => { starts.push(total); total += sc.dur; });
    total = Math.round(total * 1000) / 1000;
    const TRANS = 0.55;

    const canvas = document.createElement('canvas');
    canvas.width = W;
    canvas.height = H;
    const g = canvas.getContext('2d', { alpha: false });
    g.imageSmoothingQuality = 'high';

    function sceneAt(t) {
      let i = 0;
      while (i < scenes.length - 1 && t >= starts[i + 1]) i++;
      return i;
    }

    function overlay(t, i, chromeIndex, bars) {
      const n = scenes.length;
      const pal = scenes[chromeIndex].pal;
      if (bars) {
        const gap = 8;
        const bw = (W - 80 - gap * (n - 1)) / n;
        for (let k = 0; k < n; k++) {
          const x = 40 + k * (bw + gap);
          g.fillStyle = pal.faint;
          rr(g, x, 40, bw, 6, 3);
          g.fill();
          const p = k < i ? 1 : k > i ? 0 : clamp((t - starts[k]) / scenes[k].dur);
          if (p > 0) {
            g.fillStyle = pal.ink;
            rr(g, x, 40, Math.max(6, bw * p), 6, 3);
            g.fill();
          }
        }
      }
      if (chromeIndex > 0 && chromeIndex < n - 1) {
        const lg = logos[pal.ink];
        if (lg) g.drawImage(lg, 40, 84, 52, 52);
        text(g, `Replay · ${label}`, 106, 124, { size: 32, weight: 700, color: pal.ink, alpha: 0.9, maxW: W - 200 });
      }
    }

    function draw(t, bars = true) {
      t = clamp(t, 0, total - 0.001);
      const i = sceneAt(t);
      const lt = t - starts[i];
      let chrome = i;
      if (i > 0 && lt < TRANS) {
        scenes[i - 1].draw(g, scenes[i - 1].dur - 0.001);
        const k = easeInOut(lt / TRANS);
        g.save();
        g.beginPath();
        g.arc(W / 2, H * 0.92, Math.hypot(W, H) * k, 0, Math.PI * 2);
        g.clip();
        scenes[i].draw(g, lt);
        g.restore();
        if (k < 0.5) chrome = i - 1;
      } else {
        scenes[i].draw(g, lt);
      }
      overlay(t, i, chrome, bars);
    }

    const XF = 0.7;
    const actx = opts.audioContext || null;
    let master = null;
    let dest = null;
    const segs = [];
    let live = [];

    async function loadBuffer(url) {
      if (!actx || !url) return null;
      try {
        const ctrl = new AbortController();
        const timer = setTimeout(() => ctrl.abort(), 10000);
        const res = await fetch(url, { signal: ctrl.signal, mode: 'cors' });
        clearTimeout(timer);
        if (!res.ok) return null;
        const bytes = await res.arrayBuffer();
        return await new Promise((resolve) => {
          const p = actx.decodeAudioData(bytes, resolve, () => resolve(null));
          if (p && p.catch) p.catch(() => resolve(null));
        });
      } catch (e) {
        return null;
      }
    }

    if (actx) {
      const previews = opts.previews || {};
      const urls = [...new Set(Object.values(previews).filter(Boolean))];
      const buffers = new Map();
      await Promise.all(urls.map(async (u) => buffers.set(u, await loadBuffer(u))));
      const order = ['artist', 'top', 'second'];
      const pick = (key) => {
        if (previews[key] && buffers.get(previews[key])) return previews[key];
        for (const k of order) if (previews[k] && buffers.get(previews[k])) return previews[k];
        return '';
      };
      scenes.forEach((sc, i) => {
        const url = pick(sc.song || 'second');
        if (!url) return;
        const last = segs[segs.length - 1];
        if (last && last.url === url) last.e = starts[i] + sc.dur;
        else segs.push({ url, buffer: buffers.get(url), s: starts[i], e: starts[i] + sc.dur });
      });
      if (segs.length) {
        segs[0].first = true;
        segs[segs.length - 1].last = true;
        segs[segs.length - 1].e = total;
        segs.forEach((sg) => {
          const span = sg.e - sg.s + (sg.first ? 0 : XF) + (sg.last ? 0 : XF);
          const room = sg.buffer.duration - span - 0.2;
          const lead = sg.first ? 0 : XF;
          sg.o = Math.max(lead, Math.min(lead + 4, room + lead));
        });
        master = actx.createGain();
        master.gain.value = 0.9;
        master.connect(actx.destination);
        if (actx.createMediaStreamDestination) {
          dest = actx.createMediaStreamDestination();
          master.connect(dest);
        }
      }
    }

    function stopAudio() {
      live.forEach((n) => { try { n.stop(); } catch (e) {} try { n.disconnect(); } catch (e) {} });
      live = [];
    }

    function scheduleAudio(fromT, base) {
      stopAudio();
      if (!master) return;
      const at = (T) => base + (T - fromT);
      for (const sg of segs) {
        const ws = sg.first ? sg.s : sg.s - XF;
        const we = sg.last ? total : sg.e + XF;
        if (we <= fromT) continue;
        const startT = Math.max(ws, fromT);
        const inA = sg.first ? 0 : sg.s - XF;
        const inB = sg.first ? 0.6 : sg.s + XF;
        const outA = sg.last ? total - 2.4 : sg.e - XF;
        const outB = sg.last ? total : sg.e + XF;
        const env = (T) => Math.min(clamp((T - inA) / Math.max(0.001, inB - inA)), clamp((outB - T) / Math.max(0.001, outB - outA)));
        const src = actx.createBufferSource();
        src.buffer = sg.buffer;
        const gn = actx.createGain();
        src.connect(gn);
        gn.connect(master);
        gn.gain.setValueAtTime(env(startT), at(startT));
        [inB, outA, outB].filter((T) => T > startT).sort((x, y) => x - y).forEach((T) => gn.gain.linearRampToValueAtTime(env(T), at(T)));
        const bufOff = sg.o + (startT - sg.s);
        src.start(at(startT), Math.max(0, Math.min(sg.buffer.duration - 0.05, bufOff)));
        src.stop(at(we) + 0.05);
        live.push(src);
      }
    }

    let soundOn = !!master;
    let playing = false;
    let startAt = 0;
    let offset = 0;
    let raf = 0;
    let useAudioClock = false;
    const listeners = { frame: [], end: [] };
    const emit = (name, v) => listeners[name].forEach((fn) => fn(v));
    const clock = () => (useAudioClock ? actx.currentTime : performance.now() / 1000);

    function now() {
      return playing ? clock() - startAt : offset;
    }

    function tick() {
      const t = now();
      draw(t);
      emit('frame', t);
      if (t >= total) {
        playing = false;
        offset = total;
        stopAudio();
        emit('end');
        return;
      }
      raf = requestAnimationFrame(tick);
    }

    function begin() {
      useAudioClock = !!(master && actx.state === 'running');
      if (useAudioClock) {
        const base = actx.currentTime + 0.06;
        scheduleAudio(offset, base);
        startAt = base - offset;
      } else {
        startAt = clock() - offset;
      }
      playing = true;
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(tick);
    }

    const player = {
      canvas,
      duration: total,
      scenes: starts.map((st, i) => ({ start: st, dur: scenes[i].dur })),
      hasAudio: !!master,
      songs: segs.map((sg) => ({ url: sg.url, start: sg.s, end: sg.e })),
      get sound() { return soundOn; },
      set sound(v) {
        soundOn = !!v && !!master;
        if (master) master.gain.setTargetAtTime(soundOn ? 0.9 : 0, actx.currentTime, 0.05);
      },
      get playing() { return playing; },
      get time() { return now(); },
      on(name, fn) { listeners[name].push(fn); },
      async play() {
        if (playing) return;
        if (offset >= total) offset = 0;
        if (actx && actx.state !== 'running') { try { await actx.resume(); } catch (e) {} }
        begin();
      },
      pause() {
        if (!playing) return;
        offset = now();
        playing = false;
        cancelAnimationFrame(raf);
        stopAudio();
      },
      seek(t) {
        offset = clamp(t, 0, total);
        if (playing) {
          playing = false;
          cancelAnimationFrame(raf);
          begin();
        }
        draw(offset);
        emit('frame', offset);
      },
      sceneIndex(t) { return sceneAt(t); },
      draw,
      snapshot(index) {
        const i = clamp(index, 0, scenes.length - 1);
        if (playing) this.pause();
        draw(starts[i] + scenes[i].dur * 0.92, false);
        return new Promise((resolve) => canvas.toBlob((blob) => {
          draw(offset);
          resolve(blob);
        }, 'image/png'));
      },
      async record(onProgress) {
        if (!window.MediaRecorder || !canvas.captureStream) throw new Error('This browser can’t record video. Try Safari or Chrome.');
        const types = [
          'video/mp4;codecs=avc1.640028,mp4a.40.2',
          'video/mp4;codecs=avc1,mp4a.40.2',
          'video/mp4',
          'video/webm;codecs=vp9,opus',
          'video/webm;codecs=vp8,opus',
          'video/webm',
        ];
        const type = types.find((x) => MediaRecorder.isTypeSupported(x)) || '';
        if (actx && actx.state !== 'running') { try { await actx.resume(); } catch (e) {} }
        const stream = canvas.captureStream(30);
        if (soundOn && dest) dest.stream.getAudioTracks().forEach((tr) => stream.addTrack(tr));
        const rec = new MediaRecorder(stream, { mimeType: type || undefined, videoBitsPerSecond: 10_000_000, audioBitsPerSecond: 192_000 });
        const chunks = [];
        rec.ondataavailable = (e) => { if (e.data && e.data.size) chunks.push(e.data); };
        const stopped = new Promise((resolve) => { rec.onstop = resolve; });
        const progress = (t) => onProgress && onProgress(t / total);
        listeners.frame.push(progress);
        this.pause();
        this.seek(0);
        rec.start(250);
        await this.play();
        await new Promise((resolve) => listeners.end.push(function once() {
          listeners.end.splice(listeners.end.indexOf(once), 1);
          resolve();
        }));
        await new Promise((r) => setTimeout(r, 300));
        rec.stop();
        await stopped;
        listeners.frame.splice(listeners.frame.indexOf(progress), 1);
        stream.getTracks().forEach((tr) => { if (tr.kind === 'video') tr.stop(); });
        const mime = (rec.mimeType || type || 'video/webm').split(';')[0];
        return { blob: new Blob(chunks, { type: mime }), ext: mime.includes('mp4') ? 'mp4' : 'webm', type: mime };
      },
      destroy() {
        this.pause();
        if (master) { try { master.disconnect(); } catch (e) {} }
      },
    };
    draw(0);
    return player;
  }

  window.NHReplayVideo = { prepare, W, H };
})();
