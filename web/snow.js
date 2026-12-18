(() => {
  if (sessionStorage.getItem('air_holiday_dismissed') !== '1') {
    const bar = document.createElement('div');
    bar.setAttribute('role', 'region');
    bar.setAttribute('aria-label', 'Holiday greeting');
    bar.className = 'w-full bg-grouped border-b border-sep px-4 py-2 text-center text-[13px] text-ink-2 flex items-center justify-center gap-3 relative z-[60]';
    bar.innerHTML =
      '<span>Happy holidays from Nowheard.</span>' +
      '<button type="button" id="air-snow-toggle" class="text-accent">Pause snow</button>' +
      '<button type="button" id="air-holiday-close" aria-label="Dismiss holiday banner" class="absolute right-3 top-1/2 -translate-y-1/2 px-2 py-0.5 text-ink-3 hover:text-ink text-[17px]">&times;</button>';
    document.body.insertBefore(bar, document.body.firstChild);

    document.getElementById('air-holiday-close').addEventListener('click', () => {
      sessionStorage.setItem('air_holiday_dismissed', '1');
      bar.remove();
    });
  }

  const darkMQ = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  let flakeRGB = darkMQ && darkMQ.matches ? '245,245,247' : '142,160,190';
  if (darkMQ && darkMQ.addEventListener) darkMQ.addEventListener('change', (e) => { flakeRGB = e.matches ? '245,245,247' : '142,160,190'; });
  const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduced) {
    const t = document.getElementById('air-snow-toggle');
    if (t) t.remove();
    return;
  }

  const canvas = document.createElement('canvas');
  canvas.setAttribute('aria-hidden', 'true');
  canvas.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:40;';
  document.body.appendChild(canvas);
  const ctx = canvas.getContext('2d');

  let w = 0;
  let h = 0;
  let flakes = [];
  let running = sessionStorage.getItem('air_snow_paused') !== '1';
  let rafId = 0;

  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = window.innerWidth;
    h = window.innerHeight;
    canvas.width = Math.floor(w * dpr);
    canvas.height = Math.floor(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const count = Math.min(72, Math.max(28, Math.floor(w / 22)));
    flakes = Array.from({ length: count }, () => ({
      x: Math.random() * w,
      y: Math.random() * h,
      r: 0.9 + Math.random() * 1.9,
      vy: 0.35 + Math.random() * 0.75,
      vx: (Math.random() - 0.5) * 0.35,
      phase: Math.random() * Math.PI * 2,
      alpha: 0.16 + Math.random() * 0.38,
    }));
  }

  function step() {
    if (!running) return;
    if (document.visibilityState === 'visible') {
      ctx.clearRect(0, 0, w, h);
      for (const f of flakes) {
        f.phase += 0.012;
        f.x += f.vx + Math.sin(f.phase) * 0.25;
        f.y += f.vy;
        if (f.y > h + 6) {
          f.y = -6;
          f.x = Math.random() * w;
        }
        if (f.x > w + 6) f.x = -6;
        if (f.x < -6) f.x = w + 6;
        ctx.fillStyle = `rgba(${flakeRGB},${f.alpha.toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    rafId = requestAnimationFrame(step);
  }

  const toggleBtn = document.getElementById('air-snow-toggle');
  function syncToggle() {
    if (!toggleBtn) return;
    toggleBtn.textContent = running ? 'Pause snow' : 'Resume snow';
  }
  if (toggleBtn) {
    syncToggle();
    toggleBtn.addEventListener('click', () => {
      running = !running;
      sessionStorage.setItem('air_snow_paused', running ? '0' : '1');
      syncToggle();
      if (running) {
        step();
      } else {
        cancelAnimationFrame(rafId);
        ctx.clearRect(0, 0, w, h);
      }
    });
  }

  window.addEventListener('resize', resize, { passive: true });
  resize();
  if (running) step();
})();
