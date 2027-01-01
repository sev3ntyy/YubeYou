// YubeYou — состояние, API, маршрутизация, плеер и интерактив
(() => {
  const G = window.G, V = window.Views;
  const esc = G.esc;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const LS_KEY = "yubeyou_local_v1";

  const APP = {
    data: null,
    online: false,
    route: "/",
    category: "Все",
    query: "",
    sort: "relevance",
    commentSort: "top",
    shortsIndex: 0,
    seenAds: new Set(),
    player: null,
    shortsPlayer: null,
    adsPlayedThisSession: 0,
    silentMount: false,
  };
  window.APP = APP;

  function toast(msg) {
    const wrap = $("#toast");
    const el = document.createElement("div");
    el.className = "toast";
    el.textContent = msg;
    wrap.appendChild(el);
    setTimeout(() => { el.style.opacity = "0"; el.style.transition = "opacity .25s"; }, 2600);
    setTimeout(() => el.remove(), 2900);
  }

  function localLoad() {
    try {
      const saved = JSON.parse(localStorage.getItem(LS_KEY) || "null");
      if (saved && saved.videos && saved.state) return saved;
    } catch {}
    return JSON.parse(JSON.stringify(window.SEED));
  }
  function localSave() {
    try { localStorage.setItem(LS_KEY, JSON.stringify(APP.data)); } catch {}
  }

  function localAction(type, p = {}) {
    const d = APP.data, st = d.state, an = d.analytics;
    const out = {};
    switch (type) {
      case "setLikes": {
        const v = d.videos.find((x) => x.id === p.videoId);
        const wasL = st.likedVideos.includes(p.videoId), wasD = st.dislikedVideos.includes(p.videoId);
        st.likedVideos = st.likedVideos.filter((x) => x !== p.videoId);
        st.dislikedVideos = st.dislikedVideos.filter((x) => x !== p.videoId);
        if (v) { v.likes = Math.max(0, v.likes + (p.liked ? 1 : 0) - (wasL ? 1 : 0));
                 v.dislikes = Math.max(0, v.dislikes + (p.disliked ? 1 : 0) - (wasD ? 1 : 0)); }
        if (p.liked) st.likedVideos.push(p.videoId);
        if (p.disliked) st.dislikedVideos.push(p.videoId);
        out.counts = { likes: v ? v.likes : 0, dislikes: v ? v.dislikes : 0 };
        break;
      }
      case "setWatchLater":
        st.watchLater = p.save
          ? [...new Set([...st.watchLater, p.videoId])]
          : st.watchLater.filter((x) => x !== p.videoId);
        break;
      case "addHistory":
        st.history = [p.videoId, ...st.history.filter((x) => x !== p.videoId)].slice(0, 100);
        break;
      case "clearHistory": st.history = []; break;
      case "setSubscribe": {
        const ch = d.channels.find((x) => x.id === p.channelId);
        const has = st.subscriptions.includes(p.channelId);
        if (p.subscribe && !has) { st.subscriptions.push(p.channelId); if (ch) ch.subscribers++; }
        if (!p.subscribe && has) { st.subscriptions = st.subscriptions.filter((x) => x !== p.channelId);
                                   if (ch) ch.subscribers = Math.max(0, ch.subscribers - 1); }
        break;
      }
      case "addComment": {
        const cm = { id: "cm_" + Math.random().toString(36).slice(2, 10), videoId: p.videoId,
          author: d.user ? d.user.username : "Вы", color: "#a855f7", text: String(p.text || "").trim(),
          likes: 0, createdAt: "только что", parentId: p.parentId || null };
        d.comments.push(cm);
        out.comment = cm;
        break;
      }
      case "likeComment": {
        const cm = d.comments.find((x) => x.id === p.commentId);
        const has = st.commentLikes.includes(p.commentId);
        if (has) { st.commentLikes = st.commentLikes.filter((x) => x !== p.commentId); if (cm) cm.likes--; }
        else { st.commentLikes.push(p.commentId); if (cm) cm.likes++; }
        break;
      }
      case "addVideo": {
        const v = p.video;
        const ch = st.myChannel;
        if (!d.channels.find((x) => x.id === ch.id)) d.channels.push({ ...ch });
        const created = { id: v.id || "u_" + Math.random().toString(36).slice(2, 9),
          title: v.title, channelId: ch.id, description: v.description || "", category: v.category || "Другое",
          tags: v.tags || [], views: 0, likes: 0, dislikes: 0, duration: v.duration || 0,
          createdAt: new Date().toISOString(), palette: v.palette || ["#a855f7", "#d946ef"],
          motif: v.motif || "grid", badge: "НОВОЕ", isShort: !!v.isShort, monetized: true,
          adSlots: ["preroll", "midroll", "postroll"], videoUrl: v.videoUrl || null, owner: "local" };
        d.videos.push(created);
        out.video = created;
        break;
      }
      case "deleteVideo":
        d.videos = d.videos.filter((v) => v.id !== p.videoId);
        d.comments = d.comments.filter((c) => c.videoId !== p.videoId);
        break;
      case "recordView": {
        const v = d.videos.find((x) => x.id === p.videoId);
        if (v) { v.views++; an.watchMinutes += v.duration / 60;
                 an.events.push({ type: "view", videoId: p.videoId, ts: new Date().toISOString() }); }
        break;
      }
      case "recordAd":
        an.impressions++;
        an.adRevenue += Number(p.revenue || 0);
        an.events.push({ type: "ad", videoId: p.videoId, revenue: Number(p.revenue || 0),
                         slot: p.slot || "preroll", ts: new Date().toISOString() });
        out.adRevenue = an.adRevenue;
        break;
      case "setSettings": Object.assign(st.settings, p.settings || {}); break;
      case "updateChannel": Object.assign(st.myChannel, p.channel || {}); break;
      case "register": {
        const user = { id: "u_" + Math.random().toString(36).slice(2, 9), username: p.username, channelId: "c_me" };
        d.user = user;
        st.myChannel.name = p.username; st.myChannel.handle = "@" + p.username.toLowerCase();
        break;
      }
      case "login": d.user = { id: "u_demo", username: p.username, channelId: "c_me" }; break;
      case "logout": d.user = null; break;
      case "resetSeed": APP.data = localLoad(); break;
    }
    localSave();
    return out;
  }

  async function act(type, payload = {}) {
    if (!APP.online) return localAction(type, payload);
    try {
      const r = await fetch("/api/action", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ type, payload }),
      });
      const j = await r.json();
      if (!j.ok) throw new Error(j.error || "Ошибка запроса");
      return j;
    } catch (e) {
      toast("Ошибка: " + e.message);
      throw e;
    }
  }

  async function boot() {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 2000);
      const r = await fetch("/api/bootstrap", { signal: ctrl.signal });
      clearTimeout(timer);
      if (!r.ok) throw new Error("bad");
      APP.data = await r.json();
      APP.online = true;
    } catch {
      APP.data = localLoad();
      APP.online = false;
      localSave();
    }
    applyTheme();
    renderChrome();
    route();
    if (!APP.online) setTimeout(() => toast("Офлайн-режим: данные сохраняются в браузере"), 700);
  }

  function applyTheme() {
    const theme = APP.data.state.settings.theme || "dark";
    document.documentElement.dataset.theme = theme;
    $("#themeBtn").innerHTML = V.icon(theme === "dark" ? "sun" : "moon");
  }

  function renderChrome() {
    const st = APP.data.state;
    $("#accountBtn").innerHTML = `<img src="${G.avatar(APP.data.user ? APP.data.user.username : "Вы", "#a855f7")}" alt="Аккаунт">`;
    $("#sideEarnings").textContent = "Доход: " + G.money(APP.data.analytics.adRevenue);
    const subs = APP.data.channels.filter((c) => st.subscriptions.includes(c.id));
    $("#sideSubs").innerHTML = `<div class="side-title">Подписки</div>` + subs.map((c) =>
      `<a href="#/channel/${c.id}" class="side-sub">${V.chAvatar(c, "")}<span class="side-sub-name">${esc(c.name)}</span><i class="live-dot"></i></a>`
    ).join("");
    $$(".side-item").forEach((a) => a.classList.toggle("active", a.dataset.route === APP.route));
  }

  function parseHash() {
    const raw = location.hash.replace(/^#/, "") || "/";
    const [path, qs] = raw.split("?");
    const params = new URLSearchParams(qs || "");
    return { path, params };
  }

  function route() {
    const { path, params } = parseHash();
    closePopover();
    closeModal();
    destroyPlayers();
    $("#sidebar").classList.remove("mobile-open");
    $("#sidebarScrim").classList.remove("show");
    window.scrollTo(0, 0);

    if (path.startsWith("/watch/")) APP.route = "/watch";
    else if (path.startsWith("/channel/")) APP.route = "/channel";
    else if (path.startsWith("/shorts")) APP.route = "/shorts";
    else if (path.startsWith("/search")) APP.route = "/search";
    else APP.route = path;

    if (APP.route === "/search") APP.query = params.get("q") || "";
    if (APP.route === "/shorts") {
      const id = path.split("/")[2];
      $("#view").innerHTML = V.shorts(id);
      mountShortsPlayer();
    } else if (APP.route === "/watch") {
      const id = path.split("/")[2];
      $("#view").innerHTML = V.watch(id);
      mountWatchPlayer(id);
    } else if (APP.route === "/") $("#view").innerHTML = V.home();
    else if (APP.route === "/search") $("#view").innerHTML = V.search(APP.query);
    else if (APP.route === "/subscriptions") $("#view").innerHTML = V.subscriptions();
    else if (APP.route === "/history") $("#view").innerHTML =
      V.listPage("История просмотра", "history", APP.data.state.history, "Здесь появятся видео, которые вы смотрели.");
    else if (APP.route === "/liked") $("#view").innerHTML =
      V.listPage("Понравившиеся видео", "like", APP.data.state.likedVideos, "Ставьте лайки видео, чтобы сохранить их здесь.");
    else if (APP.route === "/watch-later") $("#view").innerHTML =
      V.listPage("Смотреть позже", "clock", APP.data.state.watchLater, "Нажмите «Позже» под видео, чтобы добавить его в список.");
    else if (APP.route === "/studio") $("#view").innerHTML = V.studio();
    else if (APP.route === "/my-videos") {
      const mine = APP.data.videos.filter((v) => v.owner || v.channelId === APP.data.state.myChannel.id);
      $("#view").innerHTML = `<div class="section-head"><h1>Мои видео</h1>
        <button class="btn btn-primary btn-sm" data-action="open-upload">${V.icon("plus")} Загрузить</button></div>
        ${mine.length ? `<div class="grid">${mine.map((v) => V.card(v)).join("")}</div>` :
          V.empty("upload", "Ваш канал ждёт первое видео", "Загрузите файл со своего компьютера — он сразу станет доступен в каталоге.",
            `<button class="btn btn-primary" data-action="open-upload">${V.icon("upload")} Загрузить видео</button>`)}`;
    } else if (APP.route === "/channel") $("#view").innerHTML = V.channel(path.split("/")[2]);
    else if (APP.route === "/about") $("#view").innerHTML = aboutPage();
    else $("#view").innerHTML = V.home();

    const q = $("#searchInput");
    q.value = APP.route === "/search" ? APP.query : "";
    $("#searchClear").classList.toggle("show", !!q.value);
    renderChrome();
  }

  function rerender(keepPlayer = false) {
    const snap = keepPlayer && APP.player ? { t: APP.player.t, playing: APP.player.playing } : null;
    const curShort = APP.route === "/shorts" && APP.shortsPlayer ? APP.shortsPlayer.t : null;
    if (snap) APP.seenAds.add(APP.player.video.id);
    APP.silentMount = true;
    route();
    APP.silentMount = false;
    if (snap && APP.player) {
      APP.seenAds.add(APP.player.video.id);
      APP.player.setTime(snap.t);
      if (snap.playing) APP.player.start();
    }
    if (curShort !== null && APP.shortsPlayer) APP.shortsPlayer.setTime(curShort);
  }

  function destroyPlayers() {
    if (APP.player && APP.player.destroy) APP.player.destroy();
    APP.player = null;
    if (APP.shortsPlayer && APP.shortsPlayer.destroy) APP.shortsPlayer.destroy();
    APP.shortsPlayer = null;
    window.onPlayerTick = null;
  }

  /* ============ Плеер просмотра ============ */
  function mountWatchPlayer(videoId) {
    const v = APP.data.videos.find((x) => x.id === videoId);
    const box = $("#playerBox");
    if (!v || !box) return;
    const real = !!v.videoUrl;
    box.innerHTML = `<div class="player-stage paused" id="playerStage">
      ${real ? `<video id="realVideo" src="${esc(v.videoUrl)}" playsinline preload="metadata"></video>`
             : `<canvas id="demoCanvas"></canvas>`}
      <div class="player-center-play">${V.icon("play")}</div>
      <div class="controls" id="playerControls">
        <div class="progress-wrap" id="progressWrap">
          <div class="progress-tip" id="progressTip">0:00</div>
          <div class="progress-track"><div class="progress-buffered" id="progressBuf" style="width:0%"></div><div class="progress-fill" id="progressFill"></div></div>
        </div>
        <div class="controls-row">
          <button class="ctrl-btn" data-action="play-toggle" id="playBtn" title="Воспроизвести">${V.icon("play")}</button>
          <button class="ctrl-btn" data-action="mute" id="muteBtn" title="Звук">${V.icon("volume")}</button>
          <span class="ctrl-time" id="timeLabel">0:00 / ${G.fmtTime(v.duration)}</span>
          <span class="ctrl-spacer"></span>
          <select class="ctrl-select" id="speedSel" title="Скорость">
            <option value="0.5">0.5x</option><option value="1" selected>1x</option>
            <option value="1.25">1.25x</option><option value="1.5">1.5x</option><option value="2">2x</option>
          </select>
          <span class="badge" style="background:rgba(255,255,255,.15);color:#fff">${real ? "HD" : "ДЕМО"}</span>
          <button class="ctrl-btn" data-action="theatre" title="Широкий экран">${V.icon("full")}</button>
          <button class="ctrl-btn" data-action="fullscreen" title="Во весь экран">${V.icon("full")}</button>
        </div>
      </div>
    </div>`;

    const stage = $("#playerStage"), fill = $("#progressFill"), label = $("#timeLabel");
    const playBtn = $("#playBtn"), muteBtn = $("#muteBtn"), wrap = $("#progressWrap"), tip = $("#progressTip");
    const P = {
      video: v, real, el: real ? $("#realVideo") : $("#demoCanvas"),
      demo: null, t: 0, duration: v.duration || 600, playing: false, muted: false,
      speed: 1, adActive: false, adTimer: null, destroyed: false,
      play() { this.start(); },
      setTime(t) {
        this.t = Math.max(0, Math.min(this.duration, t));
        if (this.real) this.el.currentTime = this.t; else this.demo.setTime(this.t);
        update();
      },
      destroy() { this.pause(); if (this.adTimer) clearInterval(this.adTimer); },
      pause() {
        this.playing = false;
        if (this.real) this.el.pause(); else this.demo.setPlaying(false);
        stage.classList.add("paused"); playBtn.innerHTML = V.icon("play");
      },
      start() {
        if (this.adActive) return;
        if (!APP.seenAds.has(v.id) && APP.data.state.settings.ads && v.monetized) {
          this.showAd(); return;
        }
        this.playing = true;
        stage.classList.remove("paused");
        playBtn.innerHTML = V.icon("pause");
        if (this.real) { this.el.play().catch(() => {}); } else this.demo.setPlaying(true);
      },
      showAd() {
        this.adActive = true;
        const revenue = (APP.data.state.settings.rpm / 1000) * (0.8 + Math.random() * 0.9);
        APP.seenAds.add(v.id);
        let left = 6;
        const overlay = document.createElement("div");
        overlay.className = "ad-overlay";
        overlay.innerHTML = `<div class="ad-stage"><div class="ad-copy">
            <div class="ad-kicker">SPONSORED</div>
            <div class="ad-headline">Твой канал.<br>Твой доход.</div>
            <div class="ad-sub">Реклама в плеере YubeYou — пример монетизации</div>
          </div></div>
          <div class="ad-bar"><span class="ad-label">Реклама</span><span id="adTime">0:0${left}</span>
            <div class="ad-progress"><i id="adFill" style="width:0%"></i></div>
            <button class="ad-skip" id="adSkip" disabled>Пропустить через 3</button></div>`;
        stage.appendChild(overlay);
        const finish = async () => {
          if (this.destroyed) return;
          clearInterval(this.adTimer);
          this.adActive = false;
          overlay.remove();
          APP.adsPlayedThisSession++;
          try { await act("recordAd", { videoId: v.id, revenue, slot: "preroll" }); } catch {}
          APP.data.analytics.impressions++;
          APP.data.analytics.adRevenue += revenue;
          toast(`+${G.money(revenue)} в студию за показ рекламы`);
          renderChrome();
          this.start();
        };
        overlay.querySelector("#adSkip").onclick = () => { if (left <= 3) finish(); };
        this.adTimer = setInterval(() => {
          left--;
          const t = $("#adTime"), f = $("#adFill"), s = $("#adSkip");
          if (t) t.textContent = "0:0" + Math.max(0, left);
          if (f) f.style.width = ((6 - left) / 6 * 100) + "%";
          if (s && left <= 3) { s.disabled = false; s.textContent = "Пропустить рекламу"; }
          if (left <= 0) finish();
        }, 1000);
      },
    };

    function update() {
      if (P.destroyed) return;
      const dur = P.duration || 1;
      const pct = Math.min(100, (P.t / dur) * 100);
      fill.style.width = pct + "%";
      label.textContent = `${G.fmtTime(P.t)} / ${G.fmtTime(dur)}`;
    }
    let endedHandled = false;
    window.onPlayerTick = (t) => {
      P.t = t; update();
      if (!endedHandled && !P.adActive && P.duration > 2 && t >= P.duration - 0.05) {
        endedHandled = true; nextVideo();
      }
    };

    if (real) {
      const el = P.el;
      el.addEventListener("loadedmetadata", () => { P.duration = el.duration || v.duration || 0; update(); });
      el.addEventListener("timeupdate", () => { P.t = el.currentTime; update(); });
      el.addEventListener("ended", () => nextVideo());
      el.addEventListener("play", () => { P.playing = true; stage.classList.remove("paused"); playBtn.innerHTML = V.icon("pause"); });
      el.addEventListener("pause", () => { P.playing = false; stage.classList.add("paused"); playBtn.innerHTML = V.icon("play"); });
    } else {
      P.demo = new G.DemoCanvas(P.el, v);
      P.demo.setPlaying(false);
    }

    wrap.addEventListener("mousemove", (e) => {
      const r = wrap.getBoundingClientRect(), frac = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
      tip.style.display = "block"; tip.style.left = (frac * 100) + "%"; tip.textContent = G.fmtTime(frac * P.duration);
    });
    wrap.addEventListener("mouseleave", () => tip.style.display = "none");
    wrap.addEventListener("click", (e) => {
      const r = wrap.getBoundingClientRect(), frac = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
      P.setTime(frac * P.duration);
    });
    $("#speedSel").addEventListener("change", (e) => {
      P.speed = Number(e.target.value);
      if (P.real) P.el.playbackRate = P.speed; else P.demo.speed = P.speed;
    });
    stage.addEventListener("click", (e) => {
      if (e.target.closest(".controls") || e.target.closest(".ad-overlay")) return;
      if (P.adActive) return;
      P.playing ? P.pause() : P.start();
    });
    playBtn.addEventListener("click", (e) => { e.stopPropagation(); P.playing ? P.pause() : P.start(); });
    muteBtn.addEventListener("click", (e) => {
      e.stopPropagation(); P.muted = !P.muted;
      if (P.real) P.el.muted = P.muted;
      muteBtn.innerHTML = V.icon(P.muted ? "mute" : "volume");
      if (!P.real) toast("Демо-видео без звука; загрузите свой файл для звука");
    });

    APP.player = P;
    if (!APP.silentMount) {
      act("addHistory", { videoId: v.id }).catch(() => {});
      act("recordView", { videoId: v.id }).catch(() => {});
    }
    P.start();
  }

  function nextVideo() {
    const id = APP.player && APP.player.video.id;
    if (!APP.data.state.settings.autoplay) return;
    const list = APP.data.videos.filter((v) => !v.isShort);
    const i = list.findIndex((v) => v.id === id);
    if (i >= 0 && list[i + 1]) location.hash = "#/watch/" + list[i + 1].id;
  }

  /* ============ Плеер шортсов ============ */
  function mountShortsPlayer() {
    const stage = $("#shortStage"), bar = $("#shortProgress");
    if (!stage) return;
    const v = APP.data.videos.find((x) => x.id === stage.dataset.video);
    if (!v) return;
    const real = !!v.videoUrl;
    stage.insertAdjacentHTML("afterbegin",
      real ? `<video id="shortVideo" src="${esc(v.videoUrl)}" playsinline loop></video>` : `<canvas id="shortCanvas"></canvas>`);
    const el = real ? $("#shortVideo") : $("#shortCanvas");
    const P = {
      video: v, real, el, demo: null, t: 0, duration: v.duration || 30, playing: true,
      setTime(t) { this.t = t; if (this.real) this.el.currentTime = t; else this.demo.setTime(t); },
      destroy() { if (this.demo) this.demo.setPlaying(false); if (this.real) this.el.pause(); },
      play() { this.playing = true; if (this.real) this.el.play().catch(() => {}); else this.demo.setPlaying(true); },
      pause() { this.playing = false; if (this.real) this.el.pause(); else this.demo.setPlaying(false); },
    };
    window.onPlayerTick = (t) => { P.t = t; if (bar) bar.style.width = Math.min(100, t / P.duration * 100) + "%"; };
    if (real) {
      el.addEventListener("timeupdate", () => { P.t = el.currentTime; if (bar) bar.style.width = (el.currentTime / (el.duration || P.duration) * 100) + "%"; });
      el.muted = false; el.play().catch(() => {});
    } else {
      P.demo = new G.DemoCanvas(el, v);
      P.demo.setPlaying(true);
    }
    stage.addEventListener("click", (e) => {
      if (e.target.closest("button, a")) return;
      P.playing ? P.pause() : P.play();
    });
    APP.shortsPlayer = P;
    if (!APP.silentMount) {
      act("addHistory", { videoId: v.id }).catch(() => {});
      act("recordView", { videoId: v.id }).catch(() => {});
    }
  }

  function goShort(delta) {
    const shorts = APP.data.videos.filter((v) => v.isShort);
    if (!shorts.length) return;
    let i = shorts.findIndex((v) => v.id === (APP.shortsPlayer && APP.shortsPlayer.video.id));
    if (i < 0) i = APP.shortsIndex;
    i = (i + delta + shorts.length) % shorts.length;
    APP.shortsIndex = i;
    location.hash = "#/shorts/" + shorts[i].id;
  }

  /* ============ Поповеры и модалки ============ */
  function closePopover() { $("#popover").classList.add("hidden"); }
  function showPopover(anchor, html) {
    const p = $("#popover");
    p.innerHTML = html;
    p.classList.remove("hidden");
    const r = anchor.getBoundingClientRect();
    const pw = p.offsetWidth, ph = p.offsetHeight;
    p.style.left = Math.max(8, Math.min(window.innerWidth - pw - 8, r.right - pw)) + "px";
    p.style.top = Math.max(8, Math.min(window.innerHeight - ph - 8, r.bottom + 6)) + "px";
  }

  function openModal(html) {
    const o = $("#overlay");
    o.innerHTML = `<div class="modal">${html}</div>`;
    o.classList.remove("hidden");
  }
  function closeModal() { $("#overlay").classList.add("hidden"); $("#overlay").innerHTML = ""; }

  function openUpload() {
    let file = null, url = null, duration = 0, palette = ["#a855f7", "#d946ef"];
    openModal(`<div class="modal-head"><h2>Загрузить видео</h2>
        <button class="icon-btn" data-action="close-modal">${V.icon("close")}</button></div>
      <form id="uploadForm">
        <div class="dropzone" id="dropzone">
          ${V.icon("upload")}<b>Перетащите видео сюда или нажмите</b>
          <small>MP4, WebM, MOV · до 200 МБ · можно пропустить и создать демо-видео</small>
          <input type="file" id="fileInput" accept="video/*" hidden>
        </div>
        <div id="uploadPreview"></div>
        <div class="field"><label>Название *</label><input name="title" placeholder="Например: Мой первый ролик на YubeYou" required maxlength="120"></div>
        <div class="field"><label>Описание</label><textarea name="description" placeholder="Расскажите о видео, добавьте таймкоды…"></textarea></div>
        <div class="field-row">
          <div class="field"><label>Категория</label><select name="category">
            ${["Технологии", "Игры", "Музыка", "Кулинария", "Путешествия", "Образование", "Авто", "Другое"]
              .map((c) => `<option>${c}</option>`).join("")}</select></div>
          <div class="field"><label>Формат</label><select name="format">
            <option value="long">Обычное видео</option><option value="short">Шортс (вертикальное)</option></select></div>
        </div>
        <div class="modal-actions">
          <button type="button" class="btn" data-action="close-modal">Отмена</button>
          <button type="submit" class="btn btn-primary">${V.icon("upload")} Опубликовать</button>
        </div>
      </form>`);

    const dz = $("#dropzone"), fi = $("#fileInput");
    dz.onclick = () => fi.click();
    dz.ondragover = (e) => { e.preventDefault(); dz.classList.add("drag"); };
    dz.ondragleave = () => dz.classList.remove("drag");
    dz.ondrop = (e) => { e.preventDefault(); dz.classList.remove("drag"); if (e.dataTransfer.files[0]) pick(e.dataTransfer.files[0]); };
    fi.onchange = () => { if (fi.files[0]) pick(fi.files[0]); };

    async function pick(f) {
      file = f;
      url = URL.createObjectURL(f);
      $("#uploadPreview").innerHTML = `<div class="upload-preview">
        <video id="preVideo" src="${url}" muted playsinline controls></video>
        <div><b>${esc(f.name)}</b><div class="section-sub">${(f.size / 1048576).toFixed(1)} МБ</div></div></div>`;
      const pv = $("#preVideo");
      pv.addEventListener("loadedmetadata", () => {
        duration = Math.round(pv.duration || 0);
        try {
          pv.currentTime = Math.min(1, duration / 3);
          pv.onseeked = () => {
            const c = document.createElement("canvas"); c.width = 32; c.height = 32;
            c.getContext("2d").drawImage(pv, 0, 0, 32, 32);
            const px = c.getContext("2d").getImageData(0, 0, 32, 32).data;
            const hex = (r, g, b) => "#" + [r, g, b].map((x) => x.toString(16).padStart(2, "0")).join("");
            palette = [hex(px[0], px[1], px[2]), hex(px[300], px[301], px[302])];
          };
        } catch {}
      });
    }

    $("#uploadForm").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const btn = e.target.querySelector('button[type="submit"]');
      btn.disabled = true; btn.textContent = "Публикуем…";
      let finalUrl = null;
      if (file) {
        if (APP.online) {
          try {
            const body = new FormData(); body.append("file", file);
            const r = await fetch("/api/upload", { method: "POST", body });
            const j = await r.json();
            if (!j.ok) throw new Error(j.error || "Не удалось загрузить файл");
            finalUrl = j.url;
          } catch (err) { toast(err.message); btn.disabled = false; btn.textContent = "Опубликовать"; return; }
        } else {
          finalUrl = url; // objectURL живёт до перезагрузки страницы
        }
      }
      const vid = "u_" + Math.random().toString(36).slice(2, 10);
      const v = {
        id: vid, title: String(fd.get("title")).trim(), description: String(fd.get("description") || ""),
        category: fd.get("category"), duration: duration || 180, palette,
        motif: ["grid", "waves", "orbit", "bars", "circles"][G.hash(vid) % 5],
        videoUrl: finalUrl, tags: [fd.get("category"), "свой канал"],
        isShort: fd.get("format") === "short",
      };
      const res = await act("addVideo", { video: v });
      APP.data.videos.push(res.video || v);
      closeModal();
      toast("Видео опубликовано! Можно запускать рекламу в студии.");
      location.hash = fd.get("format") === "short" ? "#/shorts/" + vid : "#/watch/" + vid;
    };
  }

  function openAccount() {
    const u = APP.data.user;
    if (u) {
      openModal(`<div class="modal-head"><h2>Аккаунт</h2><button class="icon-btn" data-action="close-modal">${V.icon("close")}</button></div>
        <div style="display:flex;align-items:center;gap:14px;margin-bottom:18px">
          <img class="avatar" style="width:56px;height:56px" src="${G.avatar(u.username, "#a855f7")}">
          <div><b style="font-size:17px">${esc(u.username)}</b><div class="section-sub">${esc(APP.data.state.myChannel.handle)}</div></div>
        </div>
        <div class="modal-actions"><button class="btn" data-action="logout">${V.icon("logout")} Выйти</button>
          <button class="btn btn-primary" data-action="close-modal">Готово</button></div>`);
      return;
    }
    openModal(`<div class="modal-head"><h2>Войти в YubeYou</h2><button class="icon-btn" data-action="close-modal">${V.icon("close")}</button></div>
      <div style="display:flex;gap:8px;margin-bottom:16px">
        <button class="btn btn-primary" data-action="auth-tab" data-tab="login">Вход</button>
        <button class="btn" data-action="auth-tab" data-tab="register">Регистрация</button>
      </div>
      <form id="authForm" data-mode="login">
        <div class="field"><label>Логин</label><input name="username" required minlength="3" maxlength="24" placeholder="Ваш логин"></div>
        <div class="field"><label>Пароль</label><input name="password" type="password" required minlength="4" placeholder="Не менее 4 символов"></div>
        <div class="modal-actions"><button type="submit" class="btn btn-primary">Войти</button></div>
      </form>
      <p class="section-sub" style="margin:12px 0 0">Можно не регистрироваться: гостевой режим уже сохраняет подписки, лайки и доход.</p>`);
  }

  function openComments(videoId) {
    openModal(`<div class="modal-head"><h2>Комментарии</h2><button class="icon-btn" data-action="close-modal">${V.icon("close")}</button></div>
      <form class="comment-compose" id="commentForm" data-video="${videoId}">
        <input name="text" placeholder="Написать комментарий…" required>
        <button class="btn btn-primary btn-sm" type="submit">Отправить</button>
      </form>
      <div class="comment-list" id="modalComments">${V.commentListHtml(videoId)}</div>`);
  }

  function aboutPage() {
    return `<div class="panel" style="max-width:760px">
      <h1 style="margin-top:0">О проекте YubeYou</h1>
      <p>Рабочий прототип видеохостинга в фиолетовом градиенте: каталог, поиск, плеер с рекламой, шортсы,
        загрузка своих файлов, комментарии, подписки и студия создателя с аналитикой дохода.</p>
      <h3>Как это работает</h3>
      <p>При запуске через <code>py server.py</code> данные хранятся в SQLite (<code>data/yubeyou.db</code>), а загруженные
        видео — в папке <code>uploads/</code>. Если открыть <code>index.html</code> напрямую, приложение работает
        офлайн и сохраняет состояние в браузере.</p>
      <h3>Про деньги</h3>
      <p>Рекламный доход в студии — симуляция для отработки механик монетизации. Для реального заработка
        понадобятся: хостинг и CDN, транскодирование (HLS/DASH), модерация, платежи, вертикально интегрированная
        рекламная сеть и соблюдение авторских прав и товарных знаков. Этот проект — прототип продукта, а не
        готовая коммерческая платформа.</p>
      <button class="btn btn-primary" data-action="open-upload">${V.icon("upload")} Загрузить своё видео</button>
    </div>`;
  }

  /* ============ Действия ============ */
  async function handle(el, e) {
    const actName = el.dataset.action, id = el.dataset.id;
    switch (actName) {
      case "close-modal": closeModal(); break;
      case "go": location.hash = "#" + el.dataset.route; break;
      case "chip": APP.category = el.dataset.cat; rerender(); break;
      case "like": {
        const st = APP.data.state;
        const liked = !st.likedVideos.includes(id);
        act("setLikes", { videoId: id, liked, disliked: false }).then((r) => {
          st.likedVideos = st.likedVideos.filter((x) => x !== id);
          st.dislikedVideos = st.dislikedVideos.filter((x) => x !== id);
          if (liked) st.likedVideos.push(id);
          $$(`[data-action="like"][data-id="${id}"]`).forEach((b) => b.classList.toggle("active", liked));
          $$(`[data-action="dislike"][data-id="${id}"]`).forEach((b) => b.classList.remove("active"));
          if (r && r.counts) {
            const v = APP.data.videos.find((x) => x.id === id);
            if (v) { v.likes = r.counts.likes; v.dislikes = r.counts.dislikes; }
            const lb = $(`[data-action="like"][data-id="${id}"]`);
            if (lb) lb.innerHTML = V.icon("up") + " " + G.fmtViews(r.counts.likes);
          }
          renderChrome();
        }).catch(() => {});
        break;
      }
      case "dislike": {
        const st = APP.data.state;
        const disliked = !st.dislikedVideos.includes(id);
        act("setLikes", { videoId: id, liked: false, disliked }).then(() => {
          st.likedVideos = st.likedVideos.filter((x) => x !== id);
          st.dislikedVideos = st.dislikedVideos.filter((x) => x !== id);
          if (disliked) st.dislikedVideos.push(id);
          $$(`[data-action="dislike"][data-id="${id}"]`).forEach((b) => b.classList.toggle("active", disliked));
          $$(`[data-action="like"][data-id="${id}"]`).forEach((b) => b.classList.remove("active"));
        }).catch(() => {});
        break;
      }
      case "subscribe": {
        const subs = APP.data.state.subscriptions;
        const sub = !subs.includes(id);
        await act("setSubscribe", { channelId: id, subscribe: sub });
        if (sub) { if (!subs.includes(id)) subs.push(id); } else {
          APP.data.state.subscriptions = subs.filter((x) => x !== id);
        }
        toast(sub ? "Подписка оформлена" : "Подписка отменена");
        rerender(true);
        break;
      }
      case "watch-later": {
        const wl = APP.data.state.watchLater;
        const save = !wl.includes(id);
        await act("setWatchLater", { videoId: id, save });
        if (save) wl.push(id); else APP.data.state.watchLater = wl.filter((x) => x !== id);
        toast(save ? "Добавлено в «Смотреть позже»" : "Удалено из списка");
        rerender(true);
        break;
      }
      case "share": {
        const url = location.origin + location.pathname + "#/watch/" + id;
        try { await navigator.clipboard.writeText(url); toast("Ссылка скопирована"); }
        catch { toast(url); }
        break;
      }
      case "desc-toggle": $("#descBox").classList.toggle("collapsed"); break;
      case "comment-sort": APP.commentSort = el.dataset.sort; rerender(true); break;
      case "comment-like": {
        await act("likeComment", { commentId: id });
        const l = APP.data.state.commentLikes;
        if (l.includes(id)) l.splice(l.indexOf(id), 1); else l.push(id);
        const c = APP.data.comments.find((x) => x.id === id);
        if (c) c.likes += l.includes(id) ? 1 : -1;
        rerender(true);
        break;
      }
      case "reply": {
        const c = APP.data.comments.find((x) => x.id === id);
        const inp = $("#commentForm input");
        if (inp && c) { inp.value = `@${c.author}, `; inp.focus(); }
        break;
      }
      case "comment-jump": {
        const c = APP.data.comments.filter((x) => x.videoId === id);
        openModal(`<div class="modal-head"><h2>Комментарии (${c.length})</h2>
          <button class="icon-btn" data-action="close-modal">${V.icon("close")}</button></div>
          <div class="comment-list">${c.map(V.commentHtml).join("") || "Пока нет комментариев"}</div>`);
        break;
      }
      case "card-menu": {
        e.stopPropagation();
        const v = APP.data.videos.find((x) => x.id === id);
        if (!v) break;
        const saved = APP.data.state.watchLater.includes(id);
        showPopover(el, `<div class="pop-item" data-action="menu-later" data-id="${id}">${V.icon("clock")} ${saved ? "Убрать из «Позже»" : "Смотреть позже"}</div>
          <div class="pop-item" data-action="menu-share" data-id="${id}">${V.icon("share")} Поделиться</div>
          <div class="pop-item" data-action="menu-hide">${V.icon("close")} Не интересует</div>
          <div class="pop-sep"></div>
          <div class="pop-item" data-action="menu-channel" data-id="${v.channelId}">${V.icon("user")} Перейти на канал</div>`);
        break;
      }
      case "menu-later": {
        const wl = APP.data.state.watchLater, save = !wl.includes(id);
        await act("setWatchLater", { videoId: id, save });
        if (save) wl.push(id); else APP.data.state.watchLater = wl.filter((x) => x !== id);
        toast(save ? "Сохранено" : "Убрано из списка");
        closePopover(); rerender();
        break;
      }
      case "menu-share": closePopover();
        try { await navigator.clipboard.writeText(location.origin + location.pathname + "#/watch/" + id); toast("Ссылка скопирована"); }
        catch { toast("Ссылка скопирована"); }
        break;
      case "menu-hide": closePopover(); toast("Учтено: будем реже показывать похожее"); break;
      case "menu-channel": closePopover(); location.hash = "#/channel/" + id; break;
      case "play-toggle": break; // обрабатывается напрямую в плеере
      case "theatre": {
        const wl = $("#watchLayout"), stg = $("#playerStage");
        wl.classList.toggle("theatre"); stg.classList.toggle("theatre");
        if (APP.player && APP.player.demo) setTimeout(() => APP.player.demo.resize(), 200);
        break;
      }
      case "fullscreen": {
        const stg = $("#playerStage");
        if (document.fullscreenElement) document.exitFullscreen();
        else if (stg.requestFullscreen) stg.requestFullscreen();
        if (APP.player && APP.player.demo) setTimeout(() => APP.player.demo.resize(), 200);
        break;
      }
      case "mute": break;
      case "short-prev": goShort(-1); break;
      case "short-next": goShort(1); break;
      case "toggle-setting": {
        const key = el.dataset.key, cur = APP.data.state.settings[key];
        await act("setSettings", { [key]: !cur });
        APP.data.state.settings[key] = !cur;
        el.classList.toggle("on", !cur);
        break;
      }
      case "toggle-theme": {
        const cur = APP.data.state.settings.theme, next = cur === "dark" ? "light" : "dark";
        await act("setSettings", { theme: next });
        APP.data.state.settings.theme = next;
        applyTheme(); el.classList.toggle("on", next === "dark");
        break;
      }
      case "clear-list": {
        const list = el.dataset.list;
        if (list === "history") { await act("clearHistory"); APP.data.state.history = []; }
        else { await act("setWatchLater", { videoId: "", save: false }); APP.data.state.watchLater = []; }
        toast("Список очищен"); rerender();
        break;
      }
      case "delete-video": {
        if (!confirm("Удалить это видео?")) break;
        await act("deleteVideo", { videoId: id });
        APP.data.videos = APP.data.videos.filter((v) => v.id !== id);
        toast("Видео удалено"); location.hash = "#/my-videos";
        break;
      }
      case "open-upload": openUpload(); break;
      case "account": openAccount(); break;
      case "logout": await act("logout"); APP.data.user = null; closeModal(); renderChrome(); toast("Вы вышли"); break;
      case "auth-tab": {
        const mode = el.dataset.tab;
        $$('[data-action="auth-tab"]').forEach((b) => b.classList.toggle("btn-primary", b.dataset.tab === mode));
        const f = $("#authForm"); f.dataset.mode = mode;
        f.querySelector('button[type="submit"]').textContent = mode === "login" ? "Войти" : "Зарегистрироваться";
        break;
      }
      case "export-csv": {
        const rows = [["Дата", "Тип", "Видео", "Сумма, ₽"]];
        (APP.data.analytics.events || []).forEach((e) => rows.push([
          new Date(e.ts).toLocaleString("ru-RU"), e.type === "ad" ? "Реклама" : "Просмотр",
          e.videoId || "", e.revenue || 0,
        ]));
        const csv = "\ufeff" + rows.map((r) => r.map((x) => `"${String(x).replace(/"/g, '""')}"`).join(";")).join("\n");
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
        a.download = "yubeyou-analytics.csv"; a.click();
        toast("CSV выгружен");
        break;
      }
      case "notifications": {
        const events = (APP.data.analytics.events || []).filter((x) => x.type === "ad").slice(-5).reverse();
        showPopover(el, `<div class="pop-title">Уведомления</div>
          ${events.length ? events.map((e) => `<div class="pop-item">${V.icon("dollar")} +${G.money(e.revenue)} за рекламу</div>`).join("")
            : `<div class="pop-item">${V.icon("sparkle")} Добро пожаловать в YubeYou!</div>
               <div class="pop-item">${V.icon("ad")} Включите рекламу в студии</div>`}
          <div class="pop-sep"></div><div class="pop-item" data-action="go" data-route="/studio">${V.icon("studio")} Открыть студию</div>`);
        break;
      }
      case "reset-demo": await act("resetSeed"); location.reload(); break;
    }
  }

  /* ============ Глобальные обработчики ============ */
  document.addEventListener("click", (e) => {
    const actEl = e.target.closest("[data-action]");
    if (actEl && !actEl.dataset.open) {
      e.preventDefault();
      if (!actEl.closest("#popover") && actEl.dataset.action !== "card-menu") closePopover();
      handle(actEl, e);
      return;
    }
    const open = e.target.closest("[data-open]");
    if (open) {
      if (e.target.closest("[data-stop]")) return;
      e.preventDefault();
      closePopover();
      location.hash = open.dataset.open;
      return;
    }
    if (!e.target.closest("#popover")) closePopover();
  });

  $("#overlay").addEventListener("click", (e) => { if (e.target.id === "overlay") closeModal(); });

  $("#searchForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const q = $("#searchInput").value.trim();
    APP.query = q;
    $("#suggest").classList.remove("show");
    location.hash = "#/search?q=" + encodeURIComponent(q);
    if (APP.route === "/search") route();
  });
  $("#searchInput").addEventListener("input", (e) => {
    const q = e.target.value.trim().toLowerCase();
    $("#searchClear").classList.toggle("show", !!q);
    const box = $("#suggest");
    if (!q) { box.classList.remove("show"); return; }
    const items = APP.data.videos.filter((v) => v.title.toLowerCase().includes(q)).slice(0, 6);
    const chs = APP.data.channels.filter((c) => c.name.toLowerCase().includes(q)).slice(0, 2);
    box.innerHTML = [...chs.map((c) => `<div class="suggest-item" data-suggest="#/channel/${c.id}">${V.icon("user")}<span>${esc(c.name)} — канал</span></div>`),
      ...items.map((v) => `<div class="suggest-item" data-suggest="#/watch/${v.id}">${V.icon("search")}<span>${esc(v.title)}</span></div>`)].join("")
      || `<div class="suggest-item">${V.icon("search")}<span>Нажмите Enter для поиска «${esc(q)}»</span></div>`;
    box.classList.add("show");
  });
  $("#suggest").addEventListener("click", (e) => {
    const it = e.target.closest("[data-suggest]");
    if (!it) return;
    $("#suggest").classList.remove("show");
    location.hash = it.dataset.suggest;
  });
  $("#searchClear").addEventListener("click", () => {
    $("#searchInput").value = ""; $("#searchClear").classList.remove("show");
    if (APP.route === "/search") { APP.query = ""; route(); }
  });
  document.addEventListener("click", (e) => {
    if (!e.target.closest(".topbar-center")) $("#suggest").classList.remove("show");
  });

  document.addEventListener("submit", async (e) => {
    if (e.target.id === "commentForm") {
      e.preventDefault();
      const fd = new FormData(e.target), text = String(fd.get("text") || "").trim();
      if (!text) return;
      const vid = e.target.dataset.video;
      const res = await act("addComment", { videoId: vid, text });
      if (res.comment) APP.data.comments.push(res.comment);
      toast("Комментарий опубликован");
      if ($("#overlay").contains(e.target)) openComments(vid);
      else rerender(true);
    }
    if (e.target.id === "authForm") {
      e.preventDefault();
      const fd = new FormData(e.target), mode = e.target.dataset.mode;
      try {
        const res = await act(mode, { username: fd.get("username"), password: fd.get("password") });
        APP.data.user = res.user || { username: fd.get("username"), channelId: "c_me" };
        closeModal(); renderChrome(); toast(mode === "login" ? "Вы вошли" : "Канал создан!");
      } catch (err) { toast(err.message); }
    }
  });

  document.addEventListener("change", async (e) => {
    const el = e.target;
    if (el.dataset.action === "sort-videos") { APP.sort = el.value; rerender(); }
    if (el.dataset.action === "setting-select" || el.dataset.action === "setting-number") {
      const key = el.dataset.key;
      const val = el.dataset.action === "setting-number" ? Number(el.value) : el.value;
      await act("setSettings", { [key]: val });
      APP.data.state.settings[key] = val;
      toast("Настройки сохранены");
      if (key === "rpm") rerender();
    }
    if (el.dataset.action === "channel-input") {
      const key = el.dataset.key, val = el.value.trim();
      if (!val) return;
      await act("updateChannel", { channel: { [key]: val } });
      APP.data.state.myChannel[key] = val;
      toast("Канал обновлён");
    }
  });

  $("#menuBtn").addEventListener("click", () => {
    const sb = $("#sidebar");
    if (window.innerWidth <= 640) {
      sb.classList.toggle("mobile-open");
      $("#sidebarScrim").classList.toggle("show", sb.classList.contains("mobile-open"));
    } else {
      sb.classList.toggle("collapsed");
      document.body.classList.toggle("side-collapsed", sb.classList.contains("collapsed"));
    }
  });
  $("#sidebarScrim").addEventListener("click", () => {
    $("#sidebar").classList.remove("mobile-open"); $("#sidebarScrim").classList.remove("show");
  });
  $("#themeBtn").addEventListener("click", () => handle($("#themeBtn")));
  $("#createBtn").addEventListener("click", openUpload);
  $("#accountBtn").addEventListener("click", openAccount);
  $("#micBtn").addEventListener("click", () => {
    const q = ["код за выходные", "паста за 12 минут", "как зарабатывать на рекламе", "лоу-фай"][Math.floor(Math.random() * 4)];
    $("#searchInput").value = q;
    $("#searchInput").dispatchEvent(new Event("input"));
    toast(`Голосовой поиск (демо): «${q}»`);
  });
  window.addEventListener("hashchange", route);
  window.addEventListener("scroll", () => $("#topbar").classList.toggle("scrolled", window.scrollY > 4), { passive: true });
  window.addEventListener("resize", () => {
    if (APP.player && APP.player.demo) APP.player.demo.resize();
    if (APP.shortsPlayer && APP.shortsPlayer.demo) APP.shortsPlayer.demo.resize();
  });
  document.addEventListener("keydown", (e) => {
    const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
    if (e.key === "Escape") { closeModal(); closePopover(); }
    if (typing) return;
    if (e.key === "/") { e.preventDefault(); $("#searchInput").focus(); }
    if (e.key === " " && APP.player) { e.preventDefault(); APP.player.playing ? APP.player.pause() : APP.player.start(); }
    if (APP.route === "/shorts" && (e.key === "ArrowDown" || e.key === "j")) { e.preventDefault(); goShort(1); }
    if (APP.route === "/shorts" && (e.key === "ArrowUp" || e.key === "k")) { e.preventDefault(); goShort(-1); }
  });
  let wheelLock = 0;
  document.addEventListener("wheel", (e) => {
    if (APP.route !== "/shorts" || !$("#overlay").classList.contains("hidden")) return;
    if (Math.abs(e.deltaY) < 20 || Date.now() - wheelLock < 650) return;
    wheelLock = Date.now();
    goShort(e.deltaY > 0 ? 1 : -1);
  }, { passive: true });

  boot();
})();
