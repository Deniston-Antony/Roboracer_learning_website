/* LamaRRacing site script: theme button, table labels for phones, copy buttons, and the SVG charts.
   Charts draw at their element's width and redraw on resize; colours are CSS variables, so the
   theme switch repaints them without a redraw. Data comes from data/site-data.js (window.SITE). */
{
  const root = document.documentElement;
  const NS = 'http://www.w3.org/2000/svg';

  // ---------- theme ----------
  const btn = document.getElementById('theme');
  const isDark = () => root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  const label = () => { if (btn) btn.querySelector('span').textContent = isDark() ? 'Light theme' : 'Dark theme'; };
  if (btn) {
    btn.addEventListener('click', () => {
      root.dataset.theme = isDark() ? 'light' : 'dark';
      localStorage.setItem('theme', root.dataset.theme);
      label();
    });
    label();
  }

  // ---------- no autoplay for people who asked for less motion ----------
  if (matchMedia('(prefers-reduced-motion: reduce)').matches)
    for (const v of document.querySelectorAll('video[autoplay]')) { v.removeAttribute('autoplay'); v.pause(); }

  // ---------- table labels on phones (.stack) ----------
  for (const c of document.querySelectorAll('.stack td')) {
    let i = 0, p = c;
    while ((p = p.previousElementSibling)) i += p.colSpan;
    c.dataset.l = c.closest('table').rows[0].cells[i]?.textContent || '';
  }

  // ---------- copy buttons ----------
  for (const pre of document.querySelectorAll('pre')) {
    const b = document.createElement('button');
    b.className = 'copy'; b.type = 'button'; b.textContent = 'Copy';
    b.addEventListener('click', async () => {
      try { await navigator.clipboard.writeText(pre.querySelector('code')?.textContent || pre.textContent); b.textContent = 'Copied'; }
      catch { b.textContent = 'Select and copy'; }
      setTimeout(() => (b.textContent = 'Copy'), 1500);
    });
    pre.appendChild(b);
  }

  // ---------- chart helpers ----------
  const el = (tag, attrs = {}, parent) => {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (parent) parent.appendChild(n);
    return n;
  };
  const text = (parent, x, y, str, attrs = {}) => { const t = el('text', { x, y, ...attrs }, parent); t.textContent = str; return t; };
  const niceTicks = (lo, hi, n = 5) => {
    const step0 = (hi - lo) / n, mag = 10 ** Math.floor(Math.log10(step0));
    const step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => s >= step0);
    const out = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10));
    return out;
  };
  const fmt = (v, d = 2) => (Math.abs(v) < 1e-9 ? 0 : v).toFixed(d);

  function frame(host, cfg) {
    host.innerHTML = '';
    const W = host.clientWidth || 600, H = cfg.height || 300;
    const m = { l: 52, r: cfg.right || 24, t: cfg.yLabel ? 30 : 12, b: 42 };   // the y label gets its own row
    const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, height: H, role: 'img', 'aria-label': cfg.aria || '' }, host);
    const X = v => m.l + (v - cfg.x[0]) / (cfg.x[1] - cfg.x[0]) * (W - m.l - m.r);
    const Y = v => H - m.b - (v - cfg.y[0]) / (cfg.y[1] - cfg.y[0]) * (H - m.t - m.b);
    for (const v of niceTicks(cfg.y[0], cfg.y[1], cfg.yTicks || 5)) {
      el('line', { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: v === 0 ? 'ax' : 'gl' }, svg);
      text(svg, m.l - 8, Y(v) + 4, (cfg.yFmt || (x => x))(v), { 'text-anchor': 'end' });
    }
    for (const v of cfg.xTicksAt || niceTicks(cfg.x[0], cfg.x[1], Math.max(3, Math.floor(W / 110))))
      text(svg, X(v), H - m.b + 18, (cfg.xFmt || (x => x))(v), { 'text-anchor': 'middle' });
    el('line', { x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b, class: 'ax' }, svg);
    text(svg, (m.l + W - m.r) / 2, H - 6, cfg.xLabel || '', { 'text-anchor': 'middle' });
    text(svg, 4, m.t + 2, cfg.yLabel || '', { 'text-anchor': 'start', y: 10 });
    return { svg, W, H, m, X, Y };
  }

  function tooltip(host) {
    let t = host.querySelector('.tip');
    if (!t) { t = document.createElement('div'); t.className = 'tip'; host.appendChild(t); }
    return t;
  }
  function placeTip(tip, host, px, py) {
    tip.style.display = 'block';
    const hw = host.clientWidth, tw = tip.offsetWidth;
    tip.style.left = Math.min(Math.max(px + 14, 4), hw - tw - 4) + 'px';
    tip.style.top = Math.max(py - 10, 0) + 'px';
  }
  function tipRows(tip, head, rows) {  // rows: [colour, value, name]
    tip.textContent = '';
    const h = document.createElement('div'); h.textContent = head; tip.appendChild(h);
    for (const [c, v, n] of rows) {
      const r = document.createElement('div');
      const k = document.createElement('span'); k.className = 'k'; k.style.background = c; r.appendChild(k);
      const b = document.createElement('b'); b.textContent = v; r.appendChild(b);
      r.appendChild(document.createTextNode(' ' + n));
      tip.appendChild(r);
    }
  }
  function legend(host, items) {  // items: [name, colour, kind]
    const lg = document.createElement('div'); lg.className = 'legend';
    for (const [n, c, kind] of items) {
      const s = document.createElement('span'), i = document.createElement('i');
      if (kind === 'box') i.className = 'box';
      if (kind === 'dash') i.className = 'dash'; else i.style.background = c;
      s.appendChild(i); s.appendChild(document.createTextNode(n)); lg.appendChild(s);
    }
    host.before(lg);
  }
  function tableView(host, head, rows) {
    const d = document.createElement('details'); d.className = 'tv';
    const s = document.createElement('summary'); s.textContent = 'Table view'; d.appendChild(s);
    const w = document.createElement('div'); w.className = 'tw';
    const t = document.createElement('table'), th = t.createTHead().insertRow(), tb = t.createTBody();
    head.forEach((h, i) => { const c = document.createElement('th'); c.textContent = h; if (i) c.className = 'num'; th.appendChild(c); });
    for (const r of rows) { const tr = tb.insertRow(); r.forEach((v, i) => { const c = tr.insertCell(); c.textContent = v; if (i) c.className = 'num'; }); }
    w.appendChild(t); d.appendChild(w); host.after(d);
  }
  const nearest = (xs, x) => { let lo = 0, hi = xs.length - 1; while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (xs[mid] < x) lo = mid; else hi = mid; } return Math.abs(xs[lo] - x) < Math.abs(xs[hi] - x) ? lo : hi; };
  // Draw now, then again when the width changes. A redraw sets the chart's height, which must not
  // trigger the next one, so only the width counts, and the redraw waits for the next frame.
  const watch = (host, draw) => {
    let w = host.clientWidth;
    draw();
    new ResizeObserver(() => {
      if (host.clientWidth !== w) { w = host.clientWidth; requestAnimationFrame(draw); }
    }).observe(host);
  };

  // Line chart: series [{name, colour, x[], y[], dash?}] on one y axis, crosshair + tooltip.
  function lineChart(host, cfg) {
    legend(host, cfg.series.map(s => [s.name, s.colour, s.dash ? 'dash' : 'line']));
    const draw = () => {
      const f = frame(host, cfg);
      for (const s of cfg.series) {
        const d = s.x.map((x, i) => `${i ? 'L' : 'M'}${f.X(x).toFixed(1)} ${f.Y(s.y[i]).toFixed(1)}`).join('');
        el('path', { d, fill: 'none', stroke: s.dash ? 'var(--mute)' : s.colour, 'stroke-width': s.dash ? 1.5 : 2,
          'stroke-dasharray': s.dash ? '6 4' : 'none', 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, f.svg);
      }
      const cross = el('line', { y1: f.m.t, y2: f.H - f.m.b, class: 'ax', visibility: 'hidden' }, f.svg);
      const dots = cfg.series.map(s => el('circle', { r: 4.5, fill: s.dash ? 'var(--mute)' : s.colour, stroke: 'var(--panel)', 'stroke-width': 2, visibility: 'hidden' }, f.svg));
      const tip = tooltip(host);
      const move = e => {
        const r = f.svg.getBoundingClientRect(), px = (e.clientX - r.left) * f.W / r.width;
        const xv = cfg.x[0] + (px - f.m.l) / (f.W - f.m.l - f.m.r) * (cfg.x[1] - cfg.x[0]);
        if (xv < cfg.x[0] || xv > cfg.x[1]) return leave();
        cross.setAttribute('x1', f.X(xv)); cross.setAttribute('x2', f.X(xv)); cross.setAttribute('visibility', 'visible');
        const rows = cfg.series.map((s, k) => {
          const i = nearest(s.x, xv);
          dots[k].setAttribute('cx', f.X(s.x[i])); dots[k].setAttribute('cy', f.Y(s.y[i])); dots[k].setAttribute('visibility', 'visible');
          return [s.dash ? 'var(--mute)' : s.colour, (cfg.tipFmt || fmt)(s.y[i]), s.name];
        });
        tipRows(tip, `${cfg.xName || 'x'} ${(cfg.xFmt || fmt)(xv)}`, rows);
        placeTip(tip, host, e.clientX - host.getBoundingClientRect().left, e.clientY - host.getBoundingClientRect().top);
      };
      const leave = () => { tip.style.display = 'none'; cross.setAttribute('visibility', 'hidden'); dots.forEach(d => d.setAttribute('visibility', 'hidden')); };
      f.svg.addEventListener('pointermove', move); f.svg.addEventListener('pointerleave', leave);
      if (cfg.after) cfg.after(f);
    };
    watch(host, draw);
    if (cfg.table) tableView(host, cfg.table.head, cfg.table.rows);
  }

  // Column chart: bars [{label, value, colour, text (tip), tag (label at top)}]
  function columnChart(host, cfg) {
    legend(host, cfg.legend.map(([n, c]) => [n, c, 'box']));
    const draw = () => {
      const n = cfg.bars.length;
      const f = frame(host, { ...cfg, x: [0, n], xTicksAt: [] });
      const band = (f.W - f.m.l - f.m.r) / n, bw = Math.min(24, band * 0.6);
      const tip = tooltip(host);
      cfg.bars.forEach((b, i) => {
        const cx = f.m.l + band * (i + 0.5), y0 = f.Y(0), y1 = f.Y(b.value), h = y0 - y1, r = Math.min(4, h);
        const d = `M${cx - bw / 2} ${y0}V${y1 + r}Q${cx - bw / 2} ${y1} ${cx - bw / 2 + r} ${y1}H${cx + bw / 2 - r}Q${cx + bw / 2} ${y1} ${cx + bw / 2} ${y1 + r}V${y0}Z`;
        const bar = el('path', { d, fill: b.colour }, f.svg);
        text(f.svg, cx, y1 - 6, b.tag, { 'text-anchor': 'middle', class: 'lab' });
        text(f.svg, cx, f.H - f.m.b + 18, b.label, { 'text-anchor': 'middle' });
        const hit = el('rect', { x: cx - band / 2, y: f.m.t, width: band, height: f.H - f.m.t - f.m.b, fill: 'transparent', tabindex: 0, 'aria-label': `${b.label}: ${b.text}` }, f.svg);
        const show = e => {
          bar.setAttribute('opacity', .8);
          tip.textContent = '';
          b.text.split('\n').forEach((line, k) => { const dv = document.createElement(k ? 'div' : 'b'); dv.textContent = line; tip.appendChild(dv); if (!k) tip.appendChild(document.createElement('br')); });
          const hr = host.getBoundingClientRect(), br = hit.getBoundingClientRect();
          placeTip(tip, host, e?.clientX ? e.clientX - hr.left : br.left - hr.left + br.width / 2, e?.clientY ? e.clientY - hr.top : br.top - hr.top + 30);
        };
        const hide = () => { bar.setAttribute('opacity', 1); tip.style.display = 'none'; };
        hit.addEventListener('pointermove', show); hit.addEventListener('pointerleave', hide);
        hit.addEventListener('focus', () => show()); hit.addEventListener('blur', hide);
      });
    };
    watch(host, draw);
    if (cfg.table) tableView(host, cfg.table.head, cfg.table.rows);
  }

  // Scatter: points [{x, y, text}] plus reference lines [{name, pts:[[x,y],[x,y]], label}]
  function scatterChart(host, cfg) {
    legend(host, cfg.legend);
    const draw = () => {
      const f = frame(host, cfg);
      const tip = tooltip(host);
      for (const r of cfg.refs) {
        el('path', { d: `M${f.X(r.pts[0][0])} ${f.Y(r.pts[0][1])}L${f.X(r.pts[1][0])} ${f.Y(r.pts[1][1])}`, class: 'ref' }, f.svg);
        if (r.label) text(f.svg, f.X(r.at[0]), f.Y(r.at[1]), r.label, { 'text-anchor': r.anchor || 'start' });
      }
      for (const p of cfg.points) {
        const g = el('g', { tabindex: 0, 'aria-label': p.text.replace(/\n/g, ', ') }, f.svg);
        el('circle', { cx: f.X(p.x), cy: f.Y(p.y), r: 12, fill: 'transparent' }, g);
        const dot = el('circle', { cx: f.X(p.x), cy: f.Y(p.y), r: 5, fill: cfg.colour, stroke: 'var(--panel)', 'stroke-width': 2 }, g);
        const show = e => {
          dot.setAttribute('r', 6.5);
          tip.textContent = '';
          p.text.split('\n').forEach((line, k) => { const dv = document.createElement(k ? 'div' : 'b'); dv.textContent = line; tip.appendChild(dv); if (!k) tip.appendChild(document.createElement('br')); });
          const hr = host.getBoundingClientRect(), b = dot.getBoundingClientRect();
          placeTip(tip, host, b.left - hr.left + 8, b.top - hr.top - 4);
        };
        const hide = () => { dot.setAttribute('r', 5); tip.style.display = 'none'; };
        g.addEventListener('pointerenter', show); g.addEventListener('pointerleave', hide);
        g.addEventListener('focus', show); g.addEventListener('blur', hide);
      }
    };
    watch(host, draw);
    if (cfg.table) tableView(host, cfg.table.head, cfg.table.rows);
  }

  // Track map: raceline coloured by speed (one-hue ramp), track edges, start line, optional laps.
  function trackMap(host, cfg) {
    const T = window.SITE.track;
    const draw = () => {
      host.innerHTML = '';
      const xs = [...T.lx, ...T.rx], ys = [...T.ly, ...T.ry];
      const x0 = Math.min(...xs) - .3, x1 = Math.max(...xs) + .3, y0 = Math.min(...ys) - .3, y1 = Math.max(...ys) + .3;
      const W = host.clientWidth || 500, sc = W / (x1 - x0), H = Math.min((y1 - y0) * sc, cfg.maxH || 9999);
      const s2 = Math.min(sc, H / (y1 - y0)), ox = (W - (x1 - x0) * s2) / 2;
      const P = (x, y) => `${(ox + (x - x0) * s2).toFixed(1)} ${(H - (y - y0) * s2).toFixed(1)}`;
      const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, height: H, role: 'img', 'aria-label': cfg.aria }, host);
      const poly = (X, Y) => X.map((x, i) => `${i ? 'L' : 'M'}${P(x, Y[i])}`).join('') + 'Z';
      el('path', { d: poly(T.lx, T.ly) + poly(T.rx, T.ry), fill: 'var(--tint)', 'fill-rule': 'evenodd', stroke: 'var(--axis)', 'stroke-width': 1.5 }, svg);
      const vmin = Math.min(...T.vx), vmax = Math.max(...T.vx);
      const ramp = ['#84b9f3', '#519ced', '#257de0', '#1b64be', '#1757ac'];
      for (let i = 0; i < T.x.length - 1; i++) {
        const k = Math.min(ramp.length - 1, Math.floor((T.vx[i] - vmin) / (vmax - vmin + 1e-9) * ramp.length));
        el('line', { x1: P(T.x[i], T.y[i]).split(' ')[0], y1: P(T.x[i], T.y[i]).split(' ')[1], x2: P(T.x[i + 1], T.y[i + 1]).split(' ')[0], y2: P(T.x[i + 1], T.y[i + 1]).split(' ')[1], stroke: ramp[k], 'stroke-width': 4, 'stroke-linecap': 'round' }, svg);
      }
      const [sx, sy] = P(T.x[0], T.y[0]).split(' ').map(Number);
      el('circle', { cx: sx, cy: sy, r: 7, fill: 'var(--acc)', stroke: 'var(--panel)', 'stroke-width': 2 }, svg);
      text(svg, sx + 12, sy + 4, 'start, s = 0', { class: 'lab' });
      const tip = tooltip(host);
      svg.addEventListener('pointermove', e => {
        const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * W / r.width, py = (e.clientY - r.top) * H / r.height;
        const mx = x0 + (px - ox) / s2, my = y0 + (H - py) / s2;
        let bi = 0, bd = 1e9;
        T.x.forEach((x, i) => { const d = (x - mx) ** 2 + (T.y[i] - my) ** 2; if (d < bd) { bd = d; bi = i; } });
        if (bd > 0.6) { tip.style.display = 'none'; return; }
        tip.textContent = '';
        const b = document.createElement('b'); b.textContent = `${T.vx[bi].toFixed(2)} m/s`; tip.appendChild(b);
        const d = document.createElement('div'); d.textContent = `raceline speed at s = ${T.s[bi].toFixed(1)} m`; tip.appendChild(d);
        placeTip(tip, host, e.clientX - host.getBoundingClientRect().left, e.clientY - host.getBoundingClientRect().top);
      });
      svg.addEventListener('pointerleave', () => (tip.style.display = 'none'));
    };
    watch(host, draw);
  }

  window.Charts = { lineChart, columnChart, scatterChart, trackMap, fmt };
}
