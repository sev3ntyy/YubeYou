// Рендер всех экранов YubeYou
window.Views = (() => {
  const G = window.G;
  const esc = G.esc;
  const A = () => window.APP;

  const icon = (name, cls = "icon") => `<svg class="${cls}"><use href="#i-${name}"/></svg>`;

  function channelOf(id) {
    const app = A();
    return app.data.channels.find((c) => c.id === id) || app.data.state.myChannel;
  }

  function chAvatar(ch, cls = "avatar") {
    return `<img class="${cls}" src="${G.avatar(ch.name, ch.color)}" alt="${esc(ch.name)}">`;
  }

  function verified(ch) {
    return ch.verified ? `<svg class="verified" title="Подтверждён"><use href="#i-verified"/></svg>` : "";
  }

  function card(v, opts = {}) {
    const app = A();
    const ch = channelOf(v.channelId);
    const liked = app.data.state.likedVideos.includes(v.id);
    const watched = app.data.state.history.includes(v.id);
    const short = v.isShort;
    const href = short ? `#/shorts/${v.id}` : `#/watch/${v.id}`;
    return `<article class="card" data-open="${href}" data-video="${v.id}">
      <div class="thumb">
        <img class="base-img" src="${G.thumbnail(v, 0)}" alt="" loading="lazy">
        <img class="preview-img" src="${G.thumbnail(v, 1)}" alt="" loading="lazy">
        <span class="duration">${short ? "ШОРТС" : G.fmtTime(v.duration)}</span>
        ${watched && !short ? `<div class="watched-bar"><i style="width:64%"></i></div>` : ""}
        <button class="card-hover-menu" data-action="card-menu" data-id="${v.id}" title="Ещё">${icon("more")}</button>
      </div>
      <div class="card-body">
        ${chAvatar(ch)}
        <div class="card-info">
          <h3 class="card-title">${esc(v.title)}${liked ? "" : ""}</h3>
          <a class="card-channel" href="#/channel/${ch.id}" data-stop>${esc(ch.name)} ${verified(ch)}</a>
          <div class="card-meta">${G.fmtViews(v.views)} просмотров <span class="dot">•</span> ${G.fmtDate(v.createdAt)}</div>
        </div>
      </div>
    </article>`;
  }

  function chips() {
    const cats = ["Все", "Музыка", "Игры", "Технологии", "Кулинария", "Путешествия", "Образование", "Авто"];
    const cur = A().category;
    return `<div class="chips">${cats.map((c) =>
      `<button class="chip ${cur === c ? "active" : ""}" data-action="chip" data-cat="${esc(c)}">${esc(c)}</button>`
    ).join("")}</div>`;
  }

  function home() {
    const app = A();
    let vids = app.data.videos.filter((v) => !v.isShort);
    if (app.category !== "Все") vids = vids.filter((v) => v.category === app.category);
    const hist = app.data.state.history.map((id) => app.data.videos.find((v) => v.id === id)).filter(Boolean);
    const continueRow = hist.length && app.category === "Все" ? `
      <div class="section-head"><h2>Продолжить просмотр</h2>
        <button class="btn btn-sm btn-ghost" data-action="go" data-route="/history">Вся история ${icon("chevron-right")}</button>
      </div>
      <div class="grid" style="margin-bottom:32px">${hist.slice(0, 4).map((v) => card(v)).join("")}</div>` : "";
    return `${chips()}${continueRow}
      <div class="section-head"><h1>${app.category === "Все" ? "Рекомендации для вас" : esc(app.category)}</h1>
        <span class="section-sub">${vids.length} видео</span></div>
      <div class="grid">${vids.map((v) => card(v)).join("")}</div>`;
  }

  function search(q) {
    const app = A();
    const term = (q || app.query || "").trim().toLowerCase();
    let vids = app.data.videos.filter((v) => {
      const ch = channelOf(v.channelId);
      return !term || [v.title, v.description, v.category, ch.name, ...(v.tags || [])]
        .join(" ").toLowerCase().includes(term);
    });
    if (app.category !== "Все") vids = vids.filter((v) => v.category === app.category);
    if (app.sort === "views") vids = [...vids].sort((a, b) => b.views - a.views);
    if (app.sort === "new") vids = [...vids].sort((a, b) => Number(a.createdAt) - Number(b.createdAt));
    return `${chips()}
      <div class="section-head">
        <h1>${term ? `Результаты: «${esc(q || app.query)}»` : "Все видео"}</h1>
        <div style="display:flex;gap:8px;align-items:center">
          <select class="field" style="width:auto;padding:7px 10px" data-action="sort-videos">
            <option value="relevance" ${app.sort === "relevance" ? "selected" : ""}>По релевантности</option>
            <option value="views" ${app.sort === "views" ? "selected" : ""}>По просмотрам</option>
            <option value="new" ${app.sort === "new" ? "selected" : ""}>Сначала новые</option>
          </select>
        </div>
      </div>
      ${vids.length ? `<div class="grid">${vids.map((v) => card(v)).join("")}</div>` : empty("search", "Ничего не нашлось", "Попробуйте другой запрос или сбросьте фильтр категории.")}`;
  }

  function commentsOf(videoId) {
    const app = A();
    const list = app.data.comments.filter((c) => c.videoId === videoId && !c.parentId);
    return app.commentSort === "new" ? [...list].reverse() : [...list].sort((a, b) => b.likes - a.likes);
  }

  function commentHtml(c) {
    const liked = A().data.state.commentLikes.includes(c.id);
    const days = typeof c.createdAt === "number" ? G.fmtDate(c.createdAt) : c.createdAt;
    return `<div class="comment">
      <img src="${G.avatar(c.author, c.color)}" alt="">
      <div>
        <div><span class="comment-author">${esc(c.author)}</span><span class="comment-time">${esc(days)}</span></div>
        <div class="comment-text">${esc(c.text)}</div>
        <div class="comment-actions">
          <button class="${liked ? "active" : ""}" data-action="comment-like" data-id="${c.id}">${icon("up")} ${c.likes}</button>
          <button data-action="comment-like" data-id="${c.id}">${icon("down")}</button>
          <button data-action="reply" data-id="${c.id}">Ответить</button>
        </div>
      </div>
    </div>`;
  }

  function commentListHtml(videoId) {
    const list = commentsOf(videoId);
    return list.map(commentHtml).join("") || `<p class="section-sub">Пока нет комментариев — будьте первым!</p>`;
  }

  function commentsBlock(videoId) {
    const list = commentsOf(videoId);
    const app = A();
    return `<div class="comments-head">
        <h3>${list.length} комментариев</h3>
        <button class="sort-btn ${app.commentSort === "top" ? "active" : ""}" data-action="comment-sort" data-sort="top">Сначала популярные</button>
        <button class="sort-btn ${app.commentSort === "new" ? "active" : ""}" data-action="comment-sort" data-sort="new">Сначала новые</button>
      </div>
      <form class="comment-compose" id="commentForm" data-video="${videoId}">
        <img class="avatar" src="${G.avatar(app.data.user ? app.data.user.username : "Вы", "#a855f7")}" alt="">
        <input name="text" placeholder="Написать комментарий…" autocomplete="off" maxlength="2000" required>
        <button class="btn btn-primary btn-sm" type="submit">Отправить</button>
      </form>
      <div class="comment-list">${commentListHtml(videoId)}</div>`;
  }

  function watch(videoId) {
    const app = A();
    const v = app.data.videos.find((x) => x.id === videoId);
    if (!v) return empty("search", "Видео не найдено", "Возможно, оно было удалено.");
    const ch = channelOf(v.channelId);
    const st = app.data.state;
    const subscribed = st.subscriptions.includes(ch.id);
    const liked = st.likedVideos.includes(v.id);
    const disliked = st.dislikedVideos.includes(v.id);
    const saved = st.watchLater.includes(v.id);
    const next = app.data.videos.filter((x) => !x.isShort && x.id !== v.id);
    const isMine = v.owner && app.data.user && v.owner === "user:" + app.data.user.id;
    return `<div class="watch-layout" id="watchLayout">
      <div class="watch-main">
        <div class="player-box" id="playerBox"></div>
        <h1 class="watch-title">${esc(v.title)}</h1>
        <div class="watch-actions">
          <div class="channel-row">
            <a href="#/channel/${ch.id}">${chAvatar(ch, "")}</a>
            <div>
              <a class="ch-name" href="#/channel/${ch.id}">${esc(ch.name)} ${verified(ch)}</a>
              <div class="ch-subs">${G.fmtViews(ch.subscribers)} подписчиков</div>
            </div>
            ${ch.id === "c_me" ? "" : `<button class="btn ${subscribed ? "" : "btn-primary"}" style="margin-left:12px" data-action="subscribe" data-id="${ch.id}">
              ${subscribed ? icon("bell") + "Вы подписаны" : "Подписаться"}</button>`}
          </div>
          <div class="action-group">
            <span class="btn-pill-seg">
              <button class="btn ${liked ? "active" : ""}" data-action="like" data-id="${v.id}" title="Нравится">${icon("up")} ${G.fmtViews(v.likes)}</button>
              <button class="btn ${disliked ? "active" : ""}" data-action="dislike" data-id="${v.id}" title="Не нравится">${icon("down")}</button>
            </span>
            <button class="btn" data-action="share" data-id="${v.id}">${icon("share")} Поделиться</button>
            <button class="btn" data-action="watch-later" data-id="${v.id}">${icon(saved ? "check" : "clock")} ${saved ? "Сохранено" : "Позже"}</button>
            ${v.videoUrl ? `<a class="btn" href="${esc(v.videoUrl)}" download> ${icon("download")} Скачать</a>` : ""}
            ${isMine ? `<button class="btn" data-action="delete-video" data-id="${v.id}">${icon("trash")}</button>` : ""}
          </div>
        </div>
        <div class="desc-box" id="descBox" data-action="desc-toggle">
          <div class="desc-head"><b>${G.fmtViews(v.views)} просмотров</b><b>${G.fmtDate(v.createdAt)}</b>
            ${v.monetized ? `<span class="badge green">${icon("ad")} Монетизировано</span>` : ""}</div>
          <div class="desc-text">${esc(v.description)}</div>
          <div class="desc-tags">${(v.tags || []).map((t) => `<span class="desc-tag">#${esc(t)}</span>`).join("")}</div>
        </div>
        ${commentsBlock(v.id)}
      </div>
      <aside class="up-next">
        <div class="up-next-head">${icon("play")} Далее автоматически
          <span class="switch ${st.settings.autoplay ? "on" : ""}" style="margin-left:auto" data-action="toggle-setting" data-key="autoplay"></span>
        </div>
        ${next.slice(0, 14).map((x) => {
          const xc = channelOf(x.channelId);
          return `<div class="up-item" data-open="#/watch/${x.id}">
            <div class="up-thumb"><img src="${G.thumbnail(x, 0)}" alt=""><span class="duration">${G.fmtTime(x.duration)}</span></div>
            <div class="up-info"><div class="up-title">${esc(x.title)}</div>
              <div class="up-meta">${esc(xc.name)}</div>
              <div class="up-meta">${G.fmtViews(x.views)} просмотров • ${G.fmtDate(x.createdAt)}</div>
            </div>
          </div>`;
        }).join("")}
      </aside>
    </div>`;
  }

  function shorts(id) {
    const app = A();
    const shorts = app.data.videos.filter((v) => v.isShort);
    let idx = id ? shorts.findIndex((v) => v.id === id) : app.shortsIndex;
    if (idx < 0) idx = 0;
    app.shortsIndex = idx;
    const v = shorts[idx];
    if (!v) return empty("shorts", "Шортсов пока нет", "Загрузите видео в формате Shorts.");
    const ch = channelOf(v.channelId);
    const liked = app.data.state.likedVideos.includes(v.id);
    const subscribed = app.data.state.subscriptions.includes(ch.id);
    return `<div class="section-head" style="margin-top:0"><h1>Шортсы</h1>
      <span class="section-sub">${idx + 1} из ${shorts.length} · стрелки ↑↓ или колёсико</span></div>
      <div class="shorts-view">
        <div class="short-stage" id="shortStage" data-video="${v.id}">
          <div class="short-top"><span class="badge live">${icon("shorts")} ШОРТС</span></div>
          <div class="short-bottom">
            <a class="short-ch" href="#/channel/${ch.id}" data-stop>
              ${chAvatar(ch, "")} <span>${esc(ch.name)}</span> ${verified(ch)}
              ${ch.id === "c_me" ? "" : `<button class="btn btn-primary btn-sm" style="margin-left:6px" data-action="subscribe" data-id="${ch.id}">${subscribed ? "✓" : "Подписаться"}</button>`}
            </a>
            <h2 class="short-title">${esc(v.title)}</h2>
          </div>
          <div class="short-actions">
            <div class="short-act"><button class="${liked ? "active" : ""}" data-action="like" data-id="${v.id}">${icon("up")}</button>${G.fmtViews(v.likes)}</div>
            <div class="short-act"><button data-action="comment-jump" data-id="${v.id}">${icon("more")}</button>Комменты</div>
            <div class="short-act"><button data-action="share" data-id="${v.id}">${icon("share")}</button>Поделиться</div>
          </div>
          <div class="short-progress"><i id="shortProgress" style="width:0%"></i></div>
        </div>
        <div class="short-nav">
          <button data-action="short-prev" title="Предыдущий">${icon("chevron-down")}</button>
          <button data-action="short-next" title="Следующий">${icon("chevron-up")}</button>
        </div>
      </div>`;
  }

  function subscriptions() {
    const app = A();
    const subs = app.data.state.subscriptions;
    const channels = app.data.channels.filter((c) => subs.includes(c.id));
    const vids = app.data.videos.filter((v) => !v.isShort && subs.includes(v.channelId));
    return `<div class="section-head"><h1>Подписки</h1><span class="section-sub">${channels.length} каналов</span></div>
      <div style="display:flex;gap:14px;overflow-x:auto;padding-bottom:18px">
        ${channels.map((c) => `<a href="#/channel/${c.id}" style="display:flex;flex-direction:column;align-items:center;gap:6px;min-width:88px">
          ${chAvatar(c, "avatar")}<span style="font-size:12px;text-align:center;font-weight:600">${esc(c.name)}</span></a>`).join("")}
      </div>
      ${vids.length ? `<div class="grid">${vids.map((v) => card(v)).join("")}</div>` :
        empty("subs", "Здесь пока пусто", "Подпишитесь на каналы — их новые видео появятся здесь.")}`;
  }

  function listPage(title, iconName, ids, hint) {
    const vids = ids.map((id) => A().data.videos.find((v) => v.id === id)).filter(Boolean);
    return `<div class="section-head"><h1>${title}</h1>
      ${ids.length ? `<button class="btn btn-sm btn-outline" data-action="clear-list" data-list="${iconName}">Очистить</button>` : ""}</div>
      ${vids.length ? `<div class="grid">${vids.map((v) => card(v)).join("")}</div>` :
        empty(iconName, title, hint)}`;
  }

  function channel(id) {
    const app = A();
    const ch = channelOf(id);
    const subs = app.data.state.subscriptions.includes(ch.id);
    const vids = app.data.videos.filter((v) => v.channelId === ch.id && !v.isShort);
    const shorts = app.data.videos.filter((v) => v.channelId === ch.id && v.isShort);
    return `<div class="studio-hero" style="margin-bottom:22px">
        <div style="display:flex;align-items:center;gap:20px">
          ${chAvatar(ch, "avatar")}
          <div><h1>${esc(ch.name)} ${verified(ch)}</h1>
            <p>${esc(ch.handle)} · ${G.fmtViews(ch.subscribers)} подписчиков · ${vids.length + shorts.length} видео</p>
            <p style="margin-top:8px;max-width:620px">${esc(ch.description || "")}</p></div>
        </div>
        ${ch.id === "c_me" ? "" : `<button class="btn ${subs ? "" : "btn-primary"}" data-action="subscribe" data-id="${ch.id}">
          ${subs ? icon("bell") + "Вы подписаны" : "Подписаться"}</button>`}
      </div>
      <div class="section-head"><h2>Видео</h2></div>
      ${vids.length ? `<div class="grid">${vids.map((v) => card(v)).join("")}</div>` : `<p class="section-sub">Длинных видео пока нет.</p>`}
      ${shorts.length ? `<div class="section-head" style="margin-top:28px"><h2>Шортсы</h2></div>
        <div class="grid shorts-grid">${shorts.map((v) => card(v)).join("")}</div>` : ""}`;
  }

  function revenueChart(analytics, settings) {
    // Группируем доход от рекламы по последним 14 дням
    const events = (analytics.events || []).filter((e) => e.type === "ad");
    const buckets = new Array(14).fill(0);
    const now = Date.now();
    for (const e of events) {
      const ageDays = Math.floor((now - new Date(e.ts).getTime()) / 86400000);
      const idx = 13 - Math.max(0, Math.min(13, ageDays));
      buckets[idx] += Number(e.revenue || 0);
    }
    const base = (settings.rpm / 1000) * 0.9;
    const display = buckets.some((x) => x > 0)
      ? buckets
      : [0.2, 0.5, 0.35, 0.8, 0.6, 1.1, 0.9, 1.4, 1.2, 1.7, 1.5, 2.1, 1.8, 2.4].map((x) => x * base);
    const max = Math.max(...display, 0.1) * 1.25;
    const w = 820, h = 220, pad = 34;
    const pts = display.map((val, i) => [pad + i * ((w - pad * 2) / 13), h - pad - (val / max) * (h - pad * 2)]);
    const line = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join(" ");
    const area = `${line} L ${pts[13][0]} ${h - pad} L ${pts[0][0]} ${h - pad} Z`;
    return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none">
      <defs><linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#d946ef" stop-opacity=".5"/><stop offset="100%" stop-color="#7c3aed" stop-opacity="0"/>
      </linearGradient></defs>
      ${[0, 0.25, 0.5, 0.75, 1].map((f) => {
        const y = pad + f * (h - pad * 2);
        return `<line x1="${pad}" y1="${y}" x2="${w - pad}" y2="${y}" stroke="rgba(128,128,128,.22)" stroke-dasharray="4 4"/>
          <text x="4" y="${y + 4}" fill="#888" font-size="11">${G.money(max * (1 - f))}</text>`;
      }).join("")}
      <path d="${area}" fill="url(#revGrad)"/>
      <path d="${line}" fill="none" stroke="url(#revGrad)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
      ${pts.map((p, i) => i % 2 === 0 || i === 13 ? `<circle cx="${p[0]}" cy="${p[1]}" r="3.5" fill="#d946ef"/>` : "").join("")}
    </svg>`;
  }

  function studio() {
    const app = A();
    const st = app.data.state, an = app.data.analytics;
    const myId = st.myChannel.id;
    const mine = app.data.videos.filter((v) => v.channelId === myId || v.owner);
    const totalViews = mine.reduce((s, v) => s + v.views, 0);
    const est = mine.reduce((s, v) => s + (v.views / 1000) * st.settings.rpm * (st.settings.ads ? 0.65 : 0), 0);
    return `<div class="studio-hero">
      <div><div class="monetize-pill" style="margin-bottom:10px">${icon("check")} Монетизация включена</div>
        <h1>Студия создателя</h1>
        <p>Рекламные показы, просмотры и расчётный доход обновляются прямо во время просмотра.</p></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap">
        <button class="btn btn-primary" data-action="open-upload">${icon("upload")} Загрузить видео</button>
        <button class="btn btn-outline" data-action="export-csv">${icon("download")} Экспорт CSV</button>
      </div>
    </div>
    <div class="kpi-grid">
      <div class="kpi"><div class="kpi-label">${icon("dollar")} Доход от рекламы</div>
        <div class="kpi-val" style="color:var(--green)">${G.money(an.adRevenue)}</div>
        <div class="kpi-sub">+${G.money(an.adRevenue ? an.adRevenue * 0.14 : 0)} за последние 7 дней</div></div>
      <div class="kpi"><div class="kpi-label">${icon("ad")} Рекламные показы</div>
        <div class="kpi-val">${G.fmtViews(an.impressions)}</div>
        <div class="kpi-sub">Каждый показанный ролик приносит деньги</div></div>
      <div class="kpi"><div class="kpi-label">${icon("eye")} Просмотры каналов</div>
        <div class="kpi-val">${G.fmtViews(totalViews)}</div>
        <div class="kpi-sub">Ваши загруженные видео: ${mine.length}</div></div>
      <div class="kpi"><div class="kpi-label">${icon("user")} Подписчики</div>
        <div class="kpi-val">${G.fmtViews(st.myChannel.subscribers)}</div>
        <div class="kpi-sub">${esc(st.myChannel.handle)}</div></div>
    </div>
    <div class="panel">
      <div class="section-head" style="margin:0 0 8px"><h3>Динамика дохода за 14 дней</h3>
        <span class="badge green">RPM ${G.money(st.settings.rpm)} / 1000 просмотров</span></div>
      <div class="chart-wrap">${revenueChart(an, st.settings)}</div>
    </div>
    <div class="panel">
      <h3>Настройки монетизации и плеера</h3>
      <div class="settings-grid">
        <div>
          <div class="setting-row"><div><b>Показывать рекламу</b><small>Пре-ролл перед видео, доход идёт в студию</small></div>
            <span class="switch ${st.settings.ads ? "on" : ""}" data-action="toggle-setting" data-key="ads"></span></div>
          <div class="setting-row"><div><b>Автовоспроизведение</b><small>Следующее видео в конце</small></div>
            <span class="switch ${st.settings.autoplay ? "on" : ""}" data-action="toggle-setting" data-key="autoplay"></span></div>
          <div class="setting-row"><div><b>Тёмная тема</b><small>Переключение оформления</small></div>
            <span class="switch ${st.settings.theme === "dark" ? "on" : ""}" data-action="toggle-theme"></span></div>
        </div>
        <div>
          <div class="field"><label>Плотность рекламы</label>
            <select data-action="setting-select" data-key="adDensity">
              <option value="low" ${st.settings.adDensity === "low" ? "selected" : ""}>Низкая (1 ролик)</option>
              <option value="normal" ${st.settings.adDensity === "normal" ? "selected" : ""}>Обычная (пре-ролл + мид-ролл)</option>
              <option value="high" ${st.settings.adDensity === "high" ? "selected" : ""}>Максимальная (3 точки)</option>
            </select></div>
          <div class="field"><label>Ставка RPM, ₽ за 1000 просмотров</label>
            <input type="number" min="10" max="5000" step="5" value="${st.settings.rpm}" data-action="setting-number" data-key="rpm"></div>
          <div class="field"><label>Название канала</label>
            <input value="${esc(st.myChannel.name)}" data-action="channel-input" data-key="name"></div>
        </div>
      </div>
    </div>
    <div class="panel">
      <h3>Мои видео и расчётный доход</h3>
      ${mine.length ? `<table class="table"><thead><tr><th>Видео</th><th class="num">Просмотры</th><th class="num">Лайки</th><th class="num">Расчётный доход</th></tr></thead>
        <tbody>${mine.map((v) => `<tr data-open="#/watch/${v.id}">
          <td><b>${esc(v.title)}</b></td><td class="num">${G.fmtViews(v.views)}</td>
          <td class="num">${G.fmtViews(v.likes)}</td>
          <td class="num" style="color:var(--green)">${G.money((v.views / 1000) * st.settings.rpm * 0.65)}</td>
        </tr>`).join("")}</tbody></table>` :
        `<p class="section-sub" style="margin:0 0 14px">Вы ещё не загрузили ни одного видео. Загрузите файл — он появится в каталоге и начнёт набирать просмотры.</p>
         <button class="btn btn-primary" data-action="open-upload">${icon("plus")} Загрузить первое видео</button>`}
    </div>`;
  }

  function empty(iconName, title, text, actionHtml = "") {
    return `<div class="empty">${icon(iconName)}<h2>${esc(title)}</h2><p>${esc(text)}</p>${actionHtml}</div>`;
  }

  return { icon, channelOf, chAvatar, verified, card, chips, home, search, watch, shorts,
           subscriptions, listPage, channel, studio, commentsBlock, commentListHtml, commentHtml, empty };
})();
