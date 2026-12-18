(() => {
  const W = 1080;
  const H = 1920;
  const ACCENT = '#F33809';
  const FONT = '-apple-system, BlinkMacSystemFont, "SF Pro Display", "Helvetica Neue", Helvetica, Arial, sans-serif';
  const font = (weight, size) => `${weight} ${size}px ${FONT}`;
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const easeOut = (t) => 1 - Math.pow(1 - clamp(t), 3);
  const easeInOut = (t) => { t = clamp(t); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
  const easeBack = (t) => { t = clamp(t); const c = 1.4; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); };
  const local = (t, start, len) => clamp((t - start) / len);
  const fmt = (n) => Number(n || 0).toLocaleString();
  const fmtHour = (h) => (h % 12 || 12) + (h < 12 ? ' AM' : ' PM');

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

  function softBlur(img) {
    if (!img) return null;
    const small = document.createElement('canvas');
    small.width = 24; small.height = 42;
    const sg = small.getContext('2d');
    coverDraw(sg, img, 0, 0, 24, 42, 1);
    const mid = document.createElement('canvas');
    mid.width = 120; mid.height = 210;
    const mg = mid.getContext('2d');
    mg.imageSmoothingQuality = 'high';
    mg.drawImage(small, 0, 0, 120, 210);
    const out = document.createElement('canvas');
    out.width = 540; out.height = 960;
    const og = out.getContext('2d');
    og.imageSmoothingQuality = 'high';
    og.drawImage(mid, 0, 0, 540, 960);
    return out;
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

  function fitFont(g, text, maxW, size, weight, min = 40) {
    let s = size;
    g.font = font(weight, s);
    while (s > min && g.measureText(text).width > maxW) {
      s -= 4;
      g.font = font(weight, s);
    }
    return s;
  }

  function wrap(g, text, maxW, maxLines) {
    const words = String(text || '').split(/\s+/).filter(Boolean);
    const lines = [];
    let cur = '';
    for (const w of words) {
      const next = cur ? cur + ' ' + w : w;
      if (g.measureText(next).width <= maxW || !cur) cur = next;
      else { lines.push(cur); cur = w; }
    }
    if (cur) lines.push(cur);
    if (lines.length === 1 && g.measureText(lines[0]).width > maxW) {
      const chars = [...lines[0]];
      lines.length = 0;
      let buf = '';
      for (const ch of chars) {
        if (g.measureText(buf + ch).width > maxW && buf) { lines.push(buf); buf = ch; } else buf += ch;
      }
      if (buf) lines.push(buf);
    }
    if (lines.length > maxLines) {
      const kept = lines.slice(0, maxLines);
      let last = kept[maxLines - 1];
      while (last.length > 1 && g.measureText(last + '…').width > maxW) last = last.slice(0, -1);
      kept[maxLines - 1] = last + '…';
      return kept;
    }
    return lines;
  }

  function text(g, str, x, y, { size = 48, weight = 700, color = '#fff', align = 'left', alpha = 1, maxW = 0, spacing = 0 } = {}) {
    g.save();
    g.globalAlpha *= alpha;
    g.fillStyle = color;
    g.textAlign = align;
    g.textBaseline = 'alphabetic';
    if (maxW) fitFont(g, str, maxW, size, weight, Math.round(size * 0.55));
    else g.font = font(weight, size);
    if (spacing && 'letterSpacing' in g) g.letterSpacing = spacing + 'px';
    g.fillText(str, x, y);
    g.restore();
  }

  function caps(g, str, x, y, alpha = 1, align = 'left', color = ACCENT) {
    text(g, String(str).toUpperCase(), x, y, { size: 34, weight: 700, color, align, alpha, spacing: 3 });
  }

  function backdrop(g, blur, alpha, zoom = 1.1) {
    g.fillStyle = '#000';
    g.fillRect(0, 0, W, H);
    if (!blur) return;
    g.save();
    g.globalAlpha = alpha;
    coverDraw(g, blur, 0, 0, W, H, zoom, 0.5, 0.5);
    g.restore();
    const grad = g.createLinearGradient(0, 0, 0, H);
    grad.addColorStop(0, 'rgba(0,0,0,0.35)');
    grad.addColorStop(1, 'rgba(0,0,0,0.75)');
    g.fillStyle = grad;
    g.fillRect(0, 0, W, H);
  }

  function shadowed(g, fn, blur = 60, alpha = 0.45, offY = 30) {
    g.save();
    g.shadowColor = `rgba(0,0,0,${alpha})`;
    g.shadowBlur = blur;
    g.shadowOffsetY = offY;
    fn();
    g.restore();
  }

  function circleImage(g, img, cx, cy, r, fallbackName) {
    g.save();
    g.beginPath();
    g.arc(cx, cy, r, 0, Math.PI * 2);
    g.closePath();
    g.clip();
    if (img) coverDraw(g, img, cx - r, cy - r, r * 2, r * 2, 1, 0.5, 0.3);
    else monogram(g, fallbackName, cx - r, cy - r, r * 2);
    g.restore();
  }

  function squareImage(g, img, x, y, s, radius, fallbackName) {
    g.save();
    rr(g, x, y, s, s, radius);
    g.clip();
    if (img) coverDraw(g, img, x, y, s, s, 1, 0.5, 0.5);
    else monogram(g, fallbackName, x, y, s);
    g.restore();
  }

  function monogram(g, name, x, y, s) {
    const grad = g.createLinearGradient(0, y, 0, y + s);
    grad.addColorStop(0, '#A5ABB8');
    grad.addColorStop(1, '#858994');
    g.fillStyle = grad;
    g.fillRect(x, y, s, s);
    const words = String(name || '♪').replace(/^the\s+/i, '').split(/\s+/).filter(Boolean);
    const letters = (words.slice(0, 2).map((w) => [...w][0]).join('') || '♪').toUpperCase();
    text(g, letters, x + s / 2, y + s / 2 + s * 0.14, { size: Math.round(s * 0.4), weight: 600, align: 'center' });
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
    const logoWhite = tinted(clean(logo), '#fff');
    const logoAccent = clean(logo);
    const blurArtist = softBlur(aImgs[0] || tImgs[0]);
    const blurTrack = softBlur(tImgs[0] || aImgs[0]);
    const blurAlbum = softBlur(alImg || tImgs[0]);

    const label = data.label || 'Replay';
    const minutes = Number(data.minutes || 0);
    const peak = (data.by_hour || []).indexOf(Math.max(...(data.by_hour || [0])));
    const appName = opts.appName || 'Nowheard';
    const scenes = [];

    scenes.push({
      dur: 3.2,
      draw(g, t) {
        g.fillStyle = ACCENT;
        g.fillRect(0, 0, W, H);
        const glow = g.createRadialGradient(W / 2, H * 0.42, 0, W / 2, H * 0.42, W);
        glow.addColorStop(0, 'rgba(255,255,255,0.18)');
        glow.addColorStop(1, 'rgba(255,255,255,0)');
        g.fillStyle = glow;
        g.fillRect(0, 0, W, H);
        const s = easeBack(local(t, 0.1, 0.8));
        if (logoWhite) {
          const size = 260 * s;
          g.drawImage(logoWhite, W / 2 - size / 2, 560 - size / 2, size, size);
        }
        const a = easeOut(local(t, 0.5, 0.7));
        text(g, 'Replay', W / 2, 900 + (1 - a) * 50, { size: 168, weight: 800, align: 'center', alpha: a });
        const b = easeOut(local(t, 0.9, 0.7));
        text(g, label, W / 2, 990 + (1 - b) * 40, { size: 52, weight: 600, align: 'center', alpha: b * 0.9 });
        const c = easeOut(local(t, 1.5, 0.7));
        text(g, `Your music, by the numbers.`, W / 2, 1500, { size: 40, weight: 500, align: 'center', alpha: c * 0.85 });
      },
    });

    scenes.push({
      dur: 3.8,
      draw(g, t) {
        backdrop(g, blurArtist, 0.55, 1.15 + t * 0.02);
        const a = easeOut(local(t, 0.1, 0.6));
        caps(g, 'You listened for', W / 2, 640, a, 'center');
        const n = Math.round(minutes * easeInOut(local(t, 0.3, 1.8)));
        g.save();
        g.font = font(800, 250);
        const size = fitFont(g, fmt(minutes), W - 140, 250, 800, 120);
        g.restore();
        text(g, fmt(n), W / 2, 900, { size, weight: 800, align: 'center', alpha: a });
        text(g, 'minutes', W / 2, 1000, { size: 76, weight: 700, align: 'center', alpha: a });
        const b = easeOut(local(t, 2.0, 0.6));
        const hours = minutes / 60;
        const line = hours >= 48 ? `That's ${fmt(Math.round(hours / 24))} days of music.` : hours >= 2 ? `That's ${fmt(Math.round(hours))} hours of music.` : 'Every minute counted.';
        text(g, line, W / 2, 1180 + (1 - b) * 30, { size: 48, weight: 600, align: 'center', alpha: b * 0.92 });
        const c = easeOut(local(t, 2.4, 0.6));
        text(g, `${fmt(data.plays)} scrobbles · ${fmt(data.unique_artists)} artists · ${fmt(data.unique_tracks)} songs`, W / 2, 1260, {
          size: 36, weight: 500, align: 'center', alpha: c * 0.7, maxW: W - 160,
        });
      },
    });

    if (artists[0]) {
      const top = artists[0];
      scenes.push({
        dur: 4.4,
        draw(g, t) {
          g.fillStyle = '#000';
          g.fillRect(0, 0, W, H);
          if (aImgs[0]) coverDraw(g, aImgs[0], 0, 0, W, H * 0.78, 1.04 + t * 0.018, 0.5, 0.25);
          else if (blurArtist) coverDraw(g, blurArtist, 0, 0, W, H, 1.1);
          const grad = g.createLinearGradient(0, H * 0.35, 0, H * 0.8);
          grad.addColorStop(0, 'rgba(0,0,0,0)');
          grad.addColorStop(1, 'rgba(0,0,0,1)');
          g.fillStyle = grad;
          g.fillRect(0, 0, W, H);
          const a = easeOut(local(t, 0.3, 0.6));
          caps(g, 'Your top artist', 90, 1400, a);
          g.font = font(800, 124);
          const size = fitFont(g, top.artist, W - 180, 124, 800, 72);
          g.font = font(800, size);
          const lines = wrap(g, top.artist, W - 180, 2);
          const b = easeOut(local(t, 0.5, 0.7));
          lines.forEach((ln, i) => text(g, ln, 90, 1530 + i * size * 1.02 + (1 - b) * 40, { size, weight: 800, alpha: b }));
          const yAfter = 1530 + (lines.length - 1) * size * 1.02;
          const c = easeOut(local(t, 1.0, 0.6));
          text(g, `${fmt(top.minutes)} minutes · ${fmt(top.plays)} plays`, 90, yAfter + 90, { size: 44, weight: 600, alpha: c * 0.9 });
          if (top.track) text(g, `Most played: ${top.track}`, 90, yAfter + 150, { size: 38, weight: 500, alpha: c * 0.65, maxW: W - 180 });
        },
      });
    }

    const listScene = (title, items, imgs, round, sub) => ({
      dur: 4.4,
      draw(g, t) {
        backdrop(g, round ? blurArtist : blurTrack, 0.4, 1.2);
        const a = easeOut(local(t, 0.05, 0.5));
        text(g, title, 90, 380 + (1 - a) * 30, { size: 92, weight: 800, alpha: a });
        items.forEach((it, i) => {
          const k = easeOut(local(t, 0.35 + i * 0.14, 0.6));
          const y = 500 + i * 250;
          g.save();
          g.globalAlpha = k;
          g.translate((1 - k) * 120, 0);
          const s = 190;
          shadowed(g, () => {
            if (round) circleImage(g, imgs[i], 90 + s / 2, y + s / 2, s / 2, it.artist);
            else squareImage(g, imgs[i], 90, y, s, 22, it.track);
          }, 40, 0.35, 16);
          text(g, String(i + 1), 330, y + 82, { size: 56, weight: 800, color: i === 0 ? ACCENT : 'rgba(255,255,255,0.55)' });
          text(g, round ? it.artist : it.track, 400, y + 82, { size: 54, weight: 700, maxW: W - 490 });
          text(g, sub(it), 400, y + 140, { size: 36, weight: 500, color: 'rgba(255,255,255,0.62)', maxW: W - 490 });
          g.restore();
        });
      },
    });

    if (artists.length > 1) scenes.push(listScene('Top Artists', artists, aImgs, true, (a) => `${fmt(a.minutes)} minutes`));

    const heroArt = (kind, item, img, blur, sub) => ({
      dur: 4.0,
      draw(g, t) {
        backdrop(g, blur, 0.75, 1.15 + t * 0.02);
        const s = 760;
        const k = easeBack(local(t, 0.1, 0.9));
        const scale = 0.82 + 0.18 * k;
        const x = W / 2 - (s * scale) / 2;
        const y = 300 + (1 - k) * 60;
        g.save();
        g.globalAlpha = clamp(k * 1.4);
        shadowed(g, () => squareImage(g, img, x, y, s * scale, 36, kind === 'album' ? item.album : item.track), 90, 0.55, 40);
        g.restore();
        const a = easeOut(local(t, 0.7, 0.6));
        caps(g, kind === 'album' ? 'Your top album' : 'Your top song', W / 2, 1210, a, 'center');
        g.font = font(800, 84);
        const title = kind === 'album' ? item.album : item.track;
        const size = fitFont(g, title, W - 160, 84, 800, 56);
        g.font = font(800, size);
        const lines = wrap(g, title, W - 160, 2);
        lines.forEach((ln, i) => text(g, ln, W / 2, 1320 + i * size * 1.05 + (1 - a) * 30, { size, weight: 800, align: 'center', alpha: a }));
        const yAfter = 1320 + (lines.length - 1) * size * 1.05;
        const b = easeOut(local(t, 1.1, 0.6));
        text(g, item.artist, W / 2, yAfter + 80, { size: 50, weight: 600, align: 'center', alpha: b * 0.85, maxW: W - 160 });
        text(g, sub, W / 2, yAfter + 150, { size: 38, weight: 500, align: 'center', alpha: b * 0.6 });
      },
    });

    if (tracks[0]) scenes.push(heroArt('track', tracks[0], tImgs[0], blurTrack, `${fmt(tracks[0].plays)} plays`));
    if (tracks.length > 1) scenes.push(listScene('Top Songs', tracks, tImgs, false, (x) => `${x.artist} · ${fmt(x.plays)} plays`));
    if (album) scenes.push(heroArt('album', album, alImg, blurAlbum, `${fmt(album.minutes)} minutes`));

    if ((data.by_hour || []).some((x) => x > 0)) {
      scenes.push({
        dur: 4.2,
        draw(g, t) {
          backdrop(g, null, 0);
          const a = easeOut(local(t, 0.05, 0.5));
          caps(g, 'Your listening clock', W / 2, 420, a, 'center');
          text(g, `You listen most`, W / 2, 540, { size: 70, weight: 800, align: 'center', alpha: a });
          text(g, `around ${fmtHour(peak)}.`, W / 2, 625, { size: 70, weight: 800, align: 'center', alpha: a, color: ACCENT });
          const bars = data.by_hour;
          const max = Math.max(1, ...bars);
          const left = 90;
          const width = W - 180;
          const gap = 8;
          const bw = (width - gap * 23) / 24;
          const base = 1180;
          bars.forEach((c, h) => {
            const k = easeOut(local(t, 0.4 + h * 0.035, 0.7));
            const bh = Math.max(10, (c / max) * 420) * k;
            g.fillStyle = h === peak ? ACCENT : 'rgba(255,255,255,0.22)';
            rr(g, left + h * (bw + gap), base - bh, bw, bh, 6);
            g.fill();
          });
          ['12 AM', '6 AM', '12 PM', '6 PM'].forEach((l, i) => text(g, l, left + i * 6 * (bw + gap), base + 56, { size: 30, weight: 500, color: 'rgba(255,255,255,0.5)', alpha: a }));
          if (Number(data.best_streak || 0) > 1) {
            const b = easeOut(local(t, 1.6, 0.6));
            text(g, fmt(data.best_streak), W / 2, 1520 + (1 - b) * 30, { size: 170, weight: 800, align: 'center', alpha: b });
            text(g, 'day listening streak', W / 2, 1600, { size: 46, weight: 600, align: 'center', alpha: b * 0.85 });
          }
        },
      });
    }

    scenes.push({
      dur: 4.0,
      draw(g, t) {
        g.fillStyle = ACCENT;
        g.fillRect(0, 0, W, H);
        const a = easeOut(local(t, 0.05, 0.6));
        if (logoWhite) g.drawImage(logoWhite, W / 2 - 80, 300, 160, 160);
        text(g, "That's your", W / 2, 640 + (1 - a) * 30, { size: 96, weight: 800, align: 'center', alpha: a });
        text(g, 'Replay.', W / 2, 745 + (1 - a) * 30, { size: 96, weight: 800, align: 'center', alpha: a });
        const stats = [
          [fmt(minutes), 'minutes'],
          [fmt(data.plays), 'scrobbles'],
          [fmt(data.unique_artists), 'artists'],
          [fmt(data.best_streak), 'day streak'],
        ];
        stats.forEach(([v, l], i) => {
          const k = easeOut(local(t, 0.5 + i * 0.12, 0.6));
          const cx = i % 2 === 0 ? W * 0.3 : W * 0.7;
          const cy = 1020 + Math.floor(i / 2) * 260;
          text(g, v, cx, cy + (1 - k) * 30, { size: 92, weight: 800, align: 'center', alpha: k, maxW: W * 0.38 });
          text(g, l, cx, cy + 62, { size: 38, weight: 600, align: 'center', alpha: k * 0.85 });
        });
        if (artists[0]) {
          const b = easeOut(local(t, 1.2, 0.6));
          text(g, `#1 ${artists[0].artist}${tracks[0] ? ' · ' + tracks[0].track : ''}`, W / 2, 1600, {
            size: 38, weight: 600, align: 'center', alpha: b * 0.9, maxW: W - 160,
          });
        }
        const c = easeOut(local(t, 1.6, 0.6));
        text(g, `Made with ${appName}`, W / 2, H - 140, { size: 34, weight: 600, align: 'center', alpha: c * 0.8 });
      },
    });

    const starts = [];
    let total = 0;
    scenes.forEach((s) => { starts.push(total); total += s.dur; });
    const TRANS = 0.45;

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

    function overlay(t, i) {
      const n = scenes.length;
      if (i > 0 && i < n - 1) {
        const scrim = g.createLinearGradient(0, 0, 0, 260);
        scrim.addColorStop(0, 'rgba(0,0,0,0.55)');
        scrim.addColorStop(1, 'rgba(0,0,0,0)');
        g.fillStyle = scrim;
        g.fillRect(0, 0, W, 260);
      }
      const gap = 8;
      const bw = (W - 80 - gap * (n - 1)) / n;
      for (let k = 0; k < n; k++) {
        const x = 40 + k * (bw + gap);
        g.fillStyle = 'rgba(255,255,255,0.32)';
        rr(g, x, 40, bw, 6, 3);
        g.fill();
        const p = k < i ? 1 : k > i ? 0 : clamp((t - starts[k]) / scenes[k].dur);
        if (p > 0) {
          g.fillStyle = '#fff';
          rr(g, x, 40, bw * p, 6, 3);
          g.fill();
        }
      }
      if (i > 0 && i < n - 1) {
        if (logoAccent) g.drawImage(logoAccent, 40, 80, 56, 56);
        text(g, `Replay · ${label}`, 110, 122, { size: 32, weight: 600, color: 'rgba(255,255,255,0.9)', maxW: W - 200 });
      }
    }

    function draw(t) {
      t = clamp(t, 0, total - 0.001);
      const i = sceneAt(t);
      const lt = t - starts[i];
      if (i > 0 && lt < TRANS) {
        scenes[i - 1].draw(g, scenes[i - 1].dur - 0.001);
        const k = easeInOut(lt / TRANS);
        g.save();
        g.globalAlpha = k;
        g.translate(W / 2, H / 2 + (1 - k) * 80);
        g.scale(0.96 + 0.04 * k, 0.96 + 0.04 * k);
        g.translate(-W / 2, -H / 2);
        scenes[i].draw(g, lt);
        g.restore();
      } else {
        scenes[i].draw(g, lt);
      }
      overlay(t, i);
    }

    let audio = null;
    let actx = null;
    let gain = null;
    let dest = null;
    if (opts.previewUrl) {
      audio = new Audio();
      audio.crossOrigin = 'anonymous';
      audio.preload = 'auto';
      audio.src = opts.previewUrl;
    }

    function ensureAudioGraph() {
      if (!audio || actx) return;
      try {
        const AC = window.AudioContext || window.webkitAudioContext;
        actx = new AC();
        const src = actx.createMediaElementSource(audio);
        gain = actx.createGain();
        gain.gain.value = 0;
        src.connect(gain);
        gain.connect(actx.destination);
        if (actx.createMediaStreamDestination) {
          dest = actx.createMediaStreamDestination();
          gain.connect(dest);
        }
      } catch (e) {
        actx = null;
      }
    }

    let soundOn = !!audio;
    let playing = false;
    let startAt = 0;
    let offset = 0;
    let raf = 0;
    const listeners = { frame: [], end: [] };
    const emit = (name, v) => listeners[name].forEach((fn) => fn(v));

    function now() {
      return playing ? (performance.now() - startAt) / 1000 : offset;
    }

    function setVolume(t) {
      if (!gain || !actx) return;
      const v = soundOn ? Math.min(1, t / 1.2, Math.max(0, (total - t) / 2.2)) * 0.9 : 0;
      gain.gain.setTargetAtTime(v, actx.currentTime, 0.05);
    }

    function tick() {
      const t = now();
      draw(t);
      setVolume(t);
      emit('frame', t);
      if (t >= total) {
        playing = false;
        offset = total;
        if (audio) audio.pause();
        emit('end');
        return;
      }
      raf = requestAnimationFrame(tick);
    }

    const player = {
      canvas,
      duration: total,
      scenes: starts.map((s, i) => ({ start: s, dur: scenes[i].dur })),
      hasAudio: !!audio,
      get sound() { return soundOn; },
      set sound(v) { soundOn = !!v && !!audio; setVolume(now()); },
      get playing() { return playing; },
      get time() { return now(); },
      on(name, fn) { listeners[name].push(fn); },
      async play() {
        if (playing) return;
        if (offset >= total) offset = 0;
        ensureAudioGraph();
        if (actx && actx.state === 'suspended') { try { await actx.resume(); } catch (e) {} }
        if (audio) {
          try { audio.currentTime = Math.min(offset, 29); await audio.play(); } catch (e) {}
        }
        startAt = performance.now() - offset * 1000;
        playing = true;
        cancelAnimationFrame(raf);
        raf = requestAnimationFrame(tick);
      },
      pause() {
        if (!playing) return;
        offset = now();
        playing = false;
        cancelAnimationFrame(raf);
        if (audio) audio.pause();
      },
      seek(t) {
        offset = clamp(t, 0, total);
        if (playing) startAt = performance.now() - offset * 1000;
        if (audio) { try { audio.currentTime = Math.min(offset, 29); } catch (e) {} }
        draw(offset);
        emit('frame', offset);
      },
      sceneIndex(t) { return sceneAt(t); },
      draw,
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
        const stream = canvas.captureStream(30);
        ensureAudioGraph();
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
        if (audio) { audio.pause(); audio.src = ''; }
        if (actx) { try { actx.close(); } catch (e) {} }
      },
    };
    draw(0);
    return player;
  }

  window.NHReplayVideo = { prepare, W, H };
})();
