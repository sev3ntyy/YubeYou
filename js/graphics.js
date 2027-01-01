// Генерация обложек, аватаров и анимированного демо-плеера без внешних ресурсов

window.G = (() => {
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));

  function hash(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }

  function dataUri(svg) {
    return "data:image/svg+xml;charset=UTF-8," + encodeURIComponent(svg);
  }

  // Вся графика YubeYou держится в фиолетовом градиенте (от индиго до фуксии)
  function palette(key, shift = 0) {
    const h = hash(String(key));
    const h1 = 252 + (h % 42) + shift;
    const h2 = Math.min(332, h1 + 30 + ((h >>> 5) % 38));
    return [`hsl(${h1} 84% 58%)`, `hsl(${h2} 88% 52%)`];
  }

  function motifSvg(motif, c1, c2, seed, w, h) {
    let out = "";
    const r = (n) => ((seed * (n + 3) * 9301 + 49297) % 233280) / 233280;
    if (motif === "grid") {
      out += `<g opacity="0.28" stroke="#fff" stroke-width="1.5">`;
      for (let i = -8; i <= 16; i++) out += `<line x1="${i * 60}" y1="0" x2="${i * 60 + 160}" y2="${h}"/>`;
      for (let j = 1; j <= 9; j++) out += `<line x1="0" y1="${j * 44}" x2="${w}" y2="${j * 44}"/>`;
      out += `</g><circle cx="${w * 0.76}" cy="${h * 0.36}" r="${h * 0.34}" fill="${c2}" opacity="0.45"/>`;
    } else if (motif === "waves") {
      for (let k = 0; k < 5; k++) {
        const y = h * (0.45 + k * 0.11);
        out += `<path d="M0 ${y} Q ${w * 0.25} ${y - 70 + k * 12}, ${w * 0.5} ${y} T ${w} ${y} L ${w} ${h} L 0 ${h} Z"
          fill="${k % 2 ? c2 : "#ffffff"}" opacity="${0.1 + k * 0.06}"/>`;
      }
    } else if (motif === "orbit") {
      for (let k = 1; k <= 5; k++) {
        out += `<circle cx="${w * 0.73}" cy="${h * 0.45}" r="${k * h * 0.12}" fill="none"
          stroke="#fff" stroke-width="${k === 3 ? 3 : 1.5}" opacity="${0.35 - k * 0.04}"/>`;
      }
      out += `<circle cx="${w * 0.73}" cy="${h * 0.45}" r="${h * 0.16}" fill="${c2}" opacity="0.85"/>`;
      for (let k = 0; k < 6; k++) {
        const a = r(k) * Math.PI * 2;
        const rad = (2 + (k % 3)) * h * 0.12;
        out += `<circle cx="${w * 0.73 + Math.cos(a) * rad}" cy="${h * 0.45 + Math.sin(a) * rad}"
          r="${5 + (k % 3) * 3}" fill="#fff" opacity="0.75"/>`;
      }
    } else if (motif === "bars") {
      for (let k = 0; k < 16; k++) {
        const bh = 60 + r(k) * h * 0.62;
        const bw = w / 20;
        out += `<rect x="${k * (w / 16) + 8}" y="${h - bh}" width="${bw}" height="${bh}" rx="6"
          fill="${k % 3 ? "#fff" : c2}" opacity="${0.14 + r(k + 9) * 0.3}"/>`;
      }
    } else {
      for (let k = 0; k < 13; k++) {
        out += `<circle cx="${r(k) * w}" cy="${r(k + 20) * h}" r="${18 + r(k + 40) * 86}"
          fill="${k % 2 ? "#fff" : c2}" opacity="${0.08 + r(k + 7) * 0.22}"/>`;
      }
    }
    return out;
  }

  function thumbnail(video, frame = 0) {
    const [c1, c2] = palette(video.id, frame * 4);
    const isShort = video.isShort;
    const w = isShort ? 360 : 640;
    const h = isShort ? 640 : 360;
    const seed = hash(video.id + frame);
    const words = (video.badge || video.title || "ВИДЕО").split(/\s+/).slice(0, 3);
    const lines = [];
    let cur = "";
    for (const word of words) {
      if ((cur + " " + word).trim().length > 11 && cur) { lines.push(cur); cur = word; }
      else cur = (cur + " " + word).trim();
    }
    if (cur) lines.push(cur);
    const fs = isShort ? 46 : (lines.length > 2 ? 40 : 52);
    const text = lines.map((line, i) =>
      `<text x="36" y="${h - 48 - (lines.length - 1 - i) * (fs + 6)}" font-family="Segoe UI,Arial,sans-serif"
        font-size="${fs}" font-weight="900" letter-spacing="-1" fill="#fff"
        style="paint-order:stroke;stroke:rgba(0,0,0,.35);stroke-width:3px">${esc(line)}</text>`
    ).join("");
    const cat = esc(video.category || "");
    const shift = frame * 19;
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">
      <defs>
        <linearGradient id="g" x1="0" y1="0" x2="1" y2="1" gradientTransform="rotate(${12 + frame * 7} .5 .5)">
          <stop offset="0%" stop-color="${esc(c1)}"/><stop offset="100%" stop-color="${esc(c2)}"/>
        </linearGradient>
        <linearGradient id="sh" x1="0" y1="0" x2="0" y2="1">
          <stop offset="35%" stop-color="#000" stop-opacity="0"/><stop offset="100%" stop-color="#000" stop-opacity=".62"/>
        </linearGradient>
      </defs>
      <rect width="${w}" height="${h}" fill="url(#g)"/>
      <g transform="translate(${shift % 40 - 20},0)">${motifSvg(video.motif || "circles", c1, c2, seed, w, h)}</g>
      <rect width="${w}" height="${h}" fill="url(#sh)"/>
      <rect x="28" y="26" rx="20" ry="20" width="${Math.max(86, cat.length * 11 + 30)}" height="36"
        fill="rgba(0,0,0,.38)"/>
      <text x="44" y="50" font-family="Segoe UI,Arial,sans-serif" font-size="17" font-weight="700" fill="#fff">${cat}</text>
      <circle cx="${w - 42}" cy="44" r="14" fill="rgba(255,255,255,.2)"/>
      <path d="M${w - 47} 37 L${w - 36} 44 L${w - 47} 51 Z" fill="#fff"/>
      ${text}
    </svg>`;
    return dataUri(svg);
  }

  function avatar(name, color = "#a855f7", size = 80) {
    const initials = String(name || "?").trim().split(/\s+/).slice(0, 2)
      .map((w) => w[0] || "").join("").toUpperCase();
    const [c1, c2] = palette(name || color);
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 80 80">
      <defs><linearGradient id="a" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="${esc(c1)}"/><stop offset="100%" stop-color="${esc(c2)}"/>
      </linearGradient></defs>
      <rect width="80" height="80" rx="40" fill="url(#a)"/>
      <circle cx="60" cy="20" r="24" fill="#fff" opacity=".13"/>
      <text x="40" y="51" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif"
        font-size="30" font-weight="800" fill="#fff">${esc(initials)}</text>
    </svg>`;
    return dataUri(svg);
  }

  function fmtViews(n) {
    n = Number(n) || 0;
    if (n >= 1e9) return (n / 1e9).toFixed(1).replace(/\.0$/, "") + " млрд";
    if (n >= 1e6) return (n / 1e6).toFixed(1).replace(/\.0$/, "") + " млн";
    if (n >= 1e3) return (n / 1e3).toFixed(1).replace(/\.0$/, "") + " тыс.";
    return String(n);
  }

  function fmtTime(sec) {
    sec = Math.max(0, Math.floor(Number(sec) || 0));
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = sec % 60;
    return (h ? h + ":" + String(m).padStart(2, "0") : String(m)) + ":" + String(s).padStart(2, "0");
  }

  function fmtDate(v) {
    if (typeof v === "number") {
      if (v === 0) return "сегодня";
      if (v === 1) return "вчера";
      const forms = ["день", "дня", "дней"];
      const n = v % 100, n1 = n % 10;
      const f = n > 10 && n < 20 ? forms[2] : n1 > 1 && n1 < 5 ? forms[1] : n1 === 1 ? forms[0] : forms[2];
      return `${v} ${f} назад`;
    }
    try {
      return new Date(v).toLocaleDateString("ru-RU", { day: "numeric", month: "long", year: "numeric" });
    } catch { return "недавно"; }
  }

  function money(n) {
    return new Intl.NumberFormat("ru-RU", { style: "currency", currency: "RUB", maximumFractionDigits: 2 }).format(n || 0);
  }

  // Анимированный демо-плеер для каталога (реальные загруженные файлы играют через <video>)
  class DemoCanvas {
    constructor(canvas, video) {
      this.canvas = canvas;
      this.ctx = canvas.getContext("2d");
      this.video = video;
      this.t = 0;
      this.playing = false;
      this.speed = 1;
      this.duration = video.duration || 600;
      this.last = 0;
      this.raf = null;
      this.words = (video.title || "ТУБА").split(/\s+/).filter(Boolean);
      this.resize();
      this.draw(0);
    }
    resize() {
      const rect = this.canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.w = Math.max(320, rect.width || 800);
      this.h = Math.max(180, rect.height || 450);
      this.canvas.width = this.w * dpr;
      this.canvas.height = this.h * dpr;
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    setTime(t) { this.t = Math.max(0, Math.min(this.duration, t)); this.draw(this.t); }
    setPlaying(p) {
      this.playing = p;
      if (p && !this.raf) { this.last = performance.now(); this.loop(this.last); }
      if (!p && this.raf) { cancelAnimationFrame(this.raf); this.raf = null; this.draw(this.t); }
    }
    loop(now) {
      if (!this.playing) return;
      const dt = Math.max(0, Math.min(0.1, (now - this.last) / 1000));
      this.last = now;
      this.t = Math.max(0, this.t + dt * this.speed);
      if (this.t >= this.duration) { this.t = this.duration; this.playing = false; this.raf = null; }
      this.draw(this.t);
      if (this.playing) this.raf = requestAnimationFrame((n) => this.loop(n));
      if (window.onPlayerTick) window.onPlayerTick(this.t, this.duration);
    }
    draw(t) {
      const { ctx, w, h } = this;
      const [c1, c2] = palette(this.video.id);
      const g = ctx.createLinearGradient(0, 0, w, h);
      g.addColorStop(0, c1); g.addColorStop(1, c2);
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, w, h);

      const motif = this.video.motif || "circles";
      ctx.save();
      if (motif === "waves") {
        for (let k = 0; k < 6; k++) {
          ctx.beginPath();
          const base = h * (0.4 + k * 0.1);
          ctx.moveTo(0, h);
          for (let x = 0; x <= w; x += 12) {
            const y = base + Math.sin(x / 90 + t * 1.3 + k * 0.7) * (26 + k * 5);
            ctx.lineTo(x, y);
          }
          ctx.lineTo(w, h); ctx.closePath();
          ctx.fillStyle = k % 2 ? "rgba(255,255,255,.14)" : "rgba(0,0,0,.12)";
          ctx.fill();
        }
      } else if (motif === "bars") {
        const n = 28, bw = w / n;
        for (let i = 0; i < n; i++) {
          const v = (Math.sin(i * 0.6 + t * 2.4) + Math.cos(i * 0.27 - t * 1.5) + 2) / 4;
          const bh = h * (0.15 + v * 0.6);
          ctx.fillStyle = i % 3 ? "rgba(255,255,255,.22)" : "rgba(0,0,0,.16)";
          ctx.fillRect(i * bw + 3, h - bh, bw - 6, bh);
        }
      } else if (motif === "orbit") {
        const cx = w * 0.72, cy = h * 0.44;
        for (let k = 1; k <= 6; k++) {
          ctx.beginPath(); ctx.arc(cx, cy, k * h * 0.095, 0, Math.PI * 2);
          ctx.strokeStyle = "rgba(255,255,255,.22)"; ctx.lineWidth = k === 3 ? 3 : 1.5; ctx.stroke();
          const a = t * (0.4 + k * 0.13) + k;
          ctx.beginPath();
          ctx.arc(cx + Math.cos(a) * k * h * 0.095, cy + Math.sin(a) * k * h * 0.095, 6 + k, 0, Math.PI * 2);
          ctx.fillStyle = "rgba(255,255,255,.65)"; ctx.fill();
        }
        ctx.beginPath(); ctx.arc(cx, cy, h * 0.12 + Math.sin(t * 2) * 6, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(255,255,255,.28)"; ctx.fill();
      } else if (motif === "grid") {
        ctx.strokeStyle = "rgba(255,255,255,.2)"; ctx.lineWidth = 1.2;
        const off = (t * 42) % 60;
        for (let x = -60; x < w + 60; x += 60) {
          ctx.beginPath(); ctx.moveTo(x + off, 0); ctx.lineTo(x + off + 130, h); ctx.stroke();
        }
        for (let y = off; y < h; y += 60) {
          ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
        }
        ctx.beginPath(); ctx.arc(w * 0.72, h * 0.42, h * 0.24 + Math.sin(t) * 10, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(255,255,255,.2)"; ctx.fill();
      } else {
        for (let k = 0; k < 14; k++) {
          const x = ((k * 137.5 + t * (12 + k * 2)) % (w + 160)) - 80;
          const y = (k * 83.3 + Math.sin(t + k) * 28) % h;
          ctx.beginPath(); ctx.arc(x, y, 16 + (k % 5) * 16, 0, Math.PI * 2);
          ctx.fillStyle = k % 2 ? "rgba(255,255,255,.13)" : "rgba(0,0,0,.1)"; ctx.fill();
        }
      }
      ctx.restore();

      const sh = ctx.createLinearGradient(0, 0, 0, h);
      sh.addColorStop(0.3, "rgba(0,0,0,0)"); sh.addColorStop(1, "rgba(0,0,0,.65)");
      ctx.fillStyle = sh; ctx.fillRect(0, 0, w, h);

      // Кинетические слова из названия
      const idx = Math.abs(Math.floor(t / 5)) % Math.max(1, this.words.length);
      const phase = (t % 5) / 5;
      ctx.save();
      ctx.globalAlpha = Math.min(1, phase * 6, (1 - phase) * 6 + 0.25);
      ctx.font = `900 ${Math.round(Math.min(w * 0.075, 56))}px "Segoe UI",Arial,sans-serif`;
      ctx.fillStyle = "#fff";
      ctx.shadowColor = "rgba(0,0,0,.4)"; ctx.shadowBlur = 18;
      const word = this.words[idx].toUpperCase();
      ctx.fillText(word.slice(0, 18), 32, h * 0.72 + Math.sin(t * 2) * 6);
      ctx.restore();

      ctx.fillStyle = "rgba(0,0,0,.45)";
      ctx.fillRect(18, 18, 96, 28);
      ctx.fillStyle = "#fff"; ctx.font = '700 12px "Segoe UI",Arial,sans-serif';
      ctx.fillText("ДЕМО • HD", 28, 36);

      if (!this.playing) {
        ctx.beginPath(); ctx.arc(w / 2, h / 2, 36, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(0,0,0,.55)"; ctx.fill();
        ctx.beginPath();
        ctx.moveTo(w / 2 - 9, h / 2 - 14); ctx.lineTo(w / 2 + 16, h / 2); ctx.lineTo(w / 2 - 9, h / 2 + 14);
        ctx.closePath(); ctx.fillStyle = "#fff"; ctx.fill();
      }
    }
  }

  return { esc, hash, palette, thumbnail, avatar, fmtViews, fmtTime, fmtDate, money, DemoCanvas };
})();
