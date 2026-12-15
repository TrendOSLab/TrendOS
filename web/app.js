/* TrendOS — Minimalist Editorial UI (compact typography-first, small optional thumbnails, zero clutter) */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const img = u => !u ? '' : u.startsWith('/files/') ? u : `/api/img?url=${encodeURIComponent(u)}`;
const fnum = n => n >= 1e8 ? (n/1e8).toFixed(1)+'亿' : n >= 1e4 ? Math.round(n/1e4)+'万' : String(n||0);
const ago = t => { const s = Date.now()/1000 - t; return s < 60 ? '刚刚' : s < 3600 ? Math.floor(s/60)+'分钟前' : s < 86400 ? Math.floor(s/3600)+'小时前' : Math.floor(s/86400)+'天前'; };

// 6-Theme Unified Studio Engine (3 Crisp Light + 3 Atmospheric Dark)
const THEMES = [
  {id: 'cloud', mode: 'light', name: '☀️ 清爽云白', desc: '明日之星同款 · 纯白卡片配深墨蓝胶囊', bg: '#F4F6F9', dots: ['#FFFFFF', '#111827', '#3B82F6']},
  {id: 'warm', mode: 'light', name: '☕ 暖杏纸感', desc: '奶油纸感护眼 · 长时间写作零蓝光疲劳', bg: '#F7F3EC', dots: ['#FFFDF9', '#292018', '#C2410C']},
  {id: 'mint', mode: 'light', name: '🌿 翡翠松林', desc: '低饱和护眼浅绿 · 沉浸清爽阅读视野', bg: '#F1F6F3', dots: ['#FFFFFF', '#065F46', '#10B981']},
  {id: 'amber', mode: 'dark', name: '🥃 黑金流光', desc: '拍片哥同款暗褐暖金 · 质感高级不刺眼', bg: '#14100E', dots: ['#1D1714', '#F5D0A9', '#EA580C']},
  {id: 'holo', mode: 'dark', name: '🌌 全息深空', desc: 'VisionOS 棱镜青紫 · 未来全息作战氛围', bg: '#03060E', dots: ['#0B1324', '#00F0FF', '#00FFA3']},
  {id: 'violet', mode: 'dark', name: '🔮 极夜紫曜', desc: 'Linear / Raycast 暗夜极客 · 冷静专注', bg: '#0B0D14', dots: ['#131622', '#6366F1', '#A5B4FC']},
];
function applyTheme(id) {
  const t = THEMES.find(x => x.id === id) || THEMES[0];
  document.documentElement.setAttribute('data-theme', t.id);
  document.documentElement.setAttribute('data-mode', t.mode);
  document.body.classList.toggle('holo', t.id === 'holo');
  localStorage.setItem('trendos_theme_v4', t.id);
  if ($('#topThemeBtn')) $('#topThemeBtn').textContent = t.name;
}
function openThemePicker() {
  const cur = document.documentElement.getAttribute('data-theme') || 'cloud';
  modal(`<div class="row"><h3>🎨 切换工作台视觉主题（6 套精选）</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
    <p class="muted small" style="margin:6px 0 0">全站所有页面、卡片、按钮与弹窗实时联动切换，自动记忆你的偏好。</p>
    <div class="theme-pop-grid" id="themePopGrid">
      ${THEMES.map(t => `<button class="theme-opt ${cur === t.id ? 'on' : ''}" data-thid="${t.id}">
        <span class="theme-swatch" style="background:${t.bg}">${t.dots.map(c => `<i style="background:${c}"></i>`).join('')}</span>
        <span class="theme-opt-txt"><b>${esc(t.name)}</b><span>${esc(t.desc)}</span></span>
        ${cur === t.id ? '<span class="badge ok">当前</span>' : ''}
      </button>`).join('')}
    </div>`);
  $$('[data-thid]', $('#themePopGrid')).forEach(b => b.onclick = () => {
    applyTheme(b.dataset.thid);
    toast('已切换主题：' + THEMES.find(x => x.id === b.dataset.thid).name);
    openThemePicker();
  });
}
applyTheme(localStorage.getItem('trendos_theme_v4') || 'cloud');
if ($('#btnTheme')) $('#btnTheme').onclick = openThemePicker;
if ($('#topThemeBtn')) $('#topThemeBtn').onclick = openThemePicker;

async function api(path, opts = {}) {
  const o = {headers: {'Content-Type': 'application/json'}, ...opts};
  if (o.body && typeof o.body !== 'string') o.body = JSON.stringify(o.body);
  const r = await fetch(path, o);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.detail || r.statusText);
  return j;
}
function toast(msg, ms = 3200) { const d = document.createElement('div'); d.textContent = msg; $('#toast').append(d); setTimeout(() => d.remove(), ms); }
function copy(text) { navigator.clipboard.writeText(text).then(() => toast('已复制')); }
function modal(html) { $('#modalBody').innerHTML = html; $('#modal').classList.remove('hidden'); }
function closeModal() { $('#modal').classList.add('hidden'); }
$('#modal').addEventListener('click', e => { if (e.target.id === 'modal') closeModal(); });

const S = {
  view: 'super', meta: null,
  super: {channel: 'all', tag: '', q: '', days: 0, fmt: '', sort: 'score', trash: 0},
  f: {cat: '', source: '', sort: 'score', hours: 24, img: 0, safe: 1, q: ''},
  jobTab: '',
  prod: {cat: '', q: '', page: 1, limit: 18},
  burst: {platform: 'xhs_dy', subcat: '', q: '', sort: 'burst'},
  deals: {read: 0, source: '', dtype: '', focus: '', q: ''},
  remix: {img: null, data: null, topic: ''},
};

const FLAME_SVG = `<svg class="flame-svg" viewBox="0 0 24 24"><path d="M12 2c.5 3.5-2 5.5-2 8.5 0 1.4 1 2.5 2.4 2.5 1.8 0 2.8-1.6 2.6-3.7 2.4 1.6 4 4.3 4 7.2A7 7 0 0 1 5 16.5C5 11.4 8.5 7.4 12 2z"/></svg>`;

function realThumbUrl(it) {
  const u = it.image || '';
  if (!u || u.includes('opengraph.githubassets') || /(?:icon|badge|hot_tag|hotword|label|emoji|shields\.io|style=flat)/i.test(u)) return '';
  return img(u);
}

// 如果加载出的图片实际尺寸太小（如 16x16 的「热」字角标），自动换成精致小火苗图标
window._checkThumb = function(el) {
  if (el.naturalWidth < 64 || el.naturalHeight < 48) {
    el.parentNode.outerHTML = `<div class="flame-box" title="热门爆款">${FLAME_SVG}</div>`;
  }
};

function scoreDimsHtml(d = {}) {
  const list = [['钩子', d.hook || 0, 25], ['画面', d.visual || 0, 20], ['热度', d.heat || 0, 20], ['互动', d.engage || 0, 20], ['时效', d.fresh || 0, 15]];
  return `<div class="dims">${list.map(([k, v, mx]) => `<div class="dim"><div class="dl"><span>${k}</span><b>${v}/${mx}</b></div><div class="pbar"><i style="width:${Math.round(v / mx * 100)}%"></i></div></div>`).join('')}</div>`;
}

/* ---------------- Sidebar & Navigation ---------------- */
let _metaAt = 0, _metaInflight = null;
async function loadMeta(force = false) {
  if (!force && S.meta && (Date.now() - _metaAt) < 15000) return S.meta;
  if (_metaInflight) return _metaInflight;
  _metaInflight = api('/api/meta').then(m => {
    S.meta = m; _metaAt = Date.now(); _metaInflight = null;
    for (const [k, v] of Object.entries(m.nav)) { const el = $('#n-' + k); if (el) el.textContent = v || ''; }
    if (m.nav.queue) $('#n-review').textContent = `${m.nav.review}/${m.nav.queue}`;
    const g = m.guardrail || {}, lp = g.last_post;
    if ($('#guardLine')) {
      if (lp) {
        const mins = Math.floor((Date.now() / 1000 - lp.posted_at) / 60);
        $('#guardLine').innerHTML = mins < 30
          ? `<span style="color:var(--warn)">刚发 ${mins} 分钟 · 黄金 30m 记得互动</span>`
          : `今日已发 ${g.today_posts} 条 · 点此登记新帖`;
      } else {
        $('#guardLine').textContent = '今日未发帖 · 点此登记发帖记录';
      }
      $('#guardLine').onclick = () => openLogPost();
    }
    const st = m.status;
    const poolCnt = (st.backends_text || 0) + (st.backends_image || 0);
    if ($('#statusDot')) {
      $('#statusDot').innerHTML = `<span class="dot on" style="margin-right:5px"></span>${esc(st.llm)}${poolCnt ? ` · 号池 ${poolCnt}` : ''}`;
    }
    if ($('#topEnginePill')) $('#topEnginePill').textContent = `✦ ${st.llm}`;
    if ($('#hcRecent')) {
      $('#hcRecent').textContent = st.last_created_at ? `最近创作 · ${ago(st.last_created_at)}` : `连接 Harness · ${m.sources.filter(s => s.count > 0).length} 源在线`;
    }
    if ($('#h-today')) $('#h-today').textContent = $('#n-today')?.textContent || '';
    if ($('#h-deals')) $('#h-deals').textContent = $('#n-deals')?.textContent || '';
    return m;
  }).catch(e => { _metaInflight = null; throw e; });
  return _metaInflight;
}

const HUD_GROUPS = {
  today: [{v: 'today', l: '数据总览'}],
  super: [{v: 'super', l: '超爆选题'}, {v: 'muse', l: '🎬 Muse 影像专栏'}, {v: 'traffictags', l: '🏷️ 流量标签与活动'}, {v: 'skills', l: '🧩 Skill 技能库'}, {v: 'burst', l: '低粉爆文榜'}, {v: 'products', l: '小红书选品库'}, {v: 'inspiration', l: '💡 灵感裂变'}, {v: 'hunt', l: '神评抢位'}],
  deals: [{v: 'deals', l: '羊毛与AI情报'}, {v: 'tgbox', l: '✈️ TG 频道专栏'}, {v: 'skills', l: '🧩 Skill 技能库'}, {v: 'feed', l: '全网热榜流'}],
  analytics: [{v: 'analytics', l: '📊 账号数据复盘'}, {v: 'wechatdash', l: '💬 微信数据分析大屏'}, {v: 'notify', l: '🔔 早报与群推送'}],
  competitors: [{v: 'competitors', l: '跟踪大牛博主 (913公众号+905爆款)'}],
  deconstruct: [{v: 'deconstruct', l: '✨ 超棒视频与爆款拆解'}, {v: 'popost', l: '🔥 Popost 爆款复刻 (199模板)'}],
  mytopics: [{v: 'starred', l: '我的选题篮'}, {v: 'history', l: '🕒 创作记录'}],
  studio: [{v: 'drafts', l: '短视频与多平台文案'}, {v: 'popost', l: '🔥 Popost 爆款复刻'}, {v: 'shotcraft', l: '🎬 视频分镜动效 (124)'}, {v: 'traffictags', l: '🏷️ 流量标签'}, {v: 'humanize', l: '去 AI 味'}, {v: 'templates', l: 'Aa 模板中心'}, {v: 'prompts', l: '❝ 提示词库'}],
  wechat: [{v: 'wechat', l: '公众号排版与直推'}],
  visuals: [{v: 'cards', l: '小红书多图贴图'}, {v: 'imgstudio', l: '🎨 AI 生图台'}, {v: 'prompts', l: '❝ 提示词画廊'}, {v: 'remix', l: '爆款贴图复刻'}, {v: 'assets', l: '📁 素材库'}, {v: 'visual', l: '网页抓配图'}],
  publish: [{v: 'review', l: '视频矩阵审发'}, {v: 'muse', l: '🎬 Muse 影像专栏'}, {v: 'shotcraft', l: '🎬 视频分镜动效 (124)'}, {v: 'warroom', l: '🌍 全球态势作战台'}],
  bookmarks: [{v: 'bookmarks', l: '⭐ 个人收藏'}],
  settings: [{v: 'settings', l: '✨ 后端与模型设置'}, {v: 'accounts', l: '账号通道'}],
};
const GRP_LABELS = {today: '数据总览', super: '超爆选题', deals: '羊毛与AI情报', analytics: '账号数据', competitors: '跟踪大牛博主', deconstruct: '超棒爆款拆解', mytopics: '我的选题', studio: '短视频与多平台', wechat: '公众号文案', visuals: '贴图与AI生图', publish: '发布中心', bookmarks: '个人收藏', settings: '设置中心'};
let _navHist = ['super'], _navIdx = 0;

function viewToGrp(v) {
  for (const [g, list] of Object.entries(HUD_GROUPS)) if (list.some(x => x.v === v)) return g;
  return 'super';
}
function syncHudNav(v) {
  const grp = viewToGrp(v);
  $$('#side [data-grp]').forEach(t => t.classList.toggle('active', t.dataset.grp === grp));
  $('#harnessCard')?.classList.toggle('active', grp === 'settings');
  const deck = $('#subDeck');
  const subs = HUD_GROUPS[grp] || [];
  const curSub = subs.find(s => s.v === v);
  if ($('#topCrumb')) {
    const pageTitle = curSub ? curSub.l : (GRP_LABELS[grp] || v);
    $('#topCrumb').innerHTML = `<span data-gohome="1" style="cursor:pointer">工作空间</span><i>/</i><b>${esc(pageTitle)}</b>`;
    const gh = $('#topCrumb [data-gohome]'); if (gh) gh.onclick = () => goView('super');
  }
  if ($('#navBack')) $('#navBack').disabled = _navIdx <= 0;
  if ($('#navFwd')) $('#navFwd').disabled = _navIdx >= _navHist.length - 1;
  if (deck) {
    if (subs.length > 1) {
      deck.classList.remove('hidden');
      deck.innerHTML = subs.map(s => `<a class="sub-pill ${s.v === v ? 'active' : ''}" data-sv="${s.v}">${esc(s.l)}</a>`).join('');
      $$('[data-sv]', deck).forEach(a => a.onclick = () => goView(a.dataset.sv));
    } else {
      deck.classList.add('hidden');
    }
  }
}

function goView(v, fromHistory = false) {
  if (!fromHistory && _navHist[_navIdx] !== v) {
    _navHist = _navHist.slice(0, _navIdx + 1);
    _navHist.push(v);
    _navIdx = _navHist.length - 1;
  }
  S.view = v;
  $$('#mbar [data-mview]').forEach(x => x.classList.toggle('active', x.dataset.mview === v));
  syncHudNav(v);
  $('#side').classList.remove('open');
  $('#mMask').classList.add('hidden');
  if ($('#main')) $('#main').scrollTop = 0;
  window.scrollTo(0, 0);
  render();
}
$$('#side [data-view]').forEach(a => a.onclick = () => goView(a.dataset.view));
if ($('#harnessCard')) $('#harnessCard').onclick = () => goView('settings');
if ($('#navBack')) $('#navBack').onclick = () => { if (_navIdx > 0) { _navIdx--; goView(_navHist[_navIdx], true); } };
if ($('#navFwd')) $('#navFwd').onclick = () => { if (_navIdx < _navHist.length - 1) { _navIdx++; goView(_navHist[_navIdx], true); } };
if ($('#topSearchBtn')) $('#topSearchBtn').onclick = () => openCmdk();
if ($('#sideSearchBtn')) $('#sideSearchBtn').onclick = () => openCmdk();
if ($('#brandHome')) $('#brandHome').onclick = () => goView('today');
if ($('#mCmdk')) $('#mCmdk').onclick = () => openCmdk();
$$('#mbar [data-mview]').forEach(a => a.onclick = () => goView(a.dataset.mview));
if ($('#mMenu')) $('#mMenu').onclick = () => { $('#side').classList.toggle('open'); $('#mMask').classList.toggle('hidden'); };
if ($('#mMask')) $('#mMask').onclick = () => { $('#side').classList.remove('open'); $('#mMask').classList.add('hidden'); };
if ($('#mImp')) $('#mImp').onclick = () => $('#btnImport').click();
if ($('#btnMobile')) $('#btnMobile').onclick = openMobileModal;
syncHudNav(S.view);

/* 极轻全息背景（仅在 holo 深空主题激活时以 ~24fps 运行，其余 5 套主题零 CPU/GPU 占用） */
(function initHoloFx() {
  const cv = $('#holoFx');
  if (!cv) return;
  const ctx = cv.getContext('2d');
  let W = 0, H = 0, mx = 0.5, my = 0.35, t = 0, lastTs = 0;
  const pts = Array.from({length: 22}, () => ({
    x: Math.random(), y: Math.random(),
    vx: (Math.random() - 0.5) * 0.00022, vy: (Math.random() - 0.5) * 0.00022,
    r: 0.9 + Math.random() * 1.4,
    c: Math.random() > 0.6 ? 'rgba(0, 255, 163, 0.55)' : Math.random() > 0.4 ? 'rgba(0, 240, 255, 0.58)' : 'rgba(167, 139, 250, 0.50)',
  }));
  const resize = () => {
    if (document.documentElement.getAttribute('data-theme') !== 'holo') return;
    W = cv.width = window.innerWidth; H = cv.height = window.innerHeight;
  };
  resize(); window.addEventListener('resize', resize, {passive: true});

  function frame(ts) {
    if (!document.hidden && document.documentElement.getAttribute('data-theme') === 'holo') {
      if (!W || !H) resize();
      if (ts - lastTs >= 42) {
        lastTs = ts;
        t += 0.006;
        ctx.clearRect(0, 0, W, H);
        const cx = W * 0.62 + (mx - 0.5) * 32, cy = H * 0.34 + (my - 0.5) * 24;
        [180, 310, 460].forEach((rad, i) => {
          ctx.save();
          ctx.translate(cx, cy);
          ctx.rotate(t * (i % 2 === 0 ? 1 : -0.7) + i);
          ctx.strokeStyle = i === 1 ? 'rgba(167, 139, 250, 0.07)' : 'rgba(0, 240, 255, 0.07)';
          ctx.lineWidth = 1;
          ctx.setLineDash(i === 1 ? [6, 12] : [2, 8]);
          ctx.beginPath(); ctx.arc(0, 0, rad, 0, Math.PI * 2); ctx.stroke();
          ctx.restore();
        });
        for (const p of pts) {
          p.x += p.vx; p.y += p.vy;
          if (p.x < 0 || p.x > 1) p.vx *= -1;
          if (p.y < 0 || p.y > 1) p.vy *= -1;
        }
        for (let i = 0; i < pts.length; i++) {
          const a = pts[i], ax = a.x * W, ay = a.y * H;
          ctx.fillStyle = a.c;
          ctx.beginPath(); ctx.arc(ax, ay, a.r, 0, Math.PI * 2); ctx.fill();
        }
      }
      requestAnimationFrame(frame);
    } else {
      setTimeout(() => requestAnimationFrame(frame), 600);
    }
  }
  requestAnimationFrame(frame);
})();

function openLogPost(it = null) {
  modal(`<div class="row"><h3>登记已发帖</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
    <div class="form" style="margin-top:14px">
      <label>平台</label><select id="lpPlat"><option>X</option><option>小红书</option><option>抖音</option><option>公众号</option><option>视频号</option><option>YouTube</option></select>
      <label>分类</label><select id="lpCat"><option>泛流量</option><option>AI / 工具</option><option>Crypto</option></select>
      <label>标题</label><input type="text" id="lpTitle" value="${esc(it ? it.title.slice(0, 60) : '')}">
      <label>链接（可空）</label><input type="text" id="lpUrl" value="${esc(it ? it.url : '')}">
    </div>
    <div class="row" style="margin-top:16px;justify-content:flex-end"><button class="btn" onclick="closeModal()">取消</button><button class="btn primary" id="lpGo">保存</button></div>`);
  if (it && it.category) $('#lpCat').value = it.category === 'AI' ? 'AI / 工具' : it.category;
  $('#lpGo').onclick = async () => {
    await api('/api/posts', {method: 'POST', body: {item_id: it ? it.id : '', platform: $('#lpPlat').value, category: $('#lpCat').value, title: $('#lpTitle').value, url: $('#lpUrl').value}});
    toast('已登记发帖'); closeModal(); render();
  };
}

async function openMobileModal() {
  const m = await api('/api/mobile');
  const activeUrl = m.public_url || m.lan_url;
  const qr = `https://api.qrserver.com/v1/create-qr-code/?size=180x180&margin=8&data=${encodeURIComponent(activeUrl)}`;
  modal(`<div class="row"><h3>手机端访问（免注册 · 免安装）</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
    <div class="two" style="margin-top:14px">
      <div class="panel" style="text-align:center">
        <div class="muted small" style="margin-bottom:8px">${m.public_url ? '5G / 公网扫码直连' : '同一 Wi-Fi 下相机 / 微信扫码打开'}</div>
        <img src="${qr}" style="width:176px;height:176px;border-radius:8px;border:1px solid var(--border)" onerror="this.style.display='none'">
        <div style="margin-top:10px;font-family:var(--mono);font-size:14px;font-weight:600;word-break:break-all">${esc(activeUrl)}</div>
        <div class="row" style="margin-top:10px;justify-content:center">
          <button class="btn sm" data-copy="${esc(activeUrl)}">复制链接</button>
          <button class="btn sm primary" id="btnTunnel">${m.public_url ? '已开启公网隧道' : '开启 5G 公网临时链接'}</button>
        </div>
      </div>
      <div class="panel">
        <h5>使用说明</h5>
        ${m.tips.map((t, i) => `<p class="small ink2" style="margin:8px 0;line-height:1.65">${i + 1}. ${esc(t)}</p>`).join('')}
      </div>
    </div>`);
  $('#btnTunnel').onclick = async () => {
    const b = $('#btnTunnel'); b.disabled = true; b.textContent = '正在建立加密隧道…';
    try { await api('/api/mobile/tunnel', {method: 'POST'}); openMobileModal(); }
    catch (e) { toast(e.message); b.disabled = false; b.textContent = '开启 5G 公网临时链接'; }
  };
}

$('#btnImport').onclick = () => {
  modal(`<div class="row"><h3>导入推文或网页链接</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
    <p class="muted small" style="margin:6px 0 10px">支持 x.com 推文链接（免 API、免登录）或任意文章链接，每行一条。</p>
    <textarea id="impUrls" rows="5" placeholder="https://x.com/karpathy/status/..."></textarea>
    <div class="row" style="margin-top:12px;justify-content:flex-end"><button class="btn" onclick="closeModal()">取消</button><button class="btn primary" id="impGo">导入</button></div>`);
  $('#impGo').onclick = async () => {
    const urls = $('#impUrls').value.split('\n').map(s => s.trim()).filter(Boolean);
    $('#impGo').disabled = true;
    for (const u of urls) { try { const it = await api('/api/import', {method: 'POST', body: {url: u}}); toast('已导入：' + it.title.slice(0, 36)); } catch (e) { toast(e.message); } }
    closeModal(); S.f.source = 'manual'; goView('feed');
  };
};

/* ---------------- 1. 工作台总控（清晰直观：状态条 → 一框创作 → 3 联雷达 → 今日 3:2:1） ---------------- */
async function renderToday() {
  const [d, wb] = await Promise.all([api('/api/today'), api('/api/workbench').catch(() => ({burst: [], deals: [], warroom: [], products: [], counts: {}}))]);
  const totalT = d.groups.reduce((a, g) => a + g.target, 0), totalD = d.groups.reduce((a, g) => a + g.done, 0);
  const copyReady = d.groups.reduce((a, g) => a + g.picks.slice(0, g.target).filter(p => p.stage !== 'todo').length, 0);
  const cnt = wb.counts || {};
  const llmName = (S.meta && S.meta.status && S.meta.status.llm) || '本机 AI';

  const isColdStart = (d.groups || []).every(g => !(g.picks || []).length) && !(wb.deals_unread || 0) && !(cnt.drafts || 0);

  $('#main').innerHTML = `<div class="page">
    ${isColdStart ? `<div class="st-banner" style="margin-bottom:14px">
      <div class="st-ban-left">
        <div class="st-ban-title">
          <h1>🎉 欢迎使用 TrendOS · 首次启动冷启动向导</h1>
          <p>无需任何 API Key，点击右侧按钮 10 秒自动拉齐：900+ 提示词画廊 · 120 全球 Skill 榜 · 24 官方流量标签 · 470+ TG 频道。</p>
        </div>
      </div>
      <button class="btn primary" id="btnBootstrap">⚡ 一键初始化全部公开数据</button>
    </div>` : ''}
    <!-- 顶部实时健康状态条（4 个可点击核心指标，一眼看清全局） -->
    <div class="sys-strip">
      <div class="sys-pill" data-wgo="settings"><span class="dot on"></span><span>AI 引擎</span><b>${esc(llmName)}</b></div>
      <div class="sys-pill" data-wgo="deals"><span>羊毛未读</span><b style="color:var(--accent-green)">${wb.deals_unread || 0} 条</b></div>
      <div class="sys-pill" data-wgo="drafts"><span>文章工作台</span><b>${cnt.drafts || 0} 篇</b></div>
      <div class="sys-pill" data-wgo="competitors"><span>对标账号与选题</span><b>913 号 · 905 题</b></div>
      <div class="sys-pill" data-wgo="products"><span>小红书选品</span><b>${cnt.products || 0} 件</b></div>
      <span class="spacer"></span>
      <button class="btn sm" id="tRefresh">刷新全网</button>
      <button class="btn sm primary" id="tPrep">一键生成今日文案</button>
    </div>

    <!-- ⚡ 今日 10 分钟出片向导（3 步极简闭环） -->
    <div class="guide3-grid">
      <div class="guide3-card" data-wgo="super">
        <div class="guide3-num">01</div>
        <div>
          <b style="font-size:14px">挑今日必做 3 题</b>
          <div class="small muted" style="margin-top:2px">从 3,200+ 全网选题直选今日最稳爆款</div>
        </div>
      </div>
      <div class="guide3-card" data-wgo="drafts">
        <div class="guide3-num">02</div>
        <div>
          <b style="font-size:14px">8 步流水线一页出稿</b>
          <div class="small muted" style="margin-top:2px">诊断标题 · 多平台成稿 · 去AI味 · 配封面</div>
        </div>
      </div>
      <div class="guide3-card" data-wgo="traffictags">
        <div class="guide3-num">03</div>
        <div>
          <b style="font-size:14px">抄一组官方流量标签</b>
          <div class="small muted" style="margin-top:2px">一键复制抖音 / 小红书官方扶持话题直发</div>
        </div>
      </div>
    </div>

    <!-- 超级创作入口：克制清爽，一框直达 4 大高频创作动作 -->
    <section class="wb-reactor hud-panel">
      <div class="wb-input-wrap" style="margin-bottom:12px">
        <input type="text" class="wb-input" id="wbIn" placeholder="输入任意选题或粘贴网页链接，一键生成：公众号长文 + 5张小红书多图 + X帖 + 抖音口播…">
        <button class="btn primary" id="wbGoPack" style="padding:0 20px;font-weight:700">⚡ 一键生成发布包</button>
        <button class="btn" id="wbGoRewrite" style="padding:0 16px">导入链接</button>
      </div>
      <div class="wb-actions">
        <button class="wb-tool-btn" data-wgo="drafts">📝 文章工作台 & 发布日历</button>
        <button class="wb-tool-btn" data-wgo="cards">🖼️ 小红书多图生成</button>
        <button class="wb-tool-btn" id="wbToWx">📱 公众号排版</button>
        <button class="wb-tool-btn" id="wbToHu">✨ 去 AI 味润色</button>
        <button class="wb-tool-btn" id="wbToRemix">🎨 爆款贴图复刻</button>
        <button class="wb-tool-btn" data-wgo="notify">📡 微信/飞书早报推送</button>
      </div>
    </section>

    <!-- 3 联核心情报雷达（宽屏 3 列均分，不拥挤、一眼扫清重点） -->
    <section class="wb-grid-3">
      <div class="wb-pod spot">
        <div class="wb-pod-head">
          <b><span class="dot on"></span>低粉爆文精选</b>
          <span class="wb-pod-more" data-wgo="burst">全部 →</span>
        </div>
        ${(wb.burst || []).map(it => {
          const t = ((it.extra || {}).zh_title || it.title || '').replace(/^【[^】]+】/, '');
          return `<div class="wb-row" data-id="${esc(it.id)}">
            <span class="wb-row-t" data-act="rewrite" title="${esc(t)}">${esc(t)}</span>
            <span class="wb-badge amber">${it.score}分</span>
            <button class="btn sm ghost" data-act="rewrite">仿写</button>
          </div>`;
        }).join('') || '<div class="muted small">点击右上角「刷新全网」拉取热榜</div>'}
      </div>

      <div class="wb-pod spot">
        <div class="wb-pod-head">
          <b><span class="dot on"></span>羊毛雷达高分榜</b>
          <span class="wb-pod-more" data-wgo="deals">全部 (${wb.deals_unread || 0}) →</span>
        </div>
        ${(wb.deals || []).map(it => `
          <div class="wb-row">
            <a class="wb-row-t" href="${esc(it.url)}" target="_blank" rel="noopener" title="${esc(it.title)}">${esc(it.title_zh || it.title)}</a>
            <span class="wb-badge green">${Number(it.rank_score).toFixed(1)}</span>
            <button class="btn sm ghost" data-wburl="${esc(it.url)}">写爆款</button>
          </div>`).join('') || '<div class="muted small">暂无未读羊毛</div>'}
      </div>

      <div class="wb-pod spot">
        <div class="wb-pod-head">
          <b><span class="dot on"></span>全球作战台高危态势</b>
          <span class="wb-pod-more" data-wgo="warroom">3D 作战台 →</span>
        </div>
        ${(wb.warroom || []).map(ev => `
          <div class="wb-row">
            <span class="wb-badge ${ev.sev >= 4 ? 'red' : 'amber'}">S${ev.sev}</span>
            <a class="wb-row-t" href="${esc(ev.url || '#')}" target="_blank" rel="noopener" title="${esc(ev.title)}">${esc(ev.title)}</a>
            ${ev.url ? `<button class="btn sm ghost" data-wburl="${esc(ev.url)}">写爆款</button>` : ''}
          </div>`).join('') || '<div class="muted small">暂无高危态势</div>'}
      </div>
    </section>

    <div class="progress-strip">
      <span class="small ink2">今日 3:2:1 选题执行进度 <b style="color:var(--ink)">${totalD}/${totalT}</b></span>
      <div class="pbar"><i style="width:${Math.round(totalD / Math.max(1, totalT) * 100)}%"></i></div>
      <span class="small muted">文案就绪 ${copyReady}/${totalT} · 全网在库 ${S.meta.nav.feed} 条 · 待审视频 ${S.meta.nav.review} 条</span>
    </div>

    <div class="lanes">
      ${d.groups.map(g => `<div class="lane">
        <div class="lane-head"><span>${esc(g.cat)}</span><span class="muted small">目标 ${g.target} · 已发 ${g.done}</span></div>
        ${g.picks.length ? g.picks.map((p, i) => {
          const th = realThumbUrl(p);
          const cleanTitle = ((p.extra || {}).zh_title || p.title).replace(/^【[^】]+】/, '');
          const stIdx = {todo: 0, copy: 1, video: 2, posted: 3}[p.stage] ?? 0;
          const cta = p.stage === 'todo' ? `<button class="btn sm primary" data-act="rewrite">写文案</button>`
            : p.stage === 'copy' ? `<button class="btn sm accent" data-tact="shoot">出视频</button><button class="btn sm" data-act="rewrite">看文案</button>`
            : p.stage === 'video' ? `<button class="btn sm primary" data-tact="review">审片</button><button class="btn sm" data-act="logpost">登记已发</button>`
            : `<span class="badge ok">已发布</span>`;
          return `<div class="titem ${i >= g.target ? 'alt' : ''}" data-id="${esc(p.id)}">
            <div class="fmeta"><span>${esc(p.source_label)}</span><span>·</span><span>${ago(p.published_at)}</span><span class="spacer"></span><span class="badge mono">${p.score}分</span></div>
            <div class="titem-top">
              <div class="titem-title" data-act="rewrite">${esc(cleanTitle)}</div>
              ${th ? `<div class="tthumb" data-zoom="${esc(th)}"><img loading="lazy" src="${th}" onerror="this.parentNode.remove()"></div>` : ''}
            </div>
            <div class="row">
              <div class="tsteps">
                <span class="${stIdx > 0 ? 'done' : 'now'}">1.文案</span><span>→</span>
                <span class="${stIdx > 1 ? 'done' : stIdx === 1 ? 'now' : ''}">2.视频</span><span>→</span>
                <span class="${stIdx > 2 ? 'done' : stIdx === 2 ? 'now' : ''}">3.发布</span>
              </div>
              <div class="row" style="gap:4px">${cta}<button class="btn sm ghost" data-act="ignore" title="换一条">换</button></div>
            </div>
          </div>`;
        }).join('') : '<div class="empty">暂无近 24h 选题</div>'}
      </div>`).join('')}
    </div>
  </div>`;

  $('#wbGoPack').onclick = async () => {
    const v = $('#wbIn').value.trim();
    if (!v) return toast('请先输入选题或粘贴网页链接');
    const b = $('#wbGoPack'); b.disabled = true; b.textContent = 'Codex 生成全套中…';
    try {
      const r = await api('/api/publish_pack', {method: 'POST', body: {topic: v}});
      S.art = {mode: 'edit', curId: r.article.id, plat: 'wechat', monthOffset: 0};
      toast(`发布包已生成（${r.engine}）：公众号 + 小红书 + X + 抖音 + 5张多图已就绪！`, 5000);
      goView('drafts');
    } catch (e) { toast('生成失败：' + e.message); b.disabled = false; b.textContent = '⚡ 一键生成发布包'; }
  };
  $('#wbGoRewrite').onclick = async () => {
    const v = $('#wbIn').value.trim();
    if (!v) return toast('请先粘贴推文/文章链接，或输入选题关键词');
    if (/^https?:\/\//i.test(v)) {
      $('#wbGoRewrite').disabled = true; $('#wbGoRewrite').textContent = '导入中…';
      try { const it = await api('/api/import', {method: 'POST', body: {url: v}}); openRewrite(it.id); }
      catch (e) { toast('导入失败：' + e.message); }
      $('#wbGoRewrite').disabled = false; $('#wbGoRewrite').textContent = '导入链接';
    } else {
      $('#wbGoPack').click();
    }
  };
  $('#wbIn').onkeydown = e => { if (e.key === 'Enter') $('#wbGoPack').click(); };
  $('#wbToRemix').onclick = () => { const v = $('#wbIn').value.trim(); if (v) S._remixSeed = v; goView('remix'); };
  $('#wbToHu').onclick = () => { const v = $('#wbIn').value.trim(); if (v) S._huSeed = v; goView('humanize'); };
  $('#wbToWx').onclick = () => { const v = $('#wbIn').value.trim(); if (v) S._wxSeed = {title: v.slice(0, 40), content: v}; goView('wechat'); };

  if ($('#btnBootstrap')) $('#btnBootstrap').onclick = async () => {
    const b = $('#btnBootstrap'); b.disabled = true; b.textContent = '⚡ 正在同步全网公开数据（约 10 秒）…';
    try {
      const r = await api('/api/bootstrap', {method: 'POST'});
      toast(r.msg || '初始化完成！', 5000);
      loadMeta(true); renderToday();
    } catch (e) { toast('初始化失败：' + e.message); b.disabled = false; b.textContent = '⚡ 一键初始化全部公开数据'; }
  };
  $('#tPrep').onclick = async () => {
    const b = $('#tPrep'); b.disabled = true; b.textContent = '生成中…';
    try { const r = await api('/api/today/prepare', {method: 'POST'}); toast(`已生成 ${r.prepared}/${r.total} 条文案`); renderToday(); }
    catch (e) { toast(e.message); b.disabled = false; b.textContent = '一键生成今日文案'; }
  };
  $('#tRefresh').onclick = async () => { await api('/api/refresh', {method: 'POST', body: {preset: 'all'}}); toast('后台刷新中，约 12 秒后更新'); setTimeout(() => S.view === 'today' && renderToday(), 12000); };
  $('#main').onclick = async e => {
    const wg = e.target.closest('[data-wgo]');
    if (wg) return goView(wg.dataset.wgo);
    const wu = e.target.closest('[data-wburl]');
    if (wu) {
      toast('正在导入并生成四轨爆款…');
      try { const it = await api('/api/import', {method: 'POST', body: {url: wu.dataset.wburl}}); openRewrite(it.id); }
      catch (err) { toast('导入失败：' + err.message); }
      return;
    }
    const z = e.target.closest('[data-zoom]');
    if (z) return modal(`<div style="text-align:center"><img src="${z.dataset.zoom}" style="max-width:100%;max-height:80vh;border-radius:8px"></div>`);
    const t = e.target.closest('[data-tact]');
    if (t) {
      const id = t.closest('[data-id]').dataset.id;
      if (t.dataset.tact === 'shoot') {
        const j = await api('/api/jobs', {method: 'POST', body: {item_id: id, priority: 5}});
        const r = await api(`/api/jobs/${j.id}/run`, {method: 'POST'});
        toast(r.msg + '，稍后在「视频审发台」查看');
      } else { S.jobTab = 'review'; goView('review'); }
      return;
    }
    const b = e.target.closest('[data-act]');
    if (!b) return;
    await itemAction(b.closest('[data-id]'), b.dataset.act, b);
    if (b.dataset.act === 'ignore') renderToday();
  };
  const obs = new MutationObserver(() => { if ($('#modal').classList.contains('hidden') && S.view === 'today') { obs.disconnect(); renderToday(); } });
  obs.observe($('#modal'), {attributes: true, attributeFilter: ['class']});
}

/* ---------------- 2. 热点广场 / 神评抢位 / 收藏基因库 (Compact Editorial Rows) ---------------- */
function feedRow(it, mode = 'feed') {
  const m = it.metrics || {}, ex = it.extra || {};
  const th = realThumbUrl(it);
  const cleanTitle = it.title.replace(/^【[^】]+】/, '');
  const metric = it.source.startsWith('x_') || (it.source === 'manual' && it.id.startsWith('x:'))
    ? `${fnum(m.likes)} 赞 · ${fnum(m.rts)} 转 · ${fnum(m.replies)} 评`
    : m.stars !== undefined ? `${fnum(m.stars)} Stars${m.stars_today ? ' · 今日 +' + fnum(m.stars_today) : ''}`
    : `热度 ${fnum(it.heat)}${m.rank ? ' · #' + m.rank : ''}`;
  const summary = it.content && it.content !== it.title ? it.content.slice(0, 110) : '';
  return `<div class="frow" data-id="${esc(it.id)}">
    <div class="fmain">
      <div class="fmeta">
        <span class="fsrc">${esc(it.source_label)}</span>
        ${it.author && it.author !== it.source_label ? `<span>@${esc(it.author)}</span>` : ''}
        <span>·</span><span>${ago(it.published_at)}</span>
        <span>·</span><span>${metric}</span>
        ${(ex.cluster_count || 1) > 1 ? `<span class="badge warn">${ex.cluster_count} 平台同热</span>` : ''}
        ${it.has_rewrite ? `<span class="badge ok">已写文案</span>` : ''}
      </div>
      ${ex.zh_title ? `<div class="ftitle" data-act="rewrite">${esc(ex.zh_title)}</div><div class="fsub">${esc(cleanTitle)}</div>`
        : `<div class="ftitle" data-act="rewrite">${esc(cleanTitle)}</div>${summary ? `<div class="fsub">${esc(summary)}</div>` : ''}`}
      <div class="ffoot">
        <span class="badge">${esc(it.category)}</span>
        <span class="badge mono ${it.score >= 78 ? 'ok' : ''}">流量分 ${it.score}</span>
        <div class="factions">
          ${mode === 'hunt'
            ? `<button class="btn sm primary" data-act="comments">生成神评</button>`
            : `<button class="btn sm primary" data-act="rewrite">写四轨文案</button>`}
          <button class="btn sm" data-act="wx">写公众号</button>
          <button class="btn sm" data-act="shoot">拍视频</button>
          <button class="btn sm ghost" data-act="star">${it.status === 'starred' ? '已收藏' : '收藏'}</button>
          <a class="btn sm ghost" href="${esc(it.url)}" target="_blank">原帖 ↗</a>
          <button class="btn sm ghost" data-act="ignore">忽略</button>
        </div>
      </div>
    </div>
    ${th ? `<div class="fthumb" data-zoom="${esc(th)}"><img loading="lazy" src="${th}" onload="_checkThumb(this)" onerror="this.parentNode.remove()"></div>` : ''}
  </div>`;
}

async function itemAction(el, act, btn) {
  if (!el) return;
  const id = el.dataset.id;
  if (act === 'rewrite') return openRewrite(id);
  if (act === 'comments') return openComments(id);
  if (act === 'wx') { const it = await api(`/api/items/${encodeURIComponent(id)}/detail`); S._wxSeed = it; return goView('wechat'); }
  if (act === 'shoot') { await api('/api/jobs', {method: 'POST', body: {item_id: id, priority: 1}}); toast('已加入视频队列'); loadMeta(); return; }
  if (act === 'visual') { btn.disabled = true; try { const r = await api(`/api/items/${encodeURIComponent(id)}/visual`, {method: 'POST'}); toast(`已抓取配图（${r.method}）`); render(); } catch (e) { toast(e.message); btn.disabled = false; } return; }
  if (act === 'star') { const on = btn.textContent.includes('已'); await api(`/api/items/${encodeURIComponent(id)}/status`, {method: 'POST', body: {status: on ? 'new' : 'starred'}}); btn.textContent = on ? '收藏' : '已收藏'; loadMeta(); return; }
  if (act === 'logpost') { const it = await api(`/api/items/${encodeURIComponent(id)}/detail`); return openLogPost(it); }
  if (act === 'ignore') { await api(`/api/items/${encodeURIComponent(id)}/status`, {method: 'POST', body: {status: 'ignored'}}); el.remove(); return; }
}

async function renderFeed(mode) {
  const m = S.meta, f = S.f;
  const isHunt = mode === 'hunt', isStar = mode === 'starred';
  const titles = {feed: ['热点广场', '多平台实时热榜聚合，紧凑列表扫屏，点击标题直接改写'], hunt: ['神评抢位', '针对高互动 X 推文快速生成 5 种角度回复'], starred: ['收藏基因库', '收藏的优质样本会自动作为风格参考注入 AI 改写']}[mode];
  const srcs = (isHunt ? m.sources.filter(s => s.group === 'x' || s.name === 'manual') : m.sources).filter(s => s.count > 0 || s.name === f.source);
  $('#main').innerHTML = `<div class="page">
    <div class="page-head">
      <div><h1>${titles[0]}</h1><p>${titles[1]}</p></div>
      ${!isStar ? `<div class="row">
        <button class="btn sm" id="btnTranslate">翻译英文标题</button>
        <button class="btn sm primary" id="btnScanAll">刷新全部热榜</button>
      </div>` : ''}
    </div>

    <div class="toolbar">
      <div class="seg" id="catTabs">${['', '泛流量', 'AI / 工具', 'Crypto'].map(c => `<span class="${f.cat === c ? 'active' : ''}" data-cat="${c}">${c || '全部'}${c && m.categories[c] ? ' ' + m.categories[c] : ''}</span>`).join('')}</div>
      <span class="spacer"></span>
      <select id="fSort"><option value="score">按流量分</option><option value="new">按最新</option><option value="heat">按原榜热度</option></select>
      <select id="fHours"><option value="6">6 小时内</option><option value="24">24 小时内</option><option value="72">3 天内</option><option value="0">全部时间</option></select>
      <input type="text" id="fQ" placeholder="搜索关键词…" style="width:170px">
    </div>

    <div class="pills" id="srcBar">
      <span class="pill ${!f.source ? 'active' : ''}" data-src="">全部<span class="c">${srcs.reduce((a, s) => a + s.count, 0)}</span></span>
      ${srcs.map(s => `<span class="pill ${f.source === s.name ? 'active' : ''}" data-src="${s.name}">${esc(s.label)}<span class="c">${s.count}</span></span>`).join('')}
    </div>

    <div class="feed-box" id="listBox"><div class="empty">加载中…</div></div>
  </div>`;

  $('#fSort').value = f.sort; $('#fHours').value = f.hours; $('#fQ').value = f.q;
  $('#fSort').onchange = e => { f.sort = e.target.value; loadList(mode); };
  $('#fHours').onchange = e => { f.hours = +e.target.value; loadList(mode); };
  let tm; $('#fQ').oninput = e => { clearTimeout(tm); tm = setTimeout(() => { f.q = e.target.value; loadList(mode); }, 260); };
  $$('#catTabs span').forEach(t => t.onclick = () => { f.cat = t.dataset.cat; renderFeed(mode); });
  $$('#srcBar .pill').forEach(p => p.onclick = () => { f.source = p.dataset.src; renderFeed(mode); });
  if ($('#btnScanAll')) $('#btnScanAll').onclick = async () => { toast('后台刷新中…'); await api('/api/refresh', {method: 'POST', body: {preset: isHunt ? 'x' : 'all'}}); setTimeout(() => S.view === mode && renderFeed(mode), 8000); };
  if ($('#btnTranslate')) $('#btnTranslate').onclick = async () => {
    const b = $('#btnTranslate'); b.disabled = true; b.textContent = '翻译中…';
    try { const r = await api('/api/translate_batch', {method: 'POST', body: {limit: 12}}); toast(`已翻译 ${r.translated} 条标题`); loadList(mode); } catch (e) { toast(e.message); }
    b.disabled = false; b.textContent = '翻译英文标题';
  };
  $('#listBox').onclick = e => {
    const z = e.target.closest('[data-zoom]');
    if (z) return modal(`<div style="text-align:center"><img src="${z.dataset.zoom}" style="max-width:100%;max-height:82vh;border-radius:8px"></div>`);
    const b = e.target.closest('[data-act]');
    if (b) itemAction(b.closest('[data-id]'), b.dataset.act, b);
  };
  loadList(mode);
}

async function loadList(mode) {
  const f = S.f;
  const p = new URLSearchParams({...f, status: mode === 'starred' ? 'starred' : ''});
  if (mode === 'starred') p.set('hours', 0);
  if (mode === 'hunt' && f.hours === 24) p.set('hours', 168);
  let rows = await api('/api/items?' + p);
  if (mode === 'hunt' && !f.source) rows = rows.filter(r => r.source.startsWith('x_') || r.id.startsWith('x:'));
  $('#listBox').innerHTML = rows.length ? rows.map(r => feedRow(r, mode)).join('') : `<div class="empty">${mode === 'starred' ? '尚未收藏样本。<button class="btn sm primary" id="btnAutoStar" style="margin-left:8px">导入前 6 条高分样本</button>' : '暂无匹配内容'}</div>`;
  if ($('#btnAutoStar')) $('#btnAutoStar').onclick = async () => {
    const top = await api('/api/items?sort=score&limit=6&hours=72');
    for (const it of top) await api(`/api/items/${encodeURIComponent(it.id)}/status`, {method: 'POST', body: {status: 'starred'}});
    render();
  };
}

/* ---------------- Rewrite & Comments Modal ---------------- */
function trackPanel(title, text, extra = '') {
  return `<div class="panel"><h5><span>${title}</span><button class="btn sm" data-copy="${esc(text)}">复制</button></h5><div class="pre">${esc(text)}</div>${extra}</div>`;
}
async function openRewrite(id, force = 0) {
  const seq = (S._rwSeq = (S._rwSeq || 0) + 1);
  modal(`<div class="row"><h3>生成四轨文案</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div><div class="empty">正在撰写四平台文案…</div>`);
  try {
    const [it, r] = await Promise.all([api(`/api/items/${encodeURIComponent(id)}/detail`), api(`/api/items/${encodeURIComponent(id)}/rewrite?force=${force}`, {method: 'POST'})]);
    if ($('#modal').classList.contains('hidden') || S._rwSeq !== seq) return;
    modal(`<div class="row" style="flex-wrap:wrap"><h3>${esc(it.title.replace(/^【[^】]+】/, '').slice(0, 56))}</h3>
      <div class="row" style="flex-wrap:wrap">
        <button class="btn sm" id="rwAgain">重写</button>
        <button class="btn sm" id="rwHu">去 AI 味</button>
        <button class="btn sm accent" id="rwShoot">生成三画幅视频</button>
        <button class="btn sm ghost" onclick="closeModal()">关闭</button>
      </div></div>
      ${scoreDimsHtml(it.score_detail)}
      <div class="callout" style="margin:10px 0 14px"><b>前 3 秒钩子：</b>${esc(r.hook)}<div class="muted small" style="margin-top:3px">封面字：${esc(r.cover_text || '')} · 画面建议：${esc(r.keyframe || '')}</div></div>
      <div class="two">
        ${trackPanel('X 主帖（无外链）', r.x_main, `<div class="row muted small" style="margin-top:10px;padding-top:8px;border-top:1px dashed var(--border)"><span style="flex:1;min-width:0;word-break:break-all">二楼链接：${esc(r.x_reply)}</span><button class="btn sm" data-copy="${esc(r.x_reply)}">复制</button></div>`)}
        ${trackPanel('小红书标题与正文', (r.xhs_title || '') + '\n\n' + (r.xhs_body || ''))}
        ${trackPanel('抖音 60s 口播稿', (r.douyin_title || '') + '\n\n' + (r.douyin_script || ''))}
        ${trackPanel('视频号 / YouTube', (r.yt_title || '') + '\n\n' + (r.yt_desc || ''))}
      </div>`);
    $('#rwAgain').onclick = () => openRewrite(id, 1);
    $('#rwHu').onclick = () => { S._huSeed = (r.xhs_body || r.x_main || ''); closeModal(); goView('humanize'); };
    $('#rwShoot').onclick = async () => { const j = await api('/api/jobs', {method: 'POST', body: {item_id: id, priority: 5}}); await api(`/api/jobs/${j.id}/run`, {method: 'POST'}); toast('已开始合成视频，稍后在「视频审发台」查看'); closeModal(); loadMeta(); };
  } catch (e) { if (!$('#modal').classList.contains('hidden') && S._rwSeq === seq) modal(`<div class="row"><h3>生成失败</h3><button class="btn sm" onclick="closeModal()">关闭</button></div><p class="ink2">${esc(e.message)}</p>`); }
}

async function openComments(id, force = 0) {
  modal(`<div class="row"><h3>生成神评候选</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div><div class="empty">生成中…</div>`);
  try {
    const [it, r] = await Promise.all([api(`/api/items/${encodeURIComponent(id)}/detail`), api(`/api/items/${encodeURIComponent(id)}/comments?force=${force}`, {method: 'POST'})]);
    modal(`<div class="row"><h3>神评抢位候选</h3><div class="row"><button class="btn sm" id="cmAgain">换一批</button><a class="btn sm primary" href="${esc(it.url)}" target="_blank">打开原帖 ↗</a><button class="btn sm ghost" onclick="closeModal()">关闭</button></div></div>
      <div class="callout" style="margin:12px 0">${esc(it.content)}</div>
      <div class="two">${(r.comments || []).map(c => trackPanel(c.style, c.text)).join('')}</div>`);
    $('#cmAgain').onclick = () => openComments(id, 1);
  } catch (e) { modal(`<p>${esc(e.message)}</p>`); }
}
document.addEventListener('click', e => { const c = e.target.closest('[data-copy]'); if (c) copy(c.dataset.copy); });

/* ---------------- 3. 低粉爆文榜（专攻 小红书 · 抖音 高爆发选题） ---------------- */
async function renderBurst() {
  const bf = S.burst;
  const data = await api('/api/burst?' + new URLSearchParams(bf));
  const pc = data.plat_counts || {};
  $('#main').innerHTML = `<div class="page">
    <div class="page-head">
      <div><h1>低粉爆文 · 小红书 & 抖音</h1><p>聚焦小红书笔记与抖音短视频的高倍率黑马选题 · 爆发倍率 = 本篇热度 ÷ 赛道基线</p></div>
      <div class="row">
        <button class="btn sm primary" id="bOcMine">⚡ OpenCLI 深度挖红抖</button>
        <button class="btn sm" id="bRefreshCn">刷新红抖热榜</button>
        <a class="btn sm" href="/api/burst/csv?platform=${encodeURIComponent(bf.platform)}&subcat=${encodeURIComponent(bf.subcat)}&q=${encodeURIComponent(bf.q)}" download>导出 CSV</a>
      </div>
    </div>

    <div class="toolbar">
      <div class="seg" id="bPlats">
        <span class="${bf.platform === 'xhs_dy' ? 'active' : ''}" data-bp="xhs_dy">小红书 + 抖音</span>
        <span class="${bf.platform === 'xhs' ? 'active' : ''}" data-bp="xhs">仅小红书${pc.xhs ? ' ' + pc.xhs : ''}</span>
        <span class="${bf.platform === 'douyin' ? 'active' : ''}" data-bp="douyin">仅抖音${pc.douyin ? ' ' + pc.douyin : ''}</span>
        <span class="${bf.platform === 'all' ? 'active' : ''}" data-bp="all">全网对比</span>
      </div>
      <input type="text" id="bQ" value="${esc(bf.q)}" placeholder="筛选已有爆文…" style="width:180px">
      <select id="bSort"><option value="burst">按爆发倍率</option><option value="score">按流量分</option><option value="new">按最新</option></select>
      <span class="spacer"></span>
      <input type="text" id="bMineKw" placeholder="输入赛道词挖爆款（如：副业 / 减脂 / 穿搭）" style="width:240px">
      <button class="btn sm primary" id="bMineBtn">实时挖低粉爆文</button>
    </div>

    <div class="pills" id="bCats">
      <span class="pill ${!bf.subcat ? 'active' : ''}" data-bc="">全部领域<span class="c">${data.all_total}</span></span>
      ${data.categories.map(c => `<span class="pill ${bf.subcat === c.name ? 'active' : ''}" data-bc="${esc(c.name)}">${esc(c.name)}<span class="c">${c.count}</span></span>`).join('')}
    </div>

    <div class="feed-box" id="bList">${data.items.map((it, idx) => {
      const isXhs = it.source.startsWith('xhs');
      const pBadge = isXhs
        ? `<span class="badge danger" style="border:1px solid rgba(255,94,122,.35)">小红书</span>`
        : it.source.startsWith('douyin')
        ? `<span class="badge ok">抖音</span>`
        : `<span class="badge">${esc(it.source_label)}</span>`;
      const th = realThumbUrl(it);
      return `<div class="frow" data-id="${esc(it.id)}" style="align-items:center">
        <div class="rank-num ${idx < 3 ? 'top' : ''}">${idx + 1}</div>
        <div class="fmain">
          <div class="ftitle" data-bact="rewrite">${esc(((it.extra || {}).zh_title || it.title).replace(/^【[^】]+】/, ''))}</div>
          <div class="fmeta">
            ${pBadge}
            <span>${esc(it.subcat)}</span>
            ${it.author && it.author !== it.source_label ? `<span>@${esc(it.author)}</span>` : ''}
            <span>${it.metrics && it.metrics.likes ? fnum(it.metrics.likes) + ' 赞' : '热度 ' + fnum(it.heat)}</span>
            <span>${ago(it.published_at)}</span>
          </div>
        </div>
        ${th ? `<div class="fthumb" data-zoom="${esc(th)}"><img loading="lazy" src="${th}" onload="_checkThumb(this)" onerror="this.parentNode.remove()"></div>` : `<div class="flame-box">${FLAME_SVG}</div>`}
        <div class="factions">
          <button class="btn sm primary" data-bact="rewrite">${isXhs ? '仿写小红书' : '写口播/图文'}</button>
          <button class="btn sm" data-bact="remix">做同款贴图</button>
          <a class="btn sm ghost" href="${esc(it.url)}" target="_blank">原帖 ↗</a>
        </div>
        <span class="burst-pill">${FLAME_SVG}${it.burst}× 爆发</span>
      </div>`;
    }).join('') || '<div class="empty">当前筛选暂无数据，可点右上角「刷新红抖热榜」或输入赛道词实时挖掘</div>'}</div>
  </div>`;

  $('#bSort').value = bf.sort;
  $$('#bPlats span').forEach(s => s.onclick = () => { bf.platform = s.dataset.bp; renderBurst(); });
  let tm; $('#bQ').oninput = e => { clearTimeout(tm); tm = setTimeout(() => { bf.q = e.target.value; renderBurst(); }, 250); };
  $('#bSort').onchange = e => { bf.sort = e.target.value; renderBurst(); };
  $$('#bCats [data-bc]').forEach(el => el.onclick = () => { bf.subcat = el.dataset.bc; renderBurst(); });
  $('#bOcMine').onclick = () => {
    modal(`<div class="row"><h3>⚡ OpenCLI 深度挖掘真实爆文</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
      <p class="muted small" style="margin:6px 0 12px">复用你本机 Chrome 已登录态，直接抓小红书 / 抖音 / X 的真实高赞笔记与互动数据（需 Chrome 已安装 OpenCLI 桥接插件）。</p>
      <div class="form">
        <label>目标平台</label><select id="ocbPlat"><option value="xiaohongshu">小红书</option><option value="douyin">抖音</option><option value="twitter">X / Twitter</option></select>
        <label>赛道关键词</label><input type="text" id="ocbQ" value="${esc(bf.q || 'AI 效率工具')}" placeholder="例如：AI 工具 / 副业变现 / 独立开发">
      </div>
      <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn" onclick="closeModal()">取消</button><button class="btn primary" id="ocbGo">开始深度挖掘</button></div>`);
    $('#ocbGo').onclick = async () => {
      const b = $('#ocbGo'); b.disabled = true; b.textContent = 'OpenCLI 采集中…';
      try {
        const r = await api('/api/opencli/burst', {method: 'POST', body: {platform: $('#ocbPlat').value, query: $('#ocbQ').value}});
        toast(r.ok ? r.msg : (r.err || '采集失败'), 5000);
        if (r.ok) { closeModal(); renderBurst(); }
      } catch (e) { toast(e.message); }
      b.disabled = false; b.textContent = '开始深度挖掘';
    };
  };
  $('#bRefreshCn').onclick = async () => {
    $('#bRefreshCn').disabled = true; toast('正在刷新小红书与抖音最新榜单…');
    await api('/api/refresh', {method: 'POST', body: {sources: ['xhs_hot', 'douyin_hot'], background: false}});
    renderBurst();
  };
  $('#bMineBtn').onclick = async () => {
    const kw = $('#bMineKw').value.trim(); if (!kw) return toast('请先输入赛道关键词');
    $('#bMineBtn').disabled = true; $('#bMineBtn').textContent = '挖掘中…';
    try {
      const r = await api('/api/burst/mine', {method: 'POST', body: {keyword: kw}});
      toast(`挖掘完成：新增 ${r.total} 条（小红书 ${r.xhs} · 抖音 ${r.douyin}）`);
      renderBurst(); loadMeta();
    } catch (e) { toast(e.message); }
    $('#bMineBtn').disabled = false; $('#bMineBtn').textContent = '实时挖低粉爆文';
  };
  $('#bList').onclick = e => {
    const z = e.target.closest('[data-zoom]');
    if (z) return modal(`<div style="text-align:center"><img src="${z.dataset.zoom}" style="max-width:100%;max-height:82vh;border-radius:8px"></div>`);
    const b = e.target.closest('[data-bact]'); if (!b) return;
    const id = b.closest('[data-id]').dataset.id;
    const it = data.items.find(x => x.id === id);
    if (b.dataset.bact === 'rewrite') return openRewrite(id);
    if (b.dataset.bact === 'remix') { S.remix.topic = it.title.replace(/^【[^】]+】/, ''); goView('remix'); }
  };
}

/* ---------------- 4. 爆款贴图复刻 (Reference -> Original) ---------------- */
async function renderRemix() {
  const rx = S.remix;
  $('#main').innerHTML = `<div class="page">
    <div class="studio">
      <div class="panel">
        <div class="muted small" style="letter-spacing:0.06em">REFERENCE → ORIGINAL</div>
        <h2 style="margin:6px 0 8px;font-size:22px;font-weight:650;line-height:1.3">拆结构，<br>不复制画面。</h2>
        <p class="ink2 small" style="margin:0 0 14px">上传对标贴图，只分析构图、信息层级与钩子，不会把原图或原文案放进你的成品。</p>
        <div class="dropzone" id="rxDrop">
          <input type="file" id="rxFile" accept="image/*" class="hidden">
          <div style="font-size:20px;color:var(--ink-2)">＋</div>
          <div style="font-weight:550;margin-top:4px">${rx.img ? '点击更换对标图' : '选择对标贴图（也可留空直接填主题）'}</div>
          <div class="muted small">仅用于提取版式比例与主色调</div>
          ${rx.img ? `<img src="${rx.img}">` : ''}
        </div>
        <div style="margin-top:14px">
          <label class="small ink2">你想做的新主题</label>
          <textarea id="rxTopic" rows="3" style="margin-top:6px" placeholder="例如：同样讲职场成长，但换成新人第一次做述职的角度">${esc(rx.topic || '')}</textarea>
        </div>
        <button class="btn primary block" id="rxAnalyze" style="margin-top:12px">拆解结构并生成翻新方向</button>
      </div>
      <div class="panel" id="rxRight"></div>
    </div>
  </div>`;

  const paintRight = () => {
    const box = $('#rxRight');
    if (!rx.data) {
      box.innerHTML = `<div style="padding:36px 20px;text-align:center">
        <div class="muted small">复刻工作流</div>
        <h2 style="margin:8px 0;font-weight:650;font-size:21px">先看懂它为什么让人停下来，<br>再做一张真正属于你的图。</h2>
        <p class="muted small">依次产出结构拆解、三种翻新方向、原创成图与配文。</p>
        <div class="stepcards">
          <div class="stepcard"><b>01</b>上传对标图</div>
          <div class="stepcard"><b>02</b>拆解结构</div>
          <div class="stepcard"><b>03</b>选择翻新方向</div>
          <div class="stepcard"><b>04</b>生成原创图</div>
        </div></div>`;
      return;
    }
    const st = rx.data.structure || {}, dirs = rx.data.directions || [];
    box.innerHTML = `
      <h4>02 结构拆解</h4>
      <div class="callout" style="margin-bottom:16px">
        <div><b>停留原因：</b>${esc(st.why_stop)}</div>
        <div class="muted small" style="margin-top:4px">${esc(st.hook_type)} · ${esc(st.layout)}</div>
      </div>
      <div class="row" style="margin-bottom:10px">
        <h4 style="margin:0">03 选择翻新方向</h4>
        <div class="row">
          <select id="rxStyle"><option value="mint">翡翠浅底</option><option value="editorial">极简杂志白</option><option value="warm">暖杏干货</option><option value="cyber">深色高对比</option></select>
          <select id="rxRatio"><option value="3:4">3:4 竖版</option><option value="1:1">1:1 方图</option><option value="16:9">16:9 横版</option></select>
        </div>
      </div>
      ${dirs.map((dr, i) => `<div style="border:1px solid var(--border);border-radius:8px;padding:12px 14px;margin-bottom:10px">
        <div class="row"><b>0${i + 1} · ${esc(dr.name)}</b><button class="btn sm primary" data-rxgen="${i}">生成原创图</button></div>
        <div class="ink2 small" style="margin:3px 0 6px">${esc(dr.angle)}</div>
        <div style="font-weight:600;margin-bottom:4px">${esc(dr.headline)} <span class="muted small">${esc(dr.subhead || '')}</span></div>
        <div class="small ink2">${(dr.points || []).map((pt, k) => `<div>${k + 1}. ${esc(pt)}</div>`).join('')}</div>
      </div>`).join('')}
      <div id="rxOut"></div>`;
    $$('[data-rxgen]').forEach(btn => btn.onclick = async () => {
      const dr = dirs[+btn.dataset.rxgen];
      btn.disabled = true; btn.textContent = '渲染中…';
      try {
        const r = await api('/api/remix/render', {method: 'POST', body: {direction: dr, style: $('#rxStyle').value, ratio: $('#rxRatio').value}});
        $('#rxOut').innerHTML = `<div style="margin-top:14px;padding-top:14px;border-top:1px solid var(--border);text-align:center">
          <div class="row" style="margin-bottom:10px"><b>04 原创成图</b><div class="row"><button class="btn sm" data-copy="${esc(dr.caption || '')}">复制配文</button><a class="btn sm primary" href="${r.image}" download>下载 PNG</a></div></div>
          <img src="${r.image}" style="max-width:340px;width:100%;border-radius:8px;border:1px solid var(--border)"></div>`;
      } catch (e) { toast(e.message); }
      btn.disabled = false; btn.textContent = '生成原创图';
    });
  };
  paintRight();

  $('#rxDrop').onclick = () => $('#rxFile').click();
  $('#rxFile').onchange = e => {
    const f = e.target.files[0]; if (!f) return;
    const rd = new FileReader(); rd.onload = () => { rx.img = rd.result; renderRemix(); }; rd.readAsDataURL(f);
  };
  $('#rxAnalyze').onclick = async () => {
    rx.topic = $('#rxTopic').value.trim();
    $('#rxAnalyze').disabled = true; $('#rxAnalyze').textContent = '拆解中…';
    try { rx.data = await api('/api/remix/analyze', {method: 'POST', body: {image: rx.img, topic: rx.topic}}); paintRight(); }
    catch (e) { toast(e.message); }
    $('#rxAnalyze').disabled = false; $('#rxAnalyze').textContent = '拆解结构并生成翻新方向';
  };
}

/* ---------------- 5. 去 AI 味 ---------------- */
async function renderHumanize() {
  const seed = S._huSeed || ''; S._huSeed = '';
  $('#main').innerHTML = `<div class="page">
    <div class="page-head">
      <div><h1>去 AI 味</h1><p>清理「首先、其次、综上所述、赋能、闭环」等机器套话，按真实人类语感重写</p></div>
      <div class="row">
        <select id="huStyle"><option value="wechat">公众号专栏口吻</option><option value="xhs">小红书真实分享</option><option value="zhihu">知乎直白干货</option><option value="x">X 短句锐评</option></select>
        <select id="huInt"><option value="medium">中度重写</option><option value="light">轻度润色</option><option value="heavy">深度重构</option></select>
        <button class="btn primary" id="huGo">开始去 AI 味</button>
      </div>
    </div>
    <div class="two">
      <div class="panel">
        <h5><span>输入原文</span><button class="btn sm ghost" id="huDemo">填入示例</button></h5>
        <textarea id="huIn" rows="16" placeholder="粘贴需要去 AI 味的段落或文章…">${esc(seed)}</textarea>
      </div>
      <div class="panel" id="huOut">
        <h5>改写结果</h5>
        <div class="empty">在左侧粘贴文本后点击右上角「开始去 AI 味」</div>
      </div>
    </div>
  </div>`;
  $('#huDemo').onclick = () => { $('#huIn').value = '在当今人工智能飞速发展的时代，值得注意的是，开源工具正在以前所未有的方式赋能个人创作者。首先，它打破了信息壁垒；其次，它形成了高效的内容生产闭环；最后，从底层逻辑来看，这是一把双刃剑。综上所述，谁能掌握这个抓手，谁就能赢得未来。'; };
  $('#huGo').onclick = async () => {
    const text = $('#huIn').value.trim(); if (!text) return toast('请先输入文本');
    $('#huGo').disabled = true; $('#huGo').textContent = '改写中…';
    try {
      const r = await api('/api/humanize', {method: 'POST', body: {text, style: $('#huStyle').value, intensity: $('#huInt').value}});
      $('#huOut').innerHTML = `
        <h5><span>改写结果</span><button class="btn sm primary" data-copy="${esc(r.rewritten)}">复制全文</button></h5>
        <div class="row" style="justify-content:flex-start;margin-bottom:10px">
          <span class="badge warn">改前 AI 味 ${r.before.score} 分</span><span>→</span><span class="badge ok">改后 ${r.after.score} 分</span>
          ${r.before.hits.map(h => `<span class="badge">${esc(h)}</span>`).join('')}
        </div>
        <div class="pre">${esc(r.rewritten)}</div>`;
    } catch (e) { toast(e.message); }
    $('#huGo').disabled = false; $('#huGo').textContent = '开始去 AI 味';
  };
}

/* ---------------- 6. 公众号排版（真机手机框 + 快捷插入栏 + 6 色盘 + 爆款标题器） ---------------- */
const WX_SWATCHES = [
  ['emerald', '翡翠极简', '#0f766e'],
  ['tech', '深海科技', '#1d4ed8'],
  ['ink', '杂志黑金', '#18181b'],
  ['warm', '暖珀干货', '#c2410c'],
  ['violet', '紫霞数字', '#6d28d9'],
  ['crimson', '朱砂人文', '#be123c'],
];
async function renderWechat() {
  const seed = S._wxSeed; S._wxSeed = null;
  let theme = S._wxTheme || 'emerald', fsize = S._wxFs || 15, wide = false, footCard = true;
  const initMd = seed
    ? `# ${seed.title.replace(/^【[^】]+】/, '')}\n\n> 来源：${seed.source_label} · 核心导语写在这里\n\n## 01 事件核心脉络\n\n${seed.content || seed.title}\n\n## 02 为什么这件事值得关注\n\n点上方「AI 扩写长文」，自动生成 1000 字 ==去 AI 味深度好文== 并实时渲染排版。`
    : `# 普通人拉开差距最快的方式：先跑通最小闭环\n\n> 别把时间耗在准备阶段，粗糙的开始胜过完美的空想。\n\n## 01 为什么 90% 的计划都死在第一步\n\n很多人一上来就想搭一套完美系统，结果工具装了一堆，一篇文章都没发出去。真正厉害的创作者，往往先把 **最小可行动作** 跑起来。\n\n==完成比完美值钱十倍，反馈比空想真实百倍。==\n\n## 02 可直接照抄的三步执行清单\n\n1. **每天固定 30 分钟扫选题**：只挑爆发倍率最高的那一条，不纠结。\n2. **用自己的话讲清楚一个痛点**：删掉套话，留真话和细节。\n3. **发出去看真实数据反馈**：哪个角度互动高，就继续深挖。\n\n---\n\n## 03 写在最后\n\n工具永远只是放大器，真正决定上限的是你按下发布键的次数。`;

  $('#main').innerHTML = `<div class="page">
    <div class="page-head">
      <div><h1>公众号排版工作台</h1><p>左侧 Markdown 沉浸写作，右侧 390px 微信手机真机预览，一键复制富文本直接粘进公众号后台</p></div>
      <div class="row">
        <div class="wx-swatches" id="wxSwatches">
          ${WX_SWATCHES.map(([k, n, c]) => `<span class="wx-dot ${theme === k ? 'active' : ''}" data-wxt="${k}" title="${n}" style="background:${c}"></span>`).join('')}
        </div>
        <select id="wxFs"><option value="14">紧凑 14px</option><option value="15" selected>标准 15px</option><option value="16">舒朗 16px</option></select>
        <div class="seg" id="wxViewSeg"><span class="active" data-w="0">手机视图</span><span data-w="1">宽屏</span></div>
        <button class="btn" id="wxPushDraft" title="需在系统设置填公众号 AppID/AppSecret">🚀 直推微信草稿箱</button>
        <button class="btn primary" id="wxCopy">复制富文本（粘公众号）</button>
      </div>
    </div>

    <div class="toolbar">
      <input type="text" id="wxTopic" value="${esc(seed ? seed.title.replace(/^【[^】]+】/, '') : '')}" placeholder="输入文章主题，选 7 套写作骨架一键起稿，或诊断标题点击率…" style="flex:1;min-width:240px">
      <button class="btn sm" id="wxFw">📐 7套写作骨架</button>
      <button class="btn sm" id="wxDiag">🎯 诊断标题</button>
      <button class="btn sm" id="wxTitles">起 5 个爆款标题</button>
      <button class="btn sm primary" id="wxWrite">AI 扩写长文</button>
    </div>
    <div id="wxTitleBar" class="hidden" style="margin-bottom:12px"></div>

    <div class="wx-grid" id="wxGrid">
      <div class="panel">
        <div class="wx-bar" id="wxSnips">
          <button class="btn sm ghost" data-ins="\n## 01 小节标题\n">H2 编号节</button>
          <button class="btn sm ghost" data-ins="\n> 这里写一句金句导语\n">引用金句</button>
          <button class="btn sm ghost" data-wrap="**">加粗</button>
          <button class="btn sm ghost" data-wrap="==">荧光高亮</button>
          <button class="btn sm ghost" data-ins="\n1. 第一点\n2. 第二点\n">编号列表</button>
          <button class="btn sm ghost" data-ins="\n---\n">星标分割线</button>
          <span class="spacer"></span>
          <button class="btn sm accent" id="wxGenImg">🎨 AI 配图插正文</button>
          <button class="btn sm ghost" id="wxToHu">去 AI 味润色</button>
        </div>
        <textarea class="wx-editor" id="wxMd" rows="21">${esc(initMd)}</textarea>
        <div class="row muted small" style="margin-top:10px">
          <span id="wxStats">0 字</span>
          <label><input type="checkbox" id="wxFoot" checked> 附带文末「点赞在看」引导卡</label>
        </div>
      </div>

      <div class="wx-stage">
        <div class="wx-phone">
          <div class="wx-notch"><span>9:41</span><span>微信公众号预览</span><span>•••</span></div>
          <div class="wx-meta-head"><span class="wx-acct">TrendOS 创作者</span><span class="wx-time">刚刚 · 原创</span></div>
          <div class="wx-body" id="wxPrev"></div>
          <div class="wx-foot"><span>阅读 10万+</span><span>👍 赞 1.2k · ✦ 在看 680</span></div>
        </div>
      </div>
    </div>
  </div>`;

  let curHtml = '';
  const sync = async () => {
    const md = $('#wxMd').value;
    const chars = md.replace(/\s+/g, '').length;
    $('#wxStats').textContent = `${chars} 字 · 预计阅读 ${Math.max(1, Math.ceil(chars / 400))} 分钟`;
    const r = await api('/api/wechat/format', {method: 'POST', body: {md, theme, font_size: fsize, footer_card: footCard}});
    curHtml = r.html; $('#wxPrev').innerHTML = curHtml;
  };
  sync();

  let tm; $('#wxMd').oninput = () => { clearTimeout(tm); tm = setTimeout(sync, 200); };
  $$('#wxSwatches .wx-dot').forEach(d => d.onclick = () => {
    theme = S._wxTheme = d.dataset.wxt;
    $$('#wxSwatches .wx-dot').forEach(x => x.classList.toggle('active', x === d));
    sync();
  });
  $('#wxFs').onchange = e => { fsize = S._wxFs = +e.target.value; sync(); };
  $('#wxFoot').onchange = e => { footCard = e.target.checked; sync(); };
  $$('#wxViewSeg span').forEach(s => s.onclick = () => {
    wide = s.dataset.w === '1';
    $$('#wxViewSeg span').forEach(x => x.classList.toggle('active', x === s));
    $('#wxGrid').classList.toggle('wide', wide);
  });

  // 快捷插入工具栏
  $('#wxSnips').onclick = e => {
    const b = e.target.closest('button'); if (!b || b.id === 'wxToHu') return;
    const ta = $('#wxMd'), s = ta.selectionStart, end = ta.selectionEnd, v = ta.value;
    if (b.dataset.wrap) {
      const w = b.dataset.wrap, sel = v.slice(s, end) || '重点内容';
      ta.value = v.slice(0, s) + w + sel + w + v.slice(end);
    } else if (b.dataset.ins) {
      ta.value = v.slice(0, end) + b.dataset.ins + v.slice(end);
    }
    ta.focus(); sync();
  };
  $('#wxToHu').onclick = () => { S._huSeed = $('#wxMd').value; goView('humanize'); };
  $('#wxGenImg').onclick = async () => {
    const h1 = ($('#wxMd').value.match(/^#\s+(.+)$/m) || [])[1] || $('#wxTopic').value.trim() || '未来科技与创作者效率';
    const b = $('#wxGenImg'); b.disabled = true; b.textContent = '🎨 生图中…';
    try {
      const r = await api('/api/image/generate', {method: 'POST', body: {prompt: h1, ratio: '16:9', style: 'editorial'}});
      const ta = $('#wxMd');
      const pos = ta.selectionStart || ta.value.length;
      const ins = `\n\n![${h1.slice(0, 20)}](${r.url})\n\n`;
      ta.value = ta.value.slice(0, pos) + ins + ta.value.slice(pos);
      sync(); toast(`已生成配图并插入正文（${r.backend}）`);
    } catch (e) { toast(e.message); }
    b.disabled = false; b.textContent = '🎨 AI 配图插正文';
  };

  // 5 个爆款标题生成
  $('#wxTitles').onclick = async () => {
    const topic = $('#wxTopic').value.trim() || $('#wxMd').value.slice(0, 80);
    $('#wxTitles').disabled = true; $('#wxTitles').textContent = '起标题中…';
    try {
      const r = await api('/api/wechat/titles', {method: 'POST', body: {topic, md: $('#wxMd').value}});
      const box = $('#wxTitleBar');
      box.classList.remove('hidden');
      box.innerHTML = `<div class="panel" style="padding:12px 14px"><div class="muted small" style="margin-bottom:6px">点击任意标题直接替换文章主标题：</div>
        <div style="display:flex;flex-wrap:wrap;gap:8px">${(r.titles || []).map(t => `<button class="btn sm" data-pickt="${esc(t)}">${esc(t)}</button>`).join('')}</div></div>`;
      $$('[data-pickt]', box).forEach(btn => btn.onclick = () => {
        const t = btn.dataset.pickt;
        $('#wxMd').value = $('#wxMd').value.replace(/^#\s+.+$/m, `# ${t}`);
        if (!/^#\s+/m.test($('#wxMd').value)) $('#wxMd').value = `# ${t}\n\n` + $('#wxMd').value;
        sync(); toast('已替换主标题');
      });
    } catch (e) { toast(e.message); }
    $('#wxTitles').disabled = false; $('#wxTitles').textContent = '起 5 个爆款标题';
  };

  $('#wxWrite').onclick = async () => {
    const topic = $('#wxTopic').value.trim(); if (!topic) return toast('请先输入文章主题');
    $('#wxWrite').disabled = true; $('#wxWrite').textContent = 'AI 撰写中…';
    try { const r = await api('/api/wechat/write', {method: 'POST', body: {topic, notes: seed ? seed.content : '', theme}}); $('#wxMd').value = r.md; sync(); toast('长文生成完毕'); }
    catch (e) { toast(e.message); }
    $('#wxWrite').disabled = false; $('#wxWrite').textContent = 'AI 扩写长文';
  };
  $('#wxFw').onclick = () => openFrameworkPicker($('#wxTopic').value.trim(), md => { $('#wxMd').value = md; sync(); toast('已套用爆款写作骨架'); });
  $('#wxDiag').onclick = () => {
    const firstH1 = ($('#wxMd').value.match(/^#\s+(.+)$/m) || [])[1] || $('#wxTopic').value.trim();
    openTitleDiagnose(firstH1, newTitle => {
      $('#wxTopic').value = newTitle;
      if (/^#\s+/m.test($('#wxMd').value)) $('#wxMd').value = $('#wxMd').value.replace(/^#\s+.+$/m, `# ${newTitle}`);
      else $('#wxMd').value = `# ${newTitle}\n\n` + $('#wxMd').value;
      sync();
    });
  };
  $('#wxPushDraft').onclick = async () => {
    const b = $('#wxPushDraft'); b.disabled = true; b.textContent = '推送草稿箱中…';
    const title = ($('#wxMd').value.match(/^#\s+(.+)$/m) || [])[1] || $('#wxTopic').value.trim() || '未命名文章';
    try {
      const r = await api('/api/wechat/push_draft', {method: 'POST', body: {title, html: curHtml}});
      toast(r.msg || '已推送到微信公众号草稿箱！', 6000);
    } catch (e) { toast(e.message, 6000); }
    b.disabled = false; b.textContent = '🚀 直推微信草稿箱';
  };
  $('#wxCopy').onclick = async () => {
    try {
      await navigator.clipboard.write([new ClipboardItem({'text/html': new Blob([curHtml], {type: 'text/html'}), 'text/plain': new Blob([$('#wxMd').value], {type: 'text/plain'})})]);
      toast('已复制带样式富文本，直接去微信公众号后台粘贴即可');
    } catch (e) { copy(curHtml); }
  };
}

/* ---------------- 7. 小红书选品参考 ---------------- */
async function renderProducts() {
  const pf = S.prod;
  const data = await api('/api/products?' + new URLSearchParams(pf));
  const pages = Math.max(1, Math.ceil(data.total / pf.limit));
  $('#main').innerHTML = `<div class="page xhs-page">
    <div class="page-head">
      <div><h1><span class="xhs-logo">小红书</span>选品参考</h1><p>虚拟资料与数字商品高频爆款库 · 点任意卡片拆解同款种草笔记与阶梯定价</p></div>
      <div class="row">
        <button class="btn sm primary" id="pOcCrawl">⚡ OpenCLI 抓闲鱼/小红书</button>
        <button class="btn sm" id="pCrawl">实时采集</button>
        <button class="btn sm" id="pImp">导入 CSV/JSON</button>
        <button class="btn sm" id="pAdd">＋ 手动收录</button>
      </div>
    </div>
    <div class="toolbar">
      <input type="text" class="xhs-search" id="pQ" value="${esc(pf.q)}" placeholder="搜商品、资料关键词或店铺名…" style="width:290px">
      <span class="spacer"></span>
      <span class="muted small">共 ${data.total} 件</span>
      <div class="seg">${[18, 36, 72].map(n => `<span class="${pf.limit === n ? 'active' : ''}" data-plim="${n}">${n}</span>`).join('')}</div>
    </div>
    <div class="pills" id="pCats">
      <span class="pill ${!pf.cat ? 'active' : ''}" data-pcat="">全部<span class="c">${data.all_total}</span></span>
      ${data.categories.map(c => `<span class="pill ${pf.cat === c.name ? 'active' : ''}" data-pcat="${esc(c.name)}">${esc(c.name)}<span class="c">${c.count}</span></span>`).join('')}
    </div>
    <div class="pgrid" id="pGrid">${data.items.map(p => {
      const shop = p.shop || '小红书店铺';
      const init = shop.trim().slice(0, 1);
      return `<div class="pcard" data-pid="${p.id}">
        <div class="ptop">
          <span class="pava">${esc(init)}</span>
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(shop)}</span>
          ${p.sales ? `<span class="psales">已售 ${esc(p.sales)}</span>` : ''}
        </div>
        <div class="ptitle">${esc(p.title)}</div>
        <div class="pfoot">
          <span class="pprice">${esc(p.price || '¥9.9')}</span>
          <span class="ptag"><b>#</b>${esc(p.category)}</span>
        </div>
      </div>`;
    }).join('') || '<div class="empty">无匹配选品</div>'}</div>
    ${pages > 1 ? `<div class="row" style="margin-top:16px;justify-content:center">
      <button class="btn sm" id="pPrev" ${pf.page <= 1 ? 'disabled' : ''}>上一页</button>
      <span class="muted small">${pf.page} / ${pages}</span>
      <button class="btn sm" id="pNext" ${pf.page >= pages ? 'disabled' : ''}>下一页</button></div>` : ''}
  </div>`;

  let tm; $('#pQ').oninput = e => { clearTimeout(tm); tm = setTimeout(() => { pf.q = e.target.value; pf.page = 1; renderProducts(); }, 250); };
  $$('#pCats [data-pcat]').forEach(el => el.onclick = () => { pf.cat = el.dataset.pcat; pf.page = 1; renderProducts(); });
  $$('[data-plim]').forEach(el => el.onclick = () => { pf.limit = +el.dataset.plim; pf.page = 1; renderProducts(); });
  if ($('#pPrev')) $('#pPrev').onclick = () => { pf.page--; renderProducts(); };
  if ($('#pNext')) $('#pNext').onclick = () => { pf.page++; renderProducts(); };
  $('#pGrid').onclick = e => {
    const card = e.target.closest('.pcard'); if (!card) return;
    const p = data.items.find(x => String(x.id) === card.dataset.pid); if (!p) return;
    const searchUrl = p.url || ('https://www.xiaohongshu.com/search_result?keyword=' + encodeURIComponent(p.title.slice(0, 24)));
    modal(`<div class="row"><h3>选品详情</h3><div class="row">
        <a class="btn sm" href="${esc(searchUrl)}" target="_blank">去小红书搜同款 ↗</a>
        <button class="btn sm primary" id="pGenCopy">生成同款带货笔记</button>
        <button class="btn sm red" id="pDel">删除</button>
        <button class="btn sm ghost" onclick="closeModal()">关闭</button></div></div>
      <div class="callout" style="margin:12px 0"><b>${esc(p.title)}</b><div class="muted small" style="margin-top:4px">${esc(p.shop)} · ${esc(p.category)} ${p.price ? '· ' + esc(p.price) : ''} ${p.sales ? '· 销量 ' + esc(p.sales) : ''}</div></div>
      <div id="pCopyArea"></div>`);
    $('#pDel').onclick = async () => { await api('/api/products/' + p.id, {method: 'DELETE'}); closeModal(); renderProducts(); loadMeta(); };
    $('#pGenCopy').onclick = async () => {
      $('#pCopyArea').innerHTML = '<div class="empty">生成中…</div>';
      const r = await api(`/api/products/${p.id}/copy`, {method: 'POST'});
      $('#pCopyArea').innerHTML = `<div class="two">${trackPanel('带货笔记标题与正文', (r.xhs_title || '') + '\n\n' + (r.xhs_body || ''))}<div>${trackPanel('评论区置顶引流话术', r.comment_hook || '')}<div style="height:10px"></div>${trackPanel('定价阶梯建议', r.product_idea || '')}</div></div>`;
    };
  };
  $('#pOcCrawl').onclick = () => {
    modal(`<div class="row"><h3>⚡ OpenCLI 抓闲鱼 / 小红书热卖选品</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
      <p class="muted small" style="margin:6px 0 12px">通过 OpenCLI 直连本机 Chrome 登录态，实时抓闲鱼虚拟资料或小红书热卖商品直接入选品库。</p>
      <div class="form">
        <label>数据源</label><select id="ocpSrc"><option value="xianyu">闲鱼（虚拟资料/高变现）</option><option value="xiaohongshu">小红书（种草商品）</option></select>
        <label>选品关键词</label><input type="text" id="ocpQ" value="${esc(pf.q || 'PPT模板 资料')}" placeholder="例如：PPT模板 / 考研资料 / AI提示词">
      </div>
      <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn" onclick="closeModal()">取消</button><button class="btn primary" id="ocpGo">开始采集入选品库</button></div>`);
    $('#ocpGo').onclick = async () => {
      const b = $('#ocpGo'); b.disabled = true; b.textContent = '采集中…';
      try {
        const r = await api('/api/opencli/products', {method: 'POST', body: {source: $('#ocpSrc').value, query: $('#ocpQ').value}});
        toast(r.ok ? r.msg : (r.err || '采集失败'), 5000);
        if (r.ok) { closeModal(); renderProducts(); loadMeta(); }
      } catch (e) { toast(e.message); }
      b.disabled = false; b.textContent = '开始采集入选品库';
    };
  };
  $('#pCrawl').onclick = () => {
    modal(`<div class="row"><h3>实时采集小红书选品</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
      <div class="form" style="margin-top:12px"><label>关键词</label><input type="text" id="crKw" placeholder="例如：简历模板 / 手抄报"><label>指定类目（可空）</label><input type="text" id="crCat"></div>
      <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn primary" id="crGo">开始采集</button></div>`);
    $('#crGo').onclick = async () => { $('#crGo').disabled = true; try { const r = await api('/api/products/crawl', {method: 'POST', body: {keyword: $('#crKw').value, category: $('#crCat').value}}); toast(`新增 ${r.added} 条`); closeModal(); renderProducts(); loadMeta(); } catch (e) { toast(e.message); $('#crGo').disabled = false; } };
  };
  $('#pImp').onclick = () => {
    modal(`<div class="row"><h3>导入 CSV / JSON 选品表</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
      <p class="muted small">CSV 格式：<code>商品名称,店铺名,类目,价格,销量</code></p><textarea id="pImpRaw" rows="8"></textarea>
      <div class="row" style="margin-top:12px;justify-content:flex-end"><button class="btn primary" id="pImpGo">导入</button></div>`);
    $('#pImpGo').onclick = async () => { const r = await api('/api/products/import', {method: 'POST', body: {raw: $('#pImpRaw').value}}); toast(`导入 ${r.added} 条`); closeModal(); renderProducts(); loadMeta(); };
  };
  $('#pAdd').onclick = () => {
    modal(`<div class="row"><h3>手动收录选品</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
      <div class="form" style="margin-top:12px"><label>商品名称</label><input type="text" id="paT"><label>店铺名</label><input type="text" id="paS"><label>类目</label><input type="text" id="paC"><label>价格</label><input type="text" id="paP"><label>销量</label><input type="text" id="paV"></div>
      <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn primary" id="paGo">保存</button></div>`);
    $('#paGo').onclick = async () => { await api('/api/products', {method: 'POST', body: {title: $('#paT').value, shop: $('#paS').value, category: $('#paC').value, price: $('#paP').value, sales: $('#paV').value}}); closeModal(); renderProducts(); loadMeta(); };
  };
}

/* ---------------- 8. 视频审发台 / 草稿 / 配图 / 账号 / 设置 ---------------- */
async function renderReview() {
  const [cfg, jobs] = await Promise.all([api('/api/settings'), api('/api/jobs?status=' + S.jobTab)]);
  const s = cfg.schedule;
  $('#main').innerHTML = `<div class="page">
    <div class="page-head"><div><h1>视频审发台</h1><p>自动配音、高亮字幕、三画幅合成（16:9 / 3:4 / 9:16）与半自动备发</p></div></div>
    <div class="toolbar">
      <div class="seg" id="jobTabs">${[['', '全部'], ['review', '待审片'], ['queued', '排队中'], ['rendering', '合成中'], ['adopted', '已采用'], ['failed', '失败']].map(([k, v]) => `<span class="${S.jobTab === k ? 'active' : ''}" data-t="${k}">${v}${S.meta.jobs[k] ? ' ' + S.meta.jobs[k] : ''}</span>`).join('')}</div>
      <span class="spacer"></span>
      <label class="small ink2"><input type="checkbox" id="sEn" ${s.enabled ? 'checked' : ''}> 夜间自动排片 (${s.window_start}-${s.window_end})</label>
      <label class="small ink2"><input type="checkbox" id="sBgm" ${s.bgm_enabled !== false ? 'checked' : ''}> 铺底轻音乐</label>
      <button class="btn sm" id="sSave">保存</button>
    </div>
    <div id="jobs">${jobs.map(j => {
      const o = j.outputs || {}, r = j.rewrite || {}, vids = o.videos || {}, covers = o.covers || {};
      const f = p => '/files/' + p;
      return `<div class="panel" data-id="${j.id}" style="margin-bottom:14px">
        <div class="row"><b>#${j.id} · ${esc(j.title.replace(/^【[^】]+】/, '').slice(0, 64))}</b><span class="badge mono">${j.status} · ${j.score}分</span></div>
        ${j.error ? `<div class="callout" style="border-color:var(--danger);margin-top:8px;color:var(--danger)">${esc(j.error)}</div>` : ''}
        <div class="jgrid">
          <div>
            ${vids.x ? `<div class="seg" style="margin-bottom:8px">${[['x', '16:9 横屏'], ['xhs', '3:4 小红书'], ['douyin', '9:16 竖屏']].map(([k, v], i) => `<span class="${i === 0 ? 'active' : ''}" data-vid="${f(vids[k])}">${v}</span>`).join('')}</div>
              <video controls preload="metadata" src="${f(vids.x)}"></video>
              <div class="row" style="margin-top:8px;justify-content:flex-start;flex-wrap:wrap">
                ${Object.entries(vids).map(([k, p]) => `<a class="btn sm" href="${f(p)}" download>下载 ${k}</a>`).join('')}
                <a class="btn sm ghost" href="${f(o.srt)}" download>SRT 字幕</a>
              </div>
              <div class="covers" style="margin-top:10px">${Object.entries(covers).map(([k, p]) => `<a href="${f(p)}" target="_blank"><img src="${f(p)}"></a>`).join('')}</div>`
            : `<div class="empty">${j.status === 'rendering' ? '视频合成中…' : '等待合成'}</div>`}
            <div class="row" style="margin-top:10px;justify-content:flex-start">
              <button class="btn sm primary" data-jact="run">${j.status === 'review' ? '重新合成' : '立即合成'}</button>
              ${j.status === 'review' ? `<button class="btn sm accent" data-jact="adopt">标记采用</button>` : ''}
              ${vids.x ? `<button class="btn sm" data-pub="douyin">备发抖音</button><button class="btn sm" data-pub="xhs">备发小红书</button>` : ''}
              <button class="btn sm red" data-jact="del">删除</button>
            </div>
          </div>
          <div style="display:flex;flex-direction:column;gap:10px">
            ${r.x_main ? trackPanel('X 主帖文案', r.x_main) : ''}
            ${r.xhs_title ? trackPanel('小红书文案', r.xhs_title + '\n\n' + r.xhs_body) : ''}
          </div>
        </div>
      </div>`;
    }).join('') || '<div class="empty">暂无视频任务，在热点列表点击「拍视频」即可创建</div>'}</div>
  </div>`;
  $('#sSave').onclick = async () => { await api('/api/settings', {method: 'POST', body: {schedule: {...s, enabled: $('#sEn').checked, bgm_enabled: $('#sBgm').checked}}}); toast('已保存'); };
  $$('#jobTabs span').forEach(t => t.onclick = () => { S.jobTab = t.dataset.t; renderReview(); });
  $('#jobs').onclick = async e => {
    const box = e.target.closest('[data-id]'); if (!box) return;
    const id = box.dataset.id;
    const v = e.target.closest('[data-vid]');
    if (v) { $$('[data-vid]', box).forEach(x => x.classList.toggle('active', x === v)); $('video', box).src = v.dataset.vid; return; }
    const pub = e.target.closest('[data-pub]');
    if (pub) { pub.disabled = true; try { const r = await api(`/api/jobs/${id}/publish`, {method: 'POST', body: {platform: pub.dataset.pub}}); toast(r.msg, 6000); } catch (er) { toast(er.message); } pub.disabled = false; return; }
    const a = e.target.closest('[data-jact]'); if (!a) return;
    if (a.dataset.jact === 'run') { const r = await api(`/api/jobs/${id}/run`, {method: 'POST'}); toast(r.msg); }
    if (a.dataset.jact === 'adopt') await api(`/api/jobs/${id}/status`, {method: 'POST', body: {status: 'adopted'}});
    if (a.dataset.jact === 'del') await api(`/api/jobs/${id}`, {method: 'DELETE'});
    await loadMeta(); setTimeout(renderReview, 600);
  };
  if (jobs.some(j => j.status === 'rendering')) setTimeout(() => S.view === 'review' && renderReview(), 5000);
}

/* ---------------- 📝 全屏多平台文章工作台 & 发布日历 (Seabird 风格) ---------------- */
const ART_PLATS = [
  ['origin', '原稿'], ['x', 'X'], ['wechat', '微信公众号'], ['xhs', '小红书'],
  ['douyin', '抖音'], ['zhihu', '知乎'], ['youtube', 'YouTube'],
];

async function renderDrafts() {
  if (!S.art) S.art = {mode: 'list', curId: null, plat: 'x', monthOffset: 0};
  const A = S.art;
  const rows = await api('/api/articles');

  if (A.mode === 'edit') {
    const art = rows.find(x => x.id === A.curId) || rows[0];
    if (!art) { A.mode = 'list'; return renderDrafts(); }
    A.curId = art.id;
    const vars = {...(art.variants || {})};
    if (!vars[A.plat]) A.plat = ART_PLATS.find(([k]) => vars[k])?.[0] || 'origin';
    const hasUndo = art.prev_variants && Object.keys(art.prev_variants).length > 0;
    const curText = vars[A.plat] || '';

    $('#main').innerHTML = `<div class="page">
      <div class="art-bar">
        <div class="row" style="gap:10px">
          <button class="btn sm ghost" id="artBack">← 返回文章列表</button>
          <span class="muted small" id="artSavedTip">已同步 · ${ago(art.updated_at)}</span>
        </div>
        <div class="row" style="gap:8px;flex-wrap:wrap">
          <button class="btn sm" id="artDiagTitle">🎯 标题诊断</button>
          <button class="btn sm" id="artRefineSel" title="先在正文选中一段文字再点此局部改写">✂️ 精修选中段落</button>
          <button class="btn sm" id="artAssist">✨ AI 协助写作</button>
          <button class="btn sm ${hasUndo ? '' : 'ghost'}" id="artUndo" ${hasUndo ? '' : 'disabled'}>↩ 撤销 AI 修改</button>
          <button class="btn sm primary" id="artSave">保存文章</button>
        </div>
      </div>

      ${(() => {
        const hasTitle = (art.title || '').trim().length >= 4;
        const hasBody = (curText || '').trim().length >= 80;
        const hasMulti = Object.keys(vars).filter(k => k !== 'origin' && (vars[k] || '').trim().length > 30).length >= 2;
        const hasHu = hasUndo || !!(art.prev_variants && Object.keys(art.prev_variants).length);
        const hasCov = !!(art.cover || '').trim();
        const hasXhs = !!(vars.xhs || '').trim();
        const hasWx = !!(vars.wechat || '').trim();
        const isPub = art.status === 'published' || art.status === 'scheduled';
        const steps = [
          {n: '01', l: '标题诊断', done: hasTitle, id: 'p8Diag'},
          {n: '02', l: 'AI 出大纲', done: hasBody, id: 'p8Assist'},
          {n: '03', l: '多平台正文', done: hasMulti, id: 'p8Body'},
          {n: '04', l: '一键去AI味', done: hasHu, id: 'artOnePolish'},
          {n: '05', l: '封面图', done: hasCov, id: 'p8Cov'},
          {n: '06', l: '小红书多图', done: hasXhs, id: 'artToCards'},
          {n: '07', l: '公众号排版', done: hasWx, id: 'artOneWxCopy'},
          {n: '08', l: '推草稿箱', done: isPub, id: 'artOneWxPush'},
        ];
        const doneN = steps.filter(s => s.done).length;
        const pct = Math.round((doneN / 8) * 100);
        return `<div class="pipe8-card">
          <div class="pipe8-head">
            <div class="row" style="gap:8px">
              <b style="font-size:14px">🔥 暴力创作 · 一页 8 步流水线</b>
              <span class="small muted">从标题诊断到微信草稿箱，8 个环节在本页一次完成，不用来回跳</span>
            </div>
            <div class="pipe8-prog">
              <span class="small muted">流程进度 <b style="color:var(--ink)">${doneN}/8</b></span>
              <div class="pipe8-track"><div class="pipe8-fill" style="width:${pct}%"></div></div>
            </div>
          </div>
          <div class="pipe8-steps">
            ${steps.map(s => `<button class="pipe8-step ${s.done ? 'done' : ''}" id="${s.id}"><small>${s.n}</small><span>${s.l}</span>${s.done ? '<em>✓</em>' : ''}</button>`).join('')}
          </div>
        </div>`;
      })()}

      <div class="art-studio">
        <div class="art-canvas">
          <div class="art-pills" id="artPills">
            ${ART_PLATS.map(([k, l]) => `<span class="apill ${A.plat === k ? 'active' : ''}" data-ap="${k}">${l}${vars[k] ? '<i class="has-dot"></i>' : ''}</span>`).join('')}
          </div>
          <input type="text" class="art-title-in" id="artTitle" value="${esc(art.title)}" placeholder="输入文章主标题…">
          <div class="art-copy-row">
            <span class="small muted" style="margin-right:auto">当前平台：<b>${ART_PLATS.find(x => x[0] === A.plat)?.[1]}</b> · <span id="artChars">${curText.length}</span> 字</span>
            <button class="art-copy-link" id="artCpTxt">复制纯文本</button>
            <button class="art-copy-link" id="artCpMd">复制 Markdown</button>
            <button class="art-copy-link" id="artCpHtml">复制 HTML</button>
          </div>
          <textarea class="art-body-in" id="artBody" placeholder="在这里写作，或点击右上角「✨ AI 协助写作」一键生成当前平台变体…">${esc(curText)}</textarea>
        </div>

        <aside class="art-side">
          <div class="art-side-card">
            <b style="font-size:13.5px">文章封面</b>
            <div class="art-cover-box" id="artCoverBox" tabindex="0" title="点击此处后直接 Cmd+V / Ctrl+V 粘贴截图">
              ${art.cover ? `<img src="${esc(art.cover)}" onerror="this.remove()">` : '<span>点击这里按 <b>⌘V</b> 粘贴截图<br><small>或下方粘贴链接 / 选本地媒体</small></span>'}
            </div>
            <div class="row" style="gap:6px">
              <input type="text" id="artCoverIn" value="${esc(art.cover || '')}" placeholder="输入图片链接…" style="flex:1;min-width:0">
              <button class="btn sm" id="artCoverSet">应用</button>
            </div>
            <div class="row" style="gap:6px;flex-wrap:wrap">
              <button class="btn sm primary" id="artGenCov" style="flex:1">🎨 AI 生成封面</button>
              <button class="btn sm" id="artPickMedia">📁 素材库</button>
              <button class="btn sm ghost" id="artClearCov">移除</button>
            </div>
          </div>

          <div class="art-side-card">
            <b style="font-size:13.5px">风格平台矩阵（点击切换/生成）</b>
            <div class="plat-matrix" id="artMatrix">
              ${ART_PLATS.filter(([k]) => k !== 'origin').map(([k, l]) => `<div class="pm-item ${vars[k] ? 'has' : ''} ${A.plat === k ? 'cur' : ''}" data-pm="${k}"><b>${esc(l)}</b><small>${vars[k] ? '已生成' : '点此生成'}</small></div>`).join('')}
            </div>
          </div>

          <div class="art-side-card">
            <b style="font-size:13.5px">发布排期（同步至发布日历）</b>
            <div class="row" style="gap:6px">
              <input type="date" id="artDate" value="${esc(art.scheduled_date || '')}" style="flex:1">
              <select id="artStat" style="width:94px">
                <option value="draft" ${art.status === 'draft' ? 'selected' : ''}>草稿</option>
                <option value="scheduled" ${art.status === 'scheduled' ? 'selected' : ''}>已排期</option>
                <option value="published" ${art.status === 'published' ? 'selected' : ''}>已发布</option>
              </select>
            </div>
          </div>
        </aside>
      </div>
    </div>`;

    let dirty = false;
    const persist = async (silent = false) => {
      vars[A.plat] = $('#artBody').value;
      const saved = await api('/api/articles', {
        method: 'POST',
        body: {id: art.id, title: $('#artTitle').value, cover: $('#artCoverIn').value, variants: vars, scheduled_date: $('#artDate').value, status: $('#artStat').value},
      });
      dirty = false;
      if (!silent) toast('文章已保存');
      if ($('#artSavedTip')) $('#artSavedTip').textContent = (silent ? '自动保存 · ' : '已保存 · ') + '刚刚';
      return saved;
    };
    if (S._artAutoTimer) clearInterval(S._artAutoTimer);
    S._artAutoTimer = setInterval(() => {
      if (S.view === 'drafts' && A.mode === 'edit' && dirty && $('#artBody')) persist(true);
    }, 15000);

    $('#artBack').onclick = async () => { clearInterval(S._artAutoTimer); await persist(true); A.mode = 'list'; renderDrafts(); };
    $('#artSave').onclick = () => persist(false);
    $('#artDiagTitle').onclick = () => openTitleDiagnose($('#artTitle').value.trim(), t => { $('#artTitle').value = t; dirty = true; persist(true); });
    $('#artTitle').oninput = () => { dirty = true; };
    $('#artBody').oninput = e => { dirty = true; vars[A.plat] = e.target.value; $('#artChars').textContent = e.target.value.length; };
    $('#artRefineSel').onclick = () => {
      const ta = $('#artBody'), s = ta.selectionStart, end = ta.selectionEnd;
      const sel = ta.value.slice(s, end).trim();
      if (!sel) return toast('请先在正文里用鼠标选中一段需要修改的文字');
      modal(`<div class="row"><h3>✂️ 精修选中段落（修改前后对照）</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
        <div class="pills" style="margin:10px 0">${['改得更犀利抓人', '去 AI 味、更口语', '精简一半字数', '扩写一个具体案例'].map(x => `<span class="pill" data-rins="${esc(x)}">${esc(x)}</span>`).join('')}</div>
        <div class="row" style="gap:8px;margin-bottom:12px"><input type="text" id="rIns" value="改得更犀利抓人" style="flex:1"><button class="btn primary" id="rGo">生成修改建议</button></div>
        <div class="two">
          <div class="panel"><b class="small muted">原段落</b><pre style="white-space:pre-wrap;font:inherit;margin:8px 0 0;line-height:1.65">${esc(sel)}</pre></div>
          <div class="panel"><b class="small" style="color:var(--accent-green)">AI 修改建议</b><pre id="rAfter" style="white-space:pre-wrap;font:inherit;margin:8px 0 0;line-height:1.65;color:var(--ink)">点击上方「生成修改建议」…</pre></div>
        </div>
        <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn" onclick="closeModal()">取消</button><button class="btn primary" id="rApply" disabled>✓ 替换选中段落</button></div>`);
      $$('[data-rins]').forEach(p => p.onclick = () => { $('#rIns').value = p.dataset.rins; });
      let latestAfter = '';
      $('#rGo').onclick = async () => {
        const b = $('#rGo'); b.disabled = true; b.textContent = '精修中…';
        try {
          const r = await api(`/api/articles/${art.id}/refine_selection`, {method: 'POST', body: {selection: sel, instruction: $('#rIns').value, platform: A.plat}});
          latestAfter = r.after; $('#rAfter').textContent = r.after; $('#rApply').disabled = false;
        } catch (err) { toast(err.message); }
        b.disabled = false; b.textContent = '重新生成';
      };
      $('#rApply').onclick = async () => {
        if (!latestAfter) return;
        ta.value = ta.value.slice(0, s) + latestAfter + ta.value.slice(end);
        vars[A.plat] = ta.value; dirty = true; closeModal();
        await persist(true); toast('已替换选中段落并保存');
      };
    };
    $$('#artPills [data-ap]').forEach(p => p.onclick = async () => { await persist(true); A.plat = p.dataset.ap; renderDrafts(); });
    $$('#artMatrix [data-pm]').forEach(el => el.onclick = async () => {
      const targetPlat = el.dataset.pm;
      await persist(true);
      A.plat = targetPlat;
      if (!vars[targetPlat]) {
        toast(`正在生成【${el.querySelector('b').textContent}】风格变体…`);
        await api(`/api/articles/${art.id}/assist`, {method: 'POST', body: {platform: targetPlat, instruction: '按该平台爆款调性完整改写'}});
      }
      renderDrafts();
    });

    $('#artCpTxt').onclick = () => copy($('#artTitle').value + '\n\n' + $('#artBody').value);
    $('#artCpMd').onclick = () => copy(`# ${$('#artTitle').value}\n\n${$('#artBody').value}`);
    $('#artCpHtml').onclick = () => copy(`<h1>${esc($('#artTitle').value)}</h1>\n` + $('#artBody').value.split(/\n+/).map(p => `<p>${esc(p)}</p>`).join('\n'));
    $('#artToCards').onclick = () => {
      if (Array.isArray(vars._slides) && vars._slides.length) {
        S._cardSlides = vars._slides.map(s => ({title: s.title || '', body: s.body || ''}));
      } else {
        S._cardsRaw = $('#artTitle').value + '\n\n' + $('#artBody').value;
        S._cardSlides = [];
      }
      goView('cards');
    };
    if ($('#p8Diag')) $('#p8Diag').onclick = () => $('#artDiagTitle')?.click();
  if ($('#p8Assist')) $('#p8Assist').onclick = () => $('#artAssist')?.click();
  if ($('#p8Body')) $('#p8Body').onclick = () => $('#artBody')?.focus();
  if ($('#p8Cov')) $('#p8Cov').onclick = () => $('#artGenCov')?.click();
  $('#artOnePolish').onclick = async () => {
      const b = $('#artOnePolish'); b.disabled = true; b.textContent = '✨ 去AI味并配封面中…';
      try {
        await persist(true);
        const r = await api(`/api/articles/${art.id}/polish_and_cover`, {method: 'POST', body: {platform: A.plat, text: $('#artBody').value}});
        toast(`去AI味完成（${r.before_score}→${r.after_score}分）${r.cover_note || ''}`, 4200);
        renderDrafts();
      } catch (err) { toast(err.message); b.disabled = false; b.textContent = '① 一键去AI味 + 配封面'; }
    };
    $('#artOneWxCopy').onclick = async () => {
      const md = `# ${$('#artTitle').value.trim()}\n\n${vars.wechat || $('#artBody').value}`;
      try {
        const r = await api('/api/wechat/format', {method: 'POST', body: {md, theme: S._wxTheme || 'emerald', font_size: 15, footer_card: true}});
        if (window.ClipboardItem && navigator.clipboard?.write) {
          await navigator.clipboard.write([new ClipboardItem({'text/html': new Blob([r.html], {type: 'text/html'}), 'text/plain': new Blob([md], {type: 'text/plain'})})]);
        } else {
          await navigator.clipboard.writeText(r.html);
        }
        toast('✓ 已复制公众号排版富文本，直接去公众号后台 ⌘V 粘贴即可！', 4000);
      } catch (err) { toast('复制失败：' + err.message); }
    };
    $('#artOneWxPush').onclick = async () => {
      const b = $('#artOneWxPush'); b.disabled = true; b.textContent = '推送中…';
      try {
        const md = `# ${$('#artTitle').value.trim()}\n\n${vars.wechat || $('#artBody').value}`;
        const fmt = await api('/api/wechat/format', {method: 'POST', body: {md, theme: S._wxTheme || 'emerald', font_size: 15, footer_card: true}});
        const r = await api('/api/wechat/push_draft', {method: 'POST', body: {title: $('#artTitle').value.trim(), html: fmt.html}});
        toast(r.msg || '已直推至微信公众号草稿箱！', 4500);
      } catch (err) { toast(err.message, 4500); }
      b.disabled = false; b.textContent = '🚀 直推微信草稿箱';
    };

    $('#artAssist').onclick = () => {
      modal(`<div class="row"><h3>✨ AI 协助写作（支持一键撤销）</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
        <div class="pills" style="margin:12px 0">
          ${['改得更犀利有网感', '去 AI 味，增加口语与真实细节', '扩写干货步骤与案例', '精简到 280 字以内适合发 X'].map(s => `<span class="pill" data-ins="${esc(s)}">${esc(s)}</span>`).join('')}
        </div>
        <textarea id="aiIns" rows="3" placeholder="输入你的修改要求，例如：把开头改成反常识钩子，结尾加收藏引导…"></textarea>
        <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn" onclick="closeModal()">取消</button><button class="btn primary" id="aiInsGo">执行 AI 改写</button></div>`);
      $$('[data-ins]').forEach(p => p.onclick = () => { $('#aiIns').value = p.dataset.ins; });
      $('#aiInsGo').onclick = async () => {
        const b = $('#aiInsGo'); b.disabled = true; b.textContent = 'AI 写作中…';
        try {
          await persist(true);
          await api(`/api/articles/${art.id}/assist`, {method: 'POST', body: {platform: A.plat, text: $('#artBody').value, instruction: $('#aiIns').value || '润色优化'}});
          closeModal(); toast('已完成修改，不满意可点「撤销 AI 修改」'); renderDrafts();
        } catch (e) { toast(e.message); b.disabled = false; b.textContent = '执行 AI 改写'; }
      };
    };

    if ($('#artUndo')) $('#artUndo').onclick = async () => {
      try { await api(`/api/articles/${art.id}/undo`, {method: 'POST'}); toast('已撤销上次 AI 修改'); renderDrafts(); }
      catch (e) { toast(e.message); }
    };

    // Cover paste (Cmd+V / Ctrl+V) + URL + Local Media Gallery
    $('#artCoverSet').onclick = async () => { await persist(true); renderDrafts(); };
    $('#artClearCov').onclick = async () => { $('#artCoverIn').value = ''; await persist(true); renderDrafts(); };
    $('#artCoverBox').onpaste = async e => {
      const item = [...(e.clipboardData?.items || [])].find(i => i.type.startsWith('image/'));
      if (!item) return toast('剪贴板里没有图片');
      const reader = new FileReader();
      reader.onload = async () => {
        try {
          const r = await api('/api/media/upload', {method: 'POST', body: {data_url: reader.result}});
          $('#artCoverIn').value = r.url; await persist(true); toast('封面已粘贴并存入本地媒体库'); renderDrafts();
        } catch (err) { toast(err.message); }
      };
      reader.readAsDataURL(item.getAsFile());
    };
    $('#artGenCov').onclick = async () => {
      const b = $('#artGenCov'); b.disabled = true; b.textContent = '生成中…';
      try {
        const r = await api('/api/image/generate', {method: 'POST', body: {prompt: $('#artTitle').value.trim() || 'AI 效率工作流', ratio: '16:9', style: 'holo'}});
        $('#artCoverIn').value = r.url; await persist(true); toast(`封面已生成（${r.backend}）`); renderDrafts();
      } catch (err) { toast(err.message); b.disabled = false; b.textContent = '🎨 AI 生成封面'; }
    };
    $('#artPickMedia').onclick = async () => {
      const imgs = await api('/api/media/list');
      modal(`<div class="row"><h3>📁 本地媒体库（共 ${imgs.length} 张）</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
        <div class="media-grid" style="margin-top:12px" id="mPickGrid">${imgs.map(m => `<div class="media-thumb" data-mu="${esc(m.url)}" title="${esc(m.name)}"><img src="${esc(m.url)}" loading="lazy"></div>`).join('') || '<div class="empty">本地媒体库暂无图片，可在封面框直接 ⌘V 粘贴截图</div>'}</div>`);
      $('#mPickGrid').onclick = async e => {
        const t = e.target.closest('[data-mu]'); if (!t) return;
        $('#artCoverIn').value = t.dataset.mu; closeModal(); await persist(true); renderDrafts();
      };
    };
    return;
  }

  // Top bar for List / Calendar modes
  let contentHtml = '';
  if (A.mode === 'calendar') {
    const now = new Date();
    const dt = new Date(now.getFullYear(), now.getMonth() + A.monthOffset, 1);
    const yr = dt.getFullYear(), mo = dt.getMonth();
    const firstDow = dt.getDay(), daysInMo = new Date(yr, mo + 1, 0).getDate();
    const todayStr = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
    const byDate = {};
    rows.forEach(r => { if (r.scheduled_date) (byDate[r.scheduled_date] = byDate[r.scheduled_date] || []).push(r); });
    const cells = [];
    for (let i = 0; i < firstDow; i++) cells.push('<div class="cal-cell dim"></div>');
    for (let d = 1; d <= daysInMo; d++) {
      const ds = `${yr}-${String(mo + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
      const list = byDate[ds] || [];
      cells.push(`<div class="cal-cell ${ds === todayStr ? 'today' : ''}">
        <div class="cal-day">${d}</div>
        ${list.map(x => `<div class="cal-pill ${x.status === 'published' ? 'pub' : ''}" data-openart="${x.id}" title="${esc(x.title)}">${esc(x.title)}</div>`).join('')}
      </div>`);
    }
    contentHtml = `
      <div class="row" style="margin-bottom:12px">
        <div class="row" style="gap:8px">
          <button class="btn sm" id="calPrev">← 上月</button>
          <b style="font-family:var(--mono);font-size:15px">${yr} 年 ${mo + 1} 月</b>
          <button class="btn sm" id="calNext">下月 →</button>
        </div>
        <span class="small muted">点任意排期文章进入全屏精编；在文章右侧设置日期即可上日历</span>
      </div>
      <div class="cal-grid">${['日', '一', '二', '三', '四', '五', '六'].map(w => `<div class="cal-dow">周${w}</div>`).join('')}${cells.join('')}</div>`;
  } else {
    contentHtml = `<div class="deal-list tactical-grid">${rows.map(r => {
      const vKeys = Object.keys(r.variants || {}).filter(k => r.variants[k]);
      return `<article class="deal-card spot" style="cursor:pointer" data-openart="${r.id}">
        <div style="width:100%;display:flex;flex-direction:column;gap:8px">
          <div class="deal-card-top">
            <span class="badge ${r.status === 'published' ? 'ok' : ''}">${r.status === 'published' ? '已发布' : r.scheduled_date ? '排期 ' + r.scheduled_date : '草稿'}</span>
            <span class="small muted">${ago(r.updated_at)}</span>
          </div>
          <div class="deal-title">${esc(r.title)}</div>
          <div class="row" style="gap:5px;flex-wrap:wrap;justify-content:flex-start">
            ${vKeys.map(k => `<span class="dtag low">${esc(ART_PLATS.find(x => x[0] === k)?.[1] || k)}</span>`).join('')}
          </div>
        </div>
        <div class="deal-card-foot">
          <span class="small muted">${vKeys.length} 个平台版本</span>
          <div class="row" style="gap:6px">
            <button class="btn sm primary" data-openart="${r.id}">全屏精编</button>
            <button class="btn sm ghost red" data-delart="${r.id}">删除</button>
          </div>
        </div>
      </article>`;
    }).join('') || '<div class="empty" style="grid-column:1/-1">暂无文章，点右上角「＋ 新建多平台文章」开始创作</div>'}</div>`;
  }

  $('#main').innerHTML = `<div class="page">
    <div class="page-head">
      <div><h1>文章工作台 & 发布日历</h1><p>一稿多平台变体切换 · AI 协助写作与一键撤销 · ⌘V 粘贴封面与本地媒体库 · 月历可视化排期</p></div>
      <div class="row">
        <div class="seg" id="artModes">
          <span class="${A.mode === 'list' ? 'active' : ''}" data-am="list">文章库 (${rows.length})</span>
          <span class="${A.mode === 'calendar' ? 'active' : ''}" data-am="calendar">📅 发布日历</span>
        </div>
        <button class="btn" id="artFromFw">📐 7套骨架起稿</button>
        <button class="btn primary" id="artNew">＋ 新建多平台文章</button>
      </div>
    </div>
    ${contentHtml}
  </div>`;

  $$('#artModes span').forEach(s => s.onclick = () => { A.mode = s.dataset.am; renderDrafts(); });
  if ($('#calPrev')) $('#calPrev').onclick = () => { A.monthOffset--; renderDrafts(); };
  if ($('#calNext')) $('#calNext').onclick = () => { A.monthOffset++; renderDrafts(); };
  $('#artFromFw').onclick = () => openFrameworkPicker('', async (md, topic) => {
    const title = (md.match(/^#\s+(.+)$/m) || [])[1] || topic || '未命名文章';
    const created = await api('/api/articles', {method: 'POST', body: {title, variants: {wechat: md, origin: md}}});
    A.curId = created.id; A.plat = 'wechat'; A.mode = 'edit'; renderDrafts();
  });
  $('#artNew').onclick = async () => {
    const created = await api('/api/articles', {method: 'POST', body: {title: '未命名新文章', variants: {origin: ''}}});
    A.curId = created.id; A.plat = 'origin'; A.mode = 'edit'; renderDrafts();
  };
  $('#main').onclick = async e => {
    const del = e.target.closest('[data-delart]');
    if (del) { e.stopPropagation(); await api(`/api/articles/${del.dataset.delart}`, {method: 'DELETE'}); renderDrafts(); return; }
    const op = e.target.closest('[data-openart]');
    if (op) { A.curId = +op.dataset.openart; A.mode = 'edit'; renderDrafts(); }
  };
}

async function renderVisual() {
  const rows = await api('/api/visual/list');
  $('#main').innerHTML = `<div class="page">
    <div class="page-head"><div><h1>网页截屏配图</h1><p>为缺少实拍图的热点自动抓取 README 演示图或网页首屏截图</p></div>
      <button class="btn sm primary" id="visBatch">批量补齐前 8 条</button></div>
    <div class="feed-box" id="visList">${rows.map(it => {
      const th = realThumbUrl(it);
      return `<div class="frow" data-id="${esc(it.id)}" style="align-items:center">
        <div class="fmain">
          <div class="fmeta"><span class="fsrc">${esc(it.source_label)}</span><span class="badge ${th ? 'ok' : ''}">${th ? '已有实图' : '待抓图'}</span></div>
          <div class="ftitle">${esc(it.title.replace(/^【[^】]+】/, ''))}</div>
        </div>
        <div class="factions">
          <button class="btn sm" data-vact="0">智能抓图</button>
          <button class="btn sm" data-vact="1">网页截屏</button>
        </div>
        ${th ? `<div class="fthumb"><img src="${th}"></div>` : ''}
      </div>`;
    }).join('')}</div>
  </div>`;
  $('#visBatch').onclick = async () => { $('#visBatch').disabled = true; const r = await api('/api/visual/batch', {method: 'POST', body: {limit: 8}}); toast(`已完成 ${r.captured} 条`); renderVisual(); };
  $('#visList').onclick = async e => {
    const b = e.target.closest('[data-vact]'); if (!b) return;
    b.disabled = true;
    try { await api(`/api/items/${encodeURIComponent(b.closest('[data-id]').dataset.id)}/visual?force_shot=${b.dataset.vact}`, {method: 'POST'}); renderVisual(); } catch (er) { toast(er.message); b.disabled = false; }
  };
}

async function renderAccounts() {
  const rows = await api('/api/accounts');
  $('#main').innerHTML = `<div class="page">
    <div class="page-head"><div><h1>账号与浏览器通道</h1><p>无小号默认使用免登录全网发现；需要定向监控或一键备发时可启用独立 Chrome 9333</p></div>
      <div class="row"><button class="btn sm" id="btnBootCdp">启动 Chrome 9333</button><button class="btn sm primary" id="btnSyncCdp">从 Chrome 同步 X Cookie</button></div></div>
    <div class="panel" style="margin-bottom:14px">
      <div class="form"><label>备注名</label><input type="text" id="accName" placeholder="备用号"><label>Cookie</label><input type="text" id="accCk" placeholder="auth_token=...; ct0=..."></div>
      <div class="row" style="margin-top:10px;justify-content:flex-end"><button class="btn sm" id="accAdd">添加账号</button></div>
    </div>
    <table><tr><th>ID</th><th>账号</th><th>状态</th><th>最近使用</th><th>操作</th></tr>
      ${rows.map(a => `<tr data-id="${a.id}"><td>${a.id}</td><td>${esc(a.name)}</td><td><span class="badge ${a.status === 'ok' ? 'ok' : 'warn'}">${a.status}</span></td><td>${a.last_used ? ago(a.last_used) : '-'}</td>
        <td><button class="btn sm" data-a="test">测试</button> <button class="btn sm red" data-a="del">删除</button></td></tr>`).join('') || '<tr><td colspan="5" class="muted">当前使用免登录通道，未添加额外小号</td></tr>'}
    </table>
  </div>`;
  $('#btnBootCdp').onclick = async () => { const r = await api('/api/chrome/start', {method: 'POST'}); toast(r.msg); loadMeta(); };
  $('#btnSyncCdp').onclick = async () => { try { const r = await api('/api/accounts/sync_cdp', {method: 'POST'}); toast(r.msg); renderAccounts(); } catch (e) { toast(e.message); } };
  $('#accAdd').onclick = async () => { try { await api('/api/accounts', {method: 'POST', body: {name: $('#accName').value, cookies: $('#accCk').value, platform: 'x'}}); renderAccounts(); } catch (e) { toast(e.message); } };
  $('#main').onclick = async e => {
    const b = e.target.closest('[data-a]'); if (!b) return; const id = b.closest('tr').dataset.id;
    if (b.dataset.a === 'test') { const r = await api(`/api/accounts/${id}/test`, {method: 'POST'}); toast(r.ok ? '有效：@' + r.user : r.error); }
    if (b.dataset.a === 'del') await api(`/api/accounts/${id}`, {method: 'DELETE'});
    renderAccounts();
  };
}

/* ---------------- 🎯 标题 4 维诊断 & 📐 7 套爆款写作骨架弹窗 ---------------- */
async function openTitleDiagnose(initTitle, onApply) {
  modal(`<div class="row"><h3>🎯 标题点击率 4 维诊断打分器</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
    <div class="row" style="gap:8px;margin:12px 0"><input type="text" id="tdIn" value="${esc(initTitle || '')}" placeholder="输入你想测试的爆款标题…" style="flex:1"><button class="btn primary" id="tdGo">立即诊断</button></div>
    <div id="tdOut" class="muted small">点击「立即诊断」查看 4 维打分与高点击优化建议</div>`);
  const run = async () => {
    const t = $('#tdIn').value.trim(); if (!t) return;
    const r = await api('/api/title/diagnose', {method: 'POST', body: {title: t}});
    $('#tdOut').innerHTML = `
      <div class="row" style="margin-bottom:10px">
        <span>综合点击率评分：<b style="font-size:24px;font-family:var(--mono);color:${r.total >= 75 ? 'var(--accent-green)' : 'var(--warn)'}">${r.total}</b> / 100</span>
      </div>
      ${(r.dims || []).map(d => `<div class="bar-row"><span>${esc(d.name)}</span><div class="bar-track"><div class="bar-fill" style="width:${Math.round(d.score / d.max * 100)}%"></div></div><span class="mono small">${d.score}/${d.max}</span></div>`).join('')}
      <div class="callout" style="margin:12px 0">${(r.tips || []).map(x => `<div class="small" style="margin:3px 0">• ${esc(x)}</div>`).join('')}</div>
      <b class="small">3 个高点击升级版（点「套用」直接替换）：</b>
      ${(r.rewrites || []).map(w => `<div class="wb-row" style="margin-top:6px"><span class="wb-row-t">${esc(w)}</span><button class="btn sm primary" data-tdpick="${esc(w)}">套用</button></div>`).join('')}`;
    $$('[data-tdpick]', $('#tdOut')).forEach(b => b.onclick = () => { closeModal(); onApply && onApply(b.dataset.tdpick); toast('已替换为高点击标题'); });
  };
  $('#tdGo').onclick = run;
  if (initTitle) run();
}

async function openFrameworkPicker(defaultTopic, onDraft) {
  const fws = await api('/api/frameworks');
  let pick = fws[0].id;
  modal(`<div class="row"><h3>📐 7 套爆款写作骨架（WeWrite 同款）</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
    <div class="row" style="gap:8px;margin:12px 0"><input type="text" id="fwTopic" value="${esc(defaultTopic || '')}" placeholder="输入你的文章主题，例如：普通人如何用 AI 提效…" style="flex:1"></div>
    <div class="comp-grid" style="grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px;margin-bottom:14px" id="fwList">
      ${fws.map((f, i) => `<div class="wb-pod ${i === 0 ? 'sel' : ''}" data-fwid="${f.id}" style="cursor:pointer;padding:12px;border-color:${i === 0 ? 'var(--accent)' : ''}">
        <div class="row"><b>${esc(f.name)}</b><span class="wb-badge green">${esc(f.tag)}</span></div>
        <div class="small muted">${esc(f.desc)}</div>
      </div>`).join('')}
    </div>
    <div class="row" style="justify-content:flex-end"><button class="btn" onclick="closeModal()">取消</button><button class="btn primary" id="fwGo">⚡ 按此骨架一键起稿</button></div>`);
  $$('[data-fwid]', $('#fwList')).forEach(el => el.onclick = () => {
    pick = el.dataset.fwid;
    $$('[data-fwid]', $('#fwList')).forEach(x => x.style.borderColor = x === el ? 'var(--accent)' : '');
  });
  $('#fwGo').onclick = async () => {
    const topic = $('#fwTopic').value.trim() || 'AI 效率工作台';
    const b = $('#fwGo'); b.disabled = true; b.textContent = '按骨架生成中…';
    try {
      const r = await api('/api/frameworks/draft', {method: 'POST', body: {framework_id: pick, topic}});
      closeModal(); onDraft && onDraft(r.md, topic);
    } catch (e) { toast(e.message); b.disabled = false; b.textContent = '⚡ 按此骨架一键起稿'; }
  };
}

function openBackendModal(preset = null, existing = null, defaultKind = 'image') {
  const isEdit = !!existing;
  const kind = existing ? existing.kind : (preset && !preset.image_model ? 'text' : defaultKind);
  const name = existing ? existing.name : (preset ? preset.label : '');
  const base = existing ? existing.base_url : (preset ? preset.base_url : 'http://127.0.0.1:5005/v1');
  const model = existing ? existing.model : (preset ? (kind === 'image' ? (preset.image_model || preset.text_model) : preset.text_model) : (kind === 'image' ? 'gpt-image-1' : 'gpt-4o'));
  const maskedKey = existing && existing.api_key_masked ? existing.api_key_masked : '';
  const canDual = !isEdit && preset && preset.text_model && preset.image_model;

  modal(`<div class="row"><h3>${isEdit ? '✎ 编辑后端' : '＋ 新增文字 / 生图后端'}</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
    ${preset && preset.hint ? `<div class="callout" style="margin:10px 0">${esc(preset.hint)}</div>` : ''}
    <div class="form" style="margin-top:12px">
      <label>后端类型</label>
      <div class="seg" id="bmKind">
        <span class="${kind === 'text' ? 'active' : ''}" data-bk="text">💬 文字 API</span>
        <span class="${kind === 'image' ? 'active' : ''}" data-bk="image">🖼️ 图片 API</span>
      </div>
      <label>显示名称</label><input type="text" id="bmName" value="${esc(name)}" placeholder="例如：ChatGPT2API 本机 / x666 / 硅基流动">
      <label>Base URL</label><input type="text" id="bmBase" value="${esc(base)}" placeholder="例如：http://127.0.0.1:5005/v1 或 https://api.siliconflow.cn/v1">
      <label>API Key</label><input type="password" id="bmKey" value="${esc(maskedKey)}" placeholder="本机免鉴权号池可留空；云端/中转站填 sk-...">
      <label>模型名称</label>
      <div class="row" style="gap:6px">
        <input type="text" id="bmModel" value="${esc(model)}" style="flex:1" placeholder="如 gpt-image-1 / Kwai-Kolors/Kolors / grok-4.5">
        <button class="btn sm" id="bmFetchModels" title="从该端点的 /v1/models 自动拉取模型列表">📋 拉取模型</button>
      </div>
    </div>
    <div id="bmModelPills" class="pills" style="margin-top:10px;max-height:110px;overflow:auto"></div>
    ${canDual ? `<label class="small ink2" style="display:flex;align-items:center;gap:6px;margin-top:8px"><input type="checkbox" id="bmDual" checked> 同时将该供应商加入「文字后端 (${esc(preset.text_model)})」与「图片后端 (${esc(preset.image_model)})」</label>` : ''}
    <div class="row" style="margin-top:16px;justify-content:flex-end">
      <button class="btn" onclick="closeModal()">取消</button>
      <button class="btn primary" id="bmSave">保存并启用</button>
    </div>`);

  let curKind = kind;
  $$('#bmKind span').forEach(s => s.onclick = () => {
    curKind = s.dataset.bk;
    $$('#bmKind span').forEach(x => x.classList.toggle('active', x === s));
    if (preset && !isEdit) {
      $('#bmModel').value = curKind === 'image' ? (preset.image_model || preset.text_model) : (preset.text_model || preset.image_model);
    }
  });
  $('#bmFetchModels').onclick = async () => {
    const b = $('#bmFetchModels'); b.disabled = true; b.textContent = '拉取中…';
    try {
      const r = await api('/api/backends/models', {method: 'POST', body: {id: existing?.id, base_url: $('#bmBase').value.trim(), api_key: $('#bmKey').value.trim()}});
      if (r.models && r.models.length) {
        $('#bmModelPills').innerHTML = r.models.map(m => `<span class="pill" data-mpick="${esc(m)}">${esc(m)}</span>`).join('');
        $$('[data-mpick]', $('#bmModelPills')).forEach(p => p.onclick = () => { $('#bmModel').value = p.dataset.mpick; });
        toast(`成功拉取 ${r.models.length} 个模型，点击任意胶囊即可填入`);
      } else toast('该端点未公开 /models 列表，直接手动输入模型名即可');
    } catch (e) { toast(e.message); }
    b.disabled = false; b.textContent = '📋 拉取模型';
  };
  $('#bmSave').onclick = async () => {
    const b = $('#bmSave'); b.disabled = true;
    try {
      const dual = $('#bmDual') && $('#bmDual').checked;
      if (dual && preset) {
        await api('/api/backends', {method: 'POST', body: {kind: 'text', name: $('#bmName').value.trim(), provider: preset.id, base_url: $('#bmBase').value.trim(), api_key: $('#bmKey').value, model: preset.text_model, activate: true}});
        await api('/api/backends', {method: 'POST', body: {kind: 'image', name: $('#bmName').value.trim(), provider: preset.id, base_url: $('#bmBase').value.trim(), api_key: $('#bmKey').value, model: preset.image_model, activate: true}});
      } else {
        await api('/api/backends', {method: 'POST', body: {id: existing?.id, kind: curKind, name: $('#bmName').value.trim(), provider: preset?.id || existing?.provider || 'custom', base_url: $('#bmBase').value.trim(), api_key: $('#bmKey').value, model: $('#bmModel').value.trim(), activate: true}});
      }
      toast('后端已保存并激活'); closeModal(); loadMeta(); renderSettings();
    } catch (e) { toast(e.message); b.disabled = false; }
  };
}

async function renderSettings() {
  const [c, bk] = await Promise.all([api('/api/settings'), api('/api/backends')]);
  const lines = a => (a || []).join('\n');
  const txtList = bk.text_backends || [], imgList = bk.image_backends || [], provs = bk.providers || [];
  const h = bk.harness || {};

  const renderBkRow = (b, kindLabel) => {
    const ex = b.extra || {};
    const pingBadge = ex.last_ms ? `<span class="badge ${ex.last_ok ? 'ok' : 'warn'} mono">${ex.last_ok ? `${ex.last_ms}ms` : '异常'}</span>` : '';
    return `<div class="bk-row ${b.is_active ? 'active' : ''}" data-bid="${b.id}" data-bkind="${b.kind}">
      <div class="bk-ico">${b.kind === 'image' ? '🖼️' : '💬'}</div>
      <div class="bk-info">
        <div class="bk-top">
          <span class="bk-name">${esc(b.name)}</span>
          <span class="badge">${kindLabel}</span>
          ${b.is_active ? '<span class="badge ok">当前主用</span>' : ''}
          ${pingBadge}
        </div>
        <div class="bk-sub">${esc(b.model)} · ${esc(b.base_url)}${b.api_key_masked ? ` · ${esc(b.api_key_masked)}` : ' · 免Key/本机池'}</div>
      </div>
      <div class="bk-acts">
        ${!b.is_active ? `<button class="btn sm accent" data-bkact="use">启用</button>` : ''}
        <button class="btn sm ghost" data-bkact="ping" title="测试连通性与延迟">⚡</button>
        <button class="btn sm ghost" data-bkact="edit" title="编辑">✎</button>
        <button class="btn sm ghost red" data-bkact="del" title="删除">🗑</button>
      </div>
    </div>`;
  };

  $('#main').innerHTML = `<div class="page">
    <div class="page-head">
      <div><h1>模型号池与设置中心</h1><p>配置多文字/生图后端号池（支持故障自动切换）、连接 Harness 本机模型、人设记忆与局部代理</p></div>
      <button class="btn primary" id="cfgSave">保存全局设置</button>
    </div>

    <div class="panel" style="margin-bottom:16px">
      <div class="row" style="flex-wrap:wrap;gap:10px">
        <div>
          <b style="font-size:16px">后端管理</b>
          <div class="small muted" style="margin-top:2px">统一管理文字与图片生成后端，支持新增、编辑、测速切换与多号池自动故障轮询</div>
        </div>
        <div class="row" style="gap:8px">
          <button class="btn" id="btnScanPools">🔍 扫描本机号池</button>
          <button class="btn primary" id="btnAddBk">＋ 新增后端</button>
        </div>
      </div>
      <div id="scanPoolOut" class="hidden" style="margin-top:10px"></div>

      <div class="bk-sec-title">快捷添加号池与生图供应商</div>
      <div class="prov-chips" id="provChips">
        ${provs.map(p => `<button class="prov-btn" data-prov="${esc(p.id)}"><span class="zap">⚡</span><span>${esc(p.label)}</span></button>`).join('')}
      </div>

      <div class="bk-sec-title">文字后端 (${txtList.length + (h.codex ? 1 : 0)})</div>
      <div class="bk-list" id="txtBkList">
        ${txtList.map(b => renderBkRow(b, '文字 API')).join('')}
        ${h.codex ? `<div class="bk-row ${!txtList.length ? 'active' : ''}">
          <div class="bk-ico">✦</div>
          <div class="bk-info">
            <div class="bk-top">
              <span class="bk-name">本机 Codex Harness</span>
              <span class="badge ok">本地免Key底座</span>
              ${!txtList.length ? '<span class="badge ok">当前主用</span>' : '<span class="badge">自动兜底容灾</span>'}
            </div>
            <div class="bk-sub">${esc(h.codex_path)} · 当上方 API 池未配或繁忙时自动无缝接管</div>
          </div>
        </div>` : ''}
      </div>

      <div class="bk-sec-title">图片后端 (${imgList.length})</div>
      <div class="bk-list" id="imgBkList">
        ${imgList.length ? imgList.map(b => renderBkRow(b, '图片 API')).join('') : `<div class="bk-row">
          <div class="bk-ico">🎨</div>
          <div class="bk-info">
            <div class="bk-top"><span class="bk-name">免 Key 视觉兜底引擎</span><span class="badge">默认启用</span></div>
            <div class="bk-sub">尚未添加专属图片 API · 点击上方「ChatGPT2API 号池 / 智谱 CogView / 硅基流动 / 通义万相」可解锁高清写实生图</div>
          </div>
          <div class="bk-acts"><button class="btn sm primary" id="btnQuickImg">＋ 添加生图后端</button></div>
        </div>`}
      </div>
    </div>

    <div class="two" style="margin-bottom:14px">
      <div class="panel">
        <div class="row" style="margin-bottom:10px;flex-wrap:wrap">
          <b style="font-size:14.5px">🌐 局部代理（自动探活 · 关 Clash 自动回退直连）</b>
          <div class="row" style="gap:6px">
            <button class="btn sm" id="btnDetectProxy">🔍 探测</button>
            <button class="btn sm primary" id="btnTestProxy">⚡ 测试4源</button>
          </div>
        </div>
        <div class="form">
          <label>代理地址</label><input type="text" id="dProxy" value="${esc((c.fetch && c.fetch.deals_proxy) || '')}" placeholder="如 http://127.0.0.1:7890，留空直连">
        </div>
        <div id="proxyTestOut" class="small muted" style="margin-top:8px"></div>
      </div>

      <div class="panel">
        <div class="row" style="margin-bottom:8px;flex-wrap:wrap">
          <b style="font-size:14.5px">⚡ OpenCLI 浏览器登录态采集引擎</b>
          <button class="btn sm" id="btnOcCheck">刷新状态</button>
        </div>
        <div id="ocStatusBox" class="small ink2">检测中…</div>
      </div>
    </div>

    <div class="panel" style="margin-bottom:14px">
      <div class="row" style="margin-bottom:10px">
        <b style="font-size:14.5px">🧠 我的账号人设卡（Persona Memory · 全站 AI 写作自动注入）</b>
      </div>
      <div class="form">
        <label>账号 / IP 称呼</label><input type="text" id="pName" value="${esc((c.persona && c.persona.name) || '')}" placeholder="例如：老张聊AI / 独立开发小王">
        <label>账号定位</label><input type="text" id="pPos" value="${esc((c.persona && c.persona.positioning) || '')}" placeholder="例如：AI 效率实战派 / 专注帮普通人用工具提效变现">
        <label>目标读者</label><input type="text" id="pAud" value="${esc((c.persona && c.persona.audience) || '')}" placeholder="例如：25-40岁职场人、自媒体新手、副业探索者">
        <label>语言风格</label><input type="text" id="pTone" value="${esc((c.persona && c.persona.tone) || '')}" placeholder="例如：犀利真诚、克制不油腻、多给真实数字">
        <label>严格禁用词</label><input type="text" id="pBan" value="${esc((c.persona && c.persona.banned_words) || '')}" placeholder="逗号分隔，例如：总而言之,综上所述,赋能,抓手">
        <label>常用结尾钩子</label><input type="text" id="pCta" value="${esc((c.persona && c.persona.cta_hook) || '')}" placeholder="例如：评论区扣「清单」领取我整理的完整工具表">
      </div>
    </div>

    <div class="panel" style="margin-bottom:14px">
      <div class="row" style="margin-bottom:10px">
        <b style="font-size:14.5px">🚀 微信公众号草稿箱一键直推凭证（选填）</b>
      </div>
      <div class="form">
        <label>公众号 AppID</label><input type="text" id="mpId" value="${esc((c.wechat_mp && c.wechat_mp.appid) || '')}" placeholder="wx...">
        <label>AppSecret</label><input type="password" id="mpSec" value="${esc((c.wechat_mp && c.wechat_mp.appsecret) || '')}" placeholder="微信公众平台 → 设置与开发 → 基本配置获取（需加本机 IP 白名单）">
      </div>
    </div>

    <div class="panel" style="margin-bottom:14px">
      <h4>X 监控与检索词</h4>
      <div class="form">
        <label>监控账号（每行一个）</label><textarea id="xWatch" rows="3">${esc(lines(c.x.watch_accounts))}</textarea>
        <label>搜索语法（每行一条）</label><textarea id="xQs" rows="3">${esc(lines(c.x.search_queries))}</textarea>
      </div>
    </div>
    <details class="panel"><summary style="cursor:pointer;font-weight:500">高级完整 JSON 配置</summary><textarea id="rawCfg" rows="12" style="margin-top:10px;font-family:var(--mono);font-size:12px"></textarea></details>
  </div>`;

  const raw = JSON.parse(JSON.stringify(c)); if (raw.llm) delete raw.llm.api_key;
  $('#rawCfg').value = JSON.stringify(raw, null, 2);

  $('#btnAddBk').onclick = () => openBackendModal(null, null, 'text');
  if ($('#btnQuickImg')) $('#btnQuickImg').onclick = () => openBackendModal(null, null, 'image');
  $$('#provChips [data-prov]').forEach(btn => btn.onclick = () => {
    const p = provs.find(x => x.id === btn.dataset.prov);
    openBackendModal(p, null, p && p.image_model ? 'image' : 'text');
  });

  $('#btnScanPools').onclick = async () => {
    const b = $('#btnScanPools'); b.disabled = true; b.textContent = '扫描本机端口中…';
    try {
      const r = await api('/api/backends/scan_local', {method: 'POST'});
      const box = $('#scanPoolOut'); box.classList.remove('hidden');
      if (!r.found || !r.found.length) {
        box.innerHTML = `<div class="callout">未在本机常见端口（5005 / 8317 / 3000 / 8000 / 11434 / 1234）发现运行中的号池服务；若你的号池跑在其他端口，点「＋ 新增后端」手动填入即可。</div>`;
      } else {
        box.innerHTML = `<div class="callout">${r.found.map((f, idx) => `<div class="row" style="margin:4px 0">
          <span>✓ 发现 <b>${esc(f.name)}</b> (<code>${esc(f.base_url)}</code>) · 模型：${esc((f.models || []).slice(0, 4).join(', ') || '需Key查询')}</span>
          <button class="btn sm primary" data-addscan="${idx}">一键接入</button>
        </div>`).join('')}</div>`;
        $$('[data-addscan]', box).forEach(ab => ab.onclick = () => {
          const f = r.found[+ab.dataset.addscan];
          openBackendModal({id: 'local_pool', label: f.name, base_url: f.base_url, text_model: f.models[0] || 'gpt-4o', image_model: f.models.find(m => /image|flux|sora|dall|kolors|cogview/i.test(m)) || ''}, null, 'text');
        });
      }
    } catch (e) { toast(e.message); }
    b.disabled = false; b.textContent = '🔍 扫描本机号池';
  };

  const bindBkActions = container => {
    if (!container) return;
    container.onclick = async e => {
      const btn = e.target.closest('[data-bkact]'); if (!btn) return;
      const row = btn.closest('[data-bid]'); const bid = +row.dataset.bid;
      const all = [...txtList, ...imgList]; const cur = all.find(x => x.id === bid);
      const act = btn.dataset.bkact;
      if (act === 'use') { await api(`/api/backends/${bid}/activate`, {method: 'POST'}); toast('已切换主用后端'); loadMeta(); renderSettings(); }
      if (act === 'edit') { openBackendModal(null, cur, cur.kind); }
      if (act === 'del') { await api(`/api/backends/${bid}`, {method: 'DELETE'}); toast('已移除'); loadMeta(); renderSettings(); }
      if (act === 'ping') {
        btn.disabled = true; btn.textContent = '…';
        try {
          const r = await api(`/api/backends/${bid}/ping`, {method: 'POST'});
          toast(r.ok ? `✓ ${r.name} 响应正常 (${r.ms}ms · ${r.detail})` : `✗ ${r.name} 异常：${r.detail}`, 4200);
          renderSettings();
        } catch (err) { toast(err.message); btn.disabled = false; btn.textContent = '⚡'; }
      }
    };
  };
  bindBkActions($('#txtBkList'));
  bindBkActions($('#imgBkList'));

  $('#btnDetectProxy').onclick = async () => {
    const r = await api('/api/deals/probe_proxy', {method: 'POST', body: {mode: 'detect'}});
    if (r.ok) { $('#dProxy').value = r.proxy; toast(r.msg); }
    else toast(r.msg);
  };
  $('#btnTestProxy').onclick = async () => {
    const b = $('#btnTestProxy'); b.disabled = true; b.textContent = '测试中…';
    try {
      const r = await api('/api/deals/probe_proxy', {method: 'POST', body: {mode: 'test', proxy: $('#dProxy').value.trim()}});
      const chips = Object.entries(r.sources || {}).map(([k, v]) =>
        `<span class="badge ${v.ok ? 'ok' : 'warn'}" style="margin-right:6px">${k.toUpperCase()}: ${v.ok ? `通 ${v.ms}ms` : '不通'}</span>`).join('');
      $('#proxyTestOut').innerHTML = `${chips}<span style="margin-left:6px">${esc(r.msg || '')}</span>`;
      toast(r.msg || '测试完成');
    } catch (e) { $('#proxyTestOut').textContent = '测试失败：' + e.message; }
    b.disabled = false; b.textContent = '⚡ 测试4源';
  };
  const loadOc = async () => {
    try {
      const st = await api('/api/opencli/status');
      $('#ocStatusBox').innerHTML = st.installed
        ? `<span class="badge ok">已内置 v${esc(st.version)}</span> · 支持 <b>${st.total_commands || 1291}</b> 条站点指令 · ${esc(st.guide)}`
        : `<span class="badge warn">未安装</span> · ${esc(st.guide)}`;
    } catch (e) { $('#ocStatusBox').textContent = '状态检测失败：' + e.message; }
  };
  loadOc();
  $('#btnOcCheck').onclick = loadOc;
  $('#cfgSave').onclick = async () => {
    let adv = {}; try { adv = JSON.parse($('#rawCfg').value); } catch (e) { return toast('JSON 格式有误'); }
    const sp = s => s.split('\n').map(x => x.trim()).filter(Boolean);
    await api('/api/settings', {method: 'POST', body: {
      ...adv,
      fetch: {...(adv.fetch || {}), deals_proxy: $('#dProxy').value.trim()},
      persona: {
        name: $('#pName').value.trim(), positioning: $('#pPos').value.trim(),
        audience: $('#pAud').value.trim(), tone: $('#pTone').value.trim(),
        banned_words: $('#pBan').value.trim(), cta_hook: $('#pCta').value.trim(),
      },
      wechat_mp: {appid: $('#mpId').value.trim(), appsecret: $('#mpSec').value.trim()},
      x: {...adv.x, watch_accounts: sp($('#xWatch').value), search_queries: sp($('#xQs').value)},
    }});
    toast('设置已保存'); loadMeta();
  };
}

/* ---------------- 羊毛空间 ---------------- */
const DEAL_SRC_LABEL = {linuxdo: 'LINUX DO', v2ex: 'V2EX', nodeseek: 'NodeSeek', x: 'X'};
const DEAL_SRC_META = {
  x: {ico: '𝕏', bg: '#111827'},
  linuxdo: {ico: 'LD', bg: '#2563eb'},
  v2ex: {ico: 'V2', bg: '#0f766e'},
  nodeseek: {ico: 'NS', bg: '#7c3aed'},
};
const FTAG_STYLE = {
  gpt: 'background:rgba(16,185,129,.12);color:#059669;border-color:rgba(16,185,129,.25)',
  claude: 'background:rgba(217,119,6,.12);color:#d97706;border-color:rgba(217,119,6,.25)',
  gemini: 'background:rgba(79,70,229,.12);color:#4f46e5;border-color:rgba(79,70,229,.25)',
  vps: 'background:rgba(6,182,212,.12);color:#0891b2;border-color:rgba(6,182,212,.25)',
  muse: 'background:rgba(236,72,153,.12);color:#db2777;border-color:rgba(236,72,153,.25)',
};
function dealSrcBadge(src) {
  const m = DEAL_SRC_META[src] || {ico: (src || '?').slice(0, 2).toUpperCase(), bg: '#4b5563'};
  return `<span class="dsrc-badge"><span class="dsrc-ico" style="background:${m.bg}">${m.ico}</span>${esc(DEAL_SRC_LABEL[src] || src)}</span>`;
}
function dealTypeBadge(t) {
  const ico = t === '免费' ? '🎁' : t === '限免' ? '⏱' : t === '低价' ? '💰' : '🏷';
  const cls = t === '免费' ? 'free' : t === '限免' ? 'limit' : 'low';
  return `<span class="dtag ${cls}">${ico} ${esc(t)}</span>`;
}
function dealFocusTag(t) {
  const st = FTAG_STYLE[(t || '').toLowerCase()] || 'background:var(--bg-soft);color:var(--ink2);border-color:var(--border)';
  return `<span class="ftag-pill" style="${st}">#${esc(t)}</span>`;
}
async function renderDeals() {
  const df = S.deals;
  const data = await api('/api/deals?' + new URLSearchParams(df));
  const lag = (data.last_refresh || {}).lag || {};
  const hasLag = (lag.lagged_count || 0) > 0;
  const lastAt = data.last_refresh && data.last_refresh.at ? ago(data.last_refresh.at) : '刚刚';
  S._dealsCache = data.items || [];
  S._dealIdx = -1;

  const freshBar = (it) => {
    const pct = Math.max(6, Math.min(100, Math.round((Number(it.fresh_score || 0) / 12) * 100)));
    const cls = pct >= 65 ? 'fresh-hi' : pct >= 30 ? 'fresh-mid' : 'fresh-low';
    return `<div class="fresh-track" title="新鲜度 ${Number(it.fresh_score || 0).toFixed(1)} / 12"><div class="fresh-fill ${cls}" style="width:${pct}%"></div></div>`;
  };

  const featList = (!df.read && data.featured) ? data.featured.slice(0, 4) : [];
  const hero = featList[0];
  const sideFeats = featList.slice(1);

  $('#main').innerHTML = `<div class="deals-page">
    <div class="deals-top">
      <div>
        <h1 style="margin:0;font-size:21px;font-weight:750">羊毛雷达</h1>
        <div class="small muted" style="margin-top:4px">LINUX DO · V2EX · NodeSeek · X 公开免登录聚合 · 每小时自动刷新（上次 ${esc(lastAt)}）</div>
      </div>
      <div class="deals-stats">
        <div class="deals-stat"><b>${data.total}<small>/ 上限 ${data.limit}</small></b><span>在库总数</span></div>
        <div class="deals-stat"><b>${data.unread}</b><span>未读</span></div>
        <div class="deals-stat"><b style="color:var(--accent-ink)">${data.featured_count}</b><span>今日精选</span></div>
        <button class="btn primary" id="dRefresh">刷新</button>
      </div>
    </div>

    ${hasLag ? `<div class="deals-lag">
      <span>⏱ 时间核验滞后提示：抽检 ${lag.checked} 条中发现 <b>${lag.lagged_count}</b> 条滞后超 24h（最大 ${lag.max_lag_h}h），已按原始时间排序</span>
    </div>` : ''}

    ${hero ? `<div class="deals-feat-wrap">
      <div class="deals-sec-head">
        <b><span class="dot on"></span>今日精选 · PRIORITY SIGNALS</b>
        <span class="muted small">近 24 小时真实时间高分未读</span>
      </div>
      <div class="deals-bento ${sideFeats.length ? '' : 'single'}">
        <div class="bento-hero hud-panel spot" data-did="${esc(hero.id)}">
          <div>
            <div class="bento-kicker">
              <span class="bento-pill">★ 头号精选 · ${esc(DEAL_SRC_LABEL[hero.source] || hero.source)}</span>
              <span class="bento-score">综合 ${Number(hero.rank_score).toFixed(1)}</span>
            </div>
            <a class="bento-hero-title" style="margin-top:12px" href="${esc(hero.url)}" target="_blank" rel="noopener" title="${esc(hero.title)}">${esc(hero.title_zh || hero.title)}</a>
            ${(hero.summary_zh || hero.summary) && (hero.summary_zh || hero.summary) !== (hero.title_zh || hero.title) ? `<div class="bento-hero-sum" style="margin-top:8px">${esc(hero.summary_zh || hero.summary)}</div>` : ''}
          </div>
          <div>
            ${freshBar(hero)}
            <div class="bento-hero-foot" style="margin-top:10px">
              <div class="row" style="gap:6px;flex-wrap:wrap">
                <span class="muted small">${ago(hero.published_at)}</span>
                ${(hero.deal_types || []).map(t => `<span class="dtag ${t === '免费' ? 'free' : t === '限免' ? 'limit' : 'low'}">${esc(t)}</span>`).join('')}
                ${hero.ai_gateway ? '<span class="dtag gw">AI网关</span>' : ''}
              </div>
              <div class="row" style="gap:6px">
                <button class="btn sm ghost" data-dwrite="${esc(hero.url)}">写爆款</button>
                <button class="btn sm ghost" data-dread="1">已读</button>
                <a class="btn sm primary" href="${esc(hero.url)}" target="_blank" rel="noopener">去原帖 ↗</a>
              </div>
            </div>
          </div>
        </div>
        ${sideFeats.length ? `<div class="bento-side">${sideFeats.map(it => {
          const showTitle = it.title_zh || it.title;
          return `<div class="feat-card spot">
            <div class="feat-meta"><span>${esc(DEAL_SRC_LABEL[it.source] || it.source)} · ${ago(it.published_at)}</span><span style="color:var(--accent-green);font-weight:700">综合 ${Number(it.rank_score).toFixed(1)}</span></div>
            <a href="${esc(it.url)}" target="_blank" rel="noopener" title="${esc(it.title)}">${esc(showTitle)}</a>
            ${freshBar(it)}
          </div>`;
        }).join('')}</div>` : ''}
      </div>
    </div>` : ''}

    <div class="deals-filter-card">
      <div class="df-top">
        <div class="seg" id="dReadSeg">
          <span class="${df.read === 0 ? 'active' : ''}" data-dr="0">未读 ${data.unread}</span>
          <span class="${df.read === 1 ? 'active' : ''}" data-dr="1">已读 ${data.read}</span>
        </div>
        <input type="text" id="dQ" value="${esc(df.q)}" placeholder="搜索中文/英文标题、关键词或作者…" style="width:280px">
      </div>
      <div class="df-row">
        <span class="df-lab">来源</span>
        ${[['', '全部'], ['linuxdo', 'LINUX DO'], ['v2ex', 'V2EX'], ['nodeseek', 'NodeSeek'], ['x', 'X']].map(([k, l]) =>
          `<span class="df-chip ${df.source === k ? 'on' : ''}" data-dsrc="${k}">${l}</span>`).join('')}
        <span class="df-sep"></span>
        <span class="df-lab">类型</span>
        ${[['', '全部'], ['免费', '免费'], ['限免', '限免'], ['低价', '低价'], ['教程', '教程'], ['AI网关', 'AI网关']].map(([k, l]) =>
          `<span class="df-chip ${df.dtype === k ? 'on' : ''}" data-dtype="${k}">${l}</span>`).join('')}
      </div>
      <div class="df-row">
        <span class="df-lab">重点词</span>
        <span class="df-chip ${!df.focus ? 'on' : ''}" data-dfoc="">全部</span>
        ${(data.focus_counts || []).map(fc =>
          `<span class="df-chip ${df.focus === fc.tag ? 'on' : ''}" data-dfoc="${esc(fc.tag)}">${esc(fc.tag)}<span class="n">${fc.count}</span></span>`).join('')}
        <span class="df-chip ${df.focus === 'AI网关' ? 'on' : ''}" data-dfoc="AI网关">AI网关<span class="n">${data.ai_gateway_count || 0}</span></span>
        <span class="muted small" style="margin-left:auto">7 天计数</span>
      </div>
    </div>

    <div class="deal-list tactical-grid" id="dealList">${data.items.map((it, idx) => {
      const timeStr = (it.time_estimated ? '约 ' : '') + ago(it.published_at);
      const dtypes = it.deal_types || [];
      const ftags = it.focus_tags || [];
      const hi = Number(it.rank_score) >= 16 && !it.is_read;
      const showTitle = it.title_zh || it.title;
      const rawSum = it.summary_zh || (it.title_zh ? '' : (it.summary || ''));
      const showSum = rawSum;
      const hasSum = showSum && showSum !== showTitle && showSum !== it.title;
      return `<article class="deal-card spot ${it.is_read ? 'is-read' : ''}" data-did="${esc(it.id)}" data-didx="${idx}" data-durl="${esc(it.url)}">
        <div style="width:100%;display:flex;flex-direction:column;gap:9px">
          <div class="deal-card-top">
            <div class="deal-meta" style="margin:0">
              ${dealSrcBadge(it.source)}
              <span>·</span><span>${esc(timeStr)}</span>
              ${it.title_zh ? `<span>·</span><span title="${esc(it.title)}">🌐 中译</span>` : ''}
              ${it.verified_lag_h > 24 ? `<span>·</span><span style="color:var(--warn)">滞后 ${it.verified_lag_h}h</span>` : ''}
            </div>
            <span class="deal-score-chip ${hi ? 'hi' : ''}" title="质量 ${it.quality_score} + 新鲜度 ${it.fresh_score}${it.time_estimated ? ' - 估算 1' : ''}${it.is_read ? ' - 已读 8' : ''}">综合 ${Number(it.rank_score).toFixed(1)}</span>
          </div>
          <div class="deal-title-row">
            <a class="deal-title" href="${esc(it.url)}" target="_blank" rel="noopener" title="${esc(it.title)}">${esc(showTitle)}</a>
          </div>
          ${hasSum ? `<div class="deal-summary">${esc(showSum)}</div>` : ''}
        </div>
        <div style="width:100%">
          ${freshBar(it)}
          <div class="deal-card-foot" style="margin-top:8px">
            <div class="row" style="gap:5px;flex-wrap:wrap">
              ${dtypes.map(dealTypeBadge).join('')}
              ${it.ai_gateway ? '<span class="dtag gw">🔌 AI网关</span>' : ''}
              ${it.is_tutorial ? '<span class="dtag tut">📖 教程</span>' : ''}
              ${ftags.map(dealFocusTag).join('')}
            </div>
            <div class="deal-side" style="padding:0">
              <button class="btn sm ghost deal-dock-extra" data-dwrite="${esc(it.url)}">写爆款</button>
              <button class="btn sm ghost" data-dread="${it.is_read ? '0' : '1'}">${it.is_read ? '恢复未读' : '已读'}</button>
            </div>
          </div>
        </div>
      </article>`;
    }).join('') || `<div class="empty" style="grid-column:1/-1">${data.total === 0 ? '暂无真实抓取数据，点击右上角「扫描刷新」拉取。' : '当前筛选条件下没有帖子'}</div>`}</div>
  </div>`;

  $('#dRefresh').onclick = async () => {
    const b = $('#dRefresh'); b.disabled = true; b.textContent = '抓取中…';
    try {
      const r = await api('/api/deals/refresh', {method: 'POST'});
      toast(`刷新完成：新增 ${r.added} 条，当前在库 ${r.prune.total} / 200`);
      await loadMeta(); renderDeals();
    } catch (e) { toast('刷新失败：' + e.message); b.disabled = false; b.textContent = '刷新'; }
  };
  $$('#dReadSeg span').forEach(s => s.onclick = () => { df.read = +s.dataset.dr; renderDeals(); });
  $$('[data-dsrc]').forEach(c => c.onclick = () => { df.source = c.dataset.dsrc; renderDeals(); });
  $$('[data-dtype]').forEach(c => c.onclick = () => { df.dtype = c.dataset.dtype; renderDeals(); });
  $$('[data-dfoc]').forEach(c => c.onclick = () => { df.focus = c.dataset.dfoc; renderDeals(); });
  let tm; $('#dQ').oninput = e => { clearTimeout(tm); tm = setTimeout(() => { df.q = e.target.value; renderDeals(); }, 250); };
  $('#main').onclick = async e => {
    const w = e.target.closest('[data-dwrite]');
    if (w) {
      toast('正在导入该羊毛帖并生成四轨爆款…');
      try { const it = await api('/api/import', {method: 'POST', body: {url: w.dataset.dwrite}}); openRewrite(it.id); }
      catch (err) { toast('导入失败：' + err.message); }
      return;
    }
    const b = e.target.closest('[data-dread]'); if (!b) return;
    const id = b.closest('[data-did]').dataset.did;
    await api(`/api/deals/${encodeURIComponent(id)}/read`, {method: 'POST', body: {is_read: b.dataset.dread === '1'}});
    await loadMeta(); renderDeals();
  };
}

/* ---------------- 🖼️ 小红书多图卡片 / 封面批量生成器 (1080×1440 高清 PNG) ---------------- */
const CARD_THEMES = {
  obsidian: {name: '极客黑曜', bg1: '#0B0D12', bg2: '#141923', fg: '#F8FAFC', sub: '#94A3B8', acc: '#10B981', badge: 'rgba(16,185,129,0.16)'},
  milk: {name: '暖奶咖 (杂志)', bg1: '#FAF6F0', bg2: '#F2E9DC', fg: '#2C221E', sub: '#7C6A5E', acc: '#B45309', badge: 'rgba(180,83,9,0.12)'},
  mist: {name: '雾霾蓝 (清透)', bg1: '#F1F5F9', bg2: '#E2EBF5', fg: '#0F172A', sub: '#475569', acc: '#0284C7', badge: 'rgba(2,132,199,0.12)'},
  swiss: {name: '瑞士红黑', bg1: '#F7F6F2', bg2: '#EEEDE7', fg: '#141413', sub: '#57534E', acc: '#DC2626', badge: 'rgba(220,38,38,0.10)'},
  xhs: {name: '小红书绯红', bg1: '#FFF5F6', bg2: '#FFE4E8', fg: '#1F1416', sub: '#64464C', acc: '#FF2442', badge: 'rgba(255,36,66,0.12)'},
  apple: {name: '苹果纯黑', bg1: '#09090B', bg2: '#18181B', fg: '#FAFAFA', sub: '#A1A1AA', acc: '#F59E0B', badge: 'rgba(245,158,11,0.16)'},
};

function drawXhsSlide(canvas, slide, idx, total, themeKey, author) {
  const T = CARD_THEMES[themeKey] || CARD_THEMES.obsidian;
  const W = 1080, H = 1440;
  canvas.width = W; canvas.height = H;
  const ctx = canvas.getContext('2d');
  const g = ctx.createLinearGradient(0, 0, W, H);
  g.addColorStop(0, T.bg1); g.addColorStop(1, T.bg2);
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);

  // Subtle decorative glow
  const rg = ctx.createRadialGradient(W * 0.85, H * 0.14, 20, W * 0.85, H * 0.14, 520);
  rg.addColorStop(0, T.badge); rg.addColorStop(1, 'transparent');
  ctx.fillStyle = rg; ctx.fillRect(0, 0, W, H);

  // Top bar & page number
  ctx.fillStyle = T.acc;
  ctx.fillRect(84, 88, 72, 8);
  ctx.font = '700 34px "SF Mono", Menlo, monospace';
  ctx.fillStyle = T.sub;
  ctx.textAlign = 'right';
  ctx.fillText(`${String(idx + 1).padStart(2, '0')} / ${String(total).padStart(2, '0')}`, W - 84, 108);
  ctx.textAlign = 'left';

  // Helper to wrap CJK + Latin cleanly
  const wrapText = (text, maxW, font, lineH) => {
    ctx.font = font;
    const out = [];
    for (const para of String(text || '').split('\n')) {
      let line = '';
      for (const ch of para) {
        if (ctx.measureText(line + ch).width > maxW && line) { out.push(line); line = ch; }
        else line += ch;
      }
      if (line) out.push(line);
      else out.push('');
    }
    return {lines: out, lineH};
  };

  if (idx === 0) {
    // Cover Slide
    ctx.fillStyle = T.badge;
    ctx.beginPath(); ctx.roundRect(84, 190, 290, 62, 31); ctx.fill();
    ctx.fillStyle = T.acc; ctx.font = '700 30px -apple-system, "PingFang SC", sans-serif';
    ctx.fillText('★ 干货收藏 · 必看', 114, 232);

    ctx.fillStyle = T.fg;
    const tWrap = wrapText(slide.title, W - 168, '800 84px -apple-system, "PingFang SC", sans-serif', 112);
    let y = 370;
    for (const ln of tWrap.lines.slice(0, 5)) { ctx.fillText(ln, 84, y); y += tWrap.lineH; }

    ctx.fillStyle = T.sub;
    const bWrap = wrapText(slide.body, W - 168, '500 42px -apple-system, "PingFang SC", sans-serif', 68);
    y += 40;
    for (const ln of bWrap.lines.slice(0, 5)) { ctx.fillText(ln, 84, y); y += bWrap.lineH; }
  } else {
    // Content / Summary Slide
    ctx.fillStyle = T.acc; ctx.font = '800 44px "SF Mono", Menlo, monospace';
    ctx.fillText(`STEP ${String(idx).padStart(2, '0')}`, 84, 210);

    ctx.fillStyle = T.fg;
    const tWrap = wrapText(slide.title, W - 168, '800 62px -apple-system, "PingFang SC", sans-serif', 86);
    let y = 300;
    for (const ln of tWrap.lines.slice(0, 3)) { ctx.fillText(ln, 84, y); y += tWrap.lineH; }

    ctx.fillStyle = T.acc; ctx.globalAlpha = 0.28; ctx.fillRect(84, y + 10, W - 168, 3); ctx.globalAlpha = 1;
    y += 72;

    ctx.fillStyle = T.fg;
    const bWrap = wrapText(slide.body, W - 168, '500 42px -apple-system, "PingFang SC", sans-serif', 70);
    for (const ln of bWrap.lines.slice(0, 11)) { ctx.fillText(ln, 84, y); y += bWrap.lineH; }
  }

  // Footer
  ctx.fillStyle = T.sub; ctx.globalAlpha = 0.72;
  ctx.font = '600 30px -apple-system, "PingFang SC", sans-serif';
  ctx.fillText(author || '@TrendOS 创作者', 84, H - 84);
  ctx.textAlign = 'right';
  ctx.fillText('点赞收藏 · 防止走丢 ↗', W - 84, H - 84);
  ctx.textAlign = 'left'; ctx.globalAlpha = 1;
}

async function renderCards() {
  const defText = S._cardsRaw || `普通人用 AI 搭个人工作台，省下 80% 重复劳动\n\n01｜先抓高倍低粉爆文\n不要闭门造车，每天 5 分钟扫一遍小红书和抖音低粉高赞帖子，直接复用已被市场验证的选题结构。\n\n02｜一鱼四吃，四轨同步改写\n同一份素材，同时生成 X 观点帖、小红书图文、抖音口播和公众号长文，效率直接翻 4 倍。\n\n03｜去掉 AI 味，加上真实细节\n删掉「总而言之」「显而易见」等机器套话，补一句你的亲测数字或踩坑瞬间，互动率立刻起飞。\n\n04｜最后总结：立刻收藏照做\n工具只是放大器，把选题→改写→多图→复盘跑成每日闭环，普通人也能稳定出爆款。`;
  let theme = S._cardTheme || 'obsidian';
  let author = S._cardAuthor || '@TrendOS 创作者';
  let slides = S._cardSlides || [];

  const splitToSlides = (txt) => {
    const blocks = txt.trim().split(/\n{2,}/).map(s => s.trim()).filter(Boolean);
    if (!blocks.length) return [{title: '输入标题', body: '在这里输入你的核心内容'}];
    return blocks.slice(0, 8).map((b, i) => {
      const lines = b.split('\n').map(x => x.trim()).filter(Boolean);
      if (i === 0 && lines.length === 1) return {title: lines[0], body: '滑动查看完整保姆级拆解 →'};
      return {title: lines[0] || `要点 ${i}`, body: lines.slice(1).join('\n') || lines[0]};
    });
  };
  if (!slides.length) slides = splitToSlides(defText);
  let curIdx = 0;

  $('#main').innerHTML = `<div class="page">
    <div class="page-head">
      <div><h1>小红书多图卡片 / 封面批量生成器</h1><p>粘贴文案一键拆成 4~6 张 1080×1440 高清信息图，点击任意卡片微调，一键打包下载 PNG</p></div>
      <div class="row">
        <button class="btn" id="cOcMedia">🎙️ 导入 B站/小宇宙素材</button>
        <button class="btn" id="cDownWxBanner">📐 导出公众号 2.35:1 头图</button>
        <button class="btn" id="cAddSlide">＋ 加一页</button>
        <button class="btn primary" id="cDownAll">⬇ 批量导出全部高清 PNG</button>
      </div>
    </div>
    <div class="cards-studio">
      <div class="panel" style="display:flex;flex-direction:column;gap:12px">
        <div class="row"><b>1. 视觉风格</b><input type="text" id="cAuthor" value="${esc(author)}" style="width:140px" placeholder="角标署名"></div>
        <div class="theme-swatches" id="cThemes">${Object.entries(CARD_THEMES).map(([k, t]) => `<span class="tsw ${k === theme ? 'on' : ''}" data-ct="${k}">${t.name}</span>`).join('')}</div>
        <div>
          <div class="row" style="margin-bottom:6px"><b>2. 整篇文案自动拆卡</b><button class="btn sm primary" id="cAutoSplit">一键拆成多图</button></div>
          <textarea id="cRaw" rows="8" placeholder="空行分段，每段自动生成 1 张卡片…">${esc(defText)}</textarea>
        </div>
        <div style="border-top:1px solid var(--border);padding-top:12px">
          <div class="row" style="margin-bottom:6px"><b id="cEditLab">3. 正在微调第 1 页</b><button class="btn sm red" id="cDelSlide">删此页</button></div>
          <input type="text" id="cSlideTitle" style="width:100%;margin-bottom:8px" placeholder="本页大标题">
          <textarea id="cSlideBody" rows="5" placeholder="本页正文内容…"></textarea>
        </div>
      </div>
      <div class="cards-preview-grid" id="cGrid"></div>
    </div>
  </div>`;

  const syncEditor = () => {
    const sl = slides[curIdx] || slides[0];
    $('#cEditLab').textContent = `3. 正在微调第 ${curIdx + 1} / ${slides.length} 页`;
    $('#cSlideTitle').value = sl.title;
    $('#cSlideBody').value = sl.body;
  };
  const renderAllSlides = () => {
    S._cardSlides = slides; S._cardTheme = theme; S._cardAuthor = author;
    $('#cGrid').innerHTML = slides.map((_, i) => `
      <div class="xhs-slide-wrap ${i === curIdx ? 'sel' : ''}" data-si="${i}">
        <canvas id="xcv_${i}"></canvas>
        <div class="row">
          <span class="small muted">${i === 0 ? '封面页' : `第 ${i + 1} 页`}</span>
          <button class="btn sm ghost" data-sdown="${i}">下载 PNG</button>
        </div>
      </div>`).join('');
    slides.forEach((sl, i) => { const cv = $(`#xcv_${i}`); if (cv) drawXhsSlide(cv, sl, i, slides.length, theme, author); });
    syncEditor();
  };
  const downloadOne = (i) => {
    const cv = $(`#xcv_${i}`); if (!cv) return;
    const a = document.createElement('a');
    a.download = `xhs_card_${String(i + 1).padStart(2, '0')}.png`;
    a.href = cv.toDataURL('image/png');
    a.click();
  };

  renderAllSlides();
  $$('#cThemes .tsw').forEach(el => el.onclick = () => {
    theme = el.dataset.ct;
    $$('#cThemes .tsw').forEach(x => x.classList.toggle('on', x === el));
    renderAllSlides();
  });
  $('#cAuthor').oninput = e => { author = e.target.value; renderAllSlides(); };
  $('#cAutoSplit').onclick = () => { S._cardsRaw = $('#cRaw').value; slides = splitToSlides(S._cardsRaw); curIdx = 0; renderAllSlides(); toast(`已自动拆分为 ${slides.length} 张高清卡片`); };
  $('#cOcMedia').onclick = () => {
    modal(`<div class="row"><h3>🎙️ 从 B站 / 小宇宙播客拉干货转多图</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
      <div class="form" style="margin-top:12px">
        <label>平台</label><select id="ocmPlat"><option value="bilibili">B站高赞视频</option><option value="xiaoyuzhou">小宇宙播客</option></select>
        <label>主题关键词</label><input type="text" id="ocmQ" placeholder="例如：AI Agent / 副业 / 效率工具">
      </div>
      <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn" onclick="closeModal()">取消</button><button class="btn primary" id="ocmGo">拉取并拆成多图</button></div>`);
    $('#ocmGo').onclick = async () => {
      const b = $('#ocmGo'); b.disabled = true; b.textContent = '拉取中…';
      try {
        const r = await api('/api/opencli/media', {method: 'POST', body: {platform: $('#ocmPlat').value, query: $('#ocmQ').value}});
        if (r.ok && r.text) {
          S._cardsRaw = r.text; $('#cRaw').value = r.text; slides = splitToSlides(r.text); curIdx = 0;
          closeModal(); renderAllSlides(); toast(`已从 OpenCLI 拉取素材并拆成 ${slides.length} 张高清卡片`);
        } else toast(r.err || '未拉取到素材', 5000);
      } catch (e) { toast(e.message); }
      b.disabled = false; b.textContent = '拉取并拆成多图';
    };
  };
  $('#cAddSlide').onclick = () => { slides.push({title: `核心要点 ${slides.length}`, body: '在这里补充你的实操步骤或金句…'}); curIdx = slides.length - 1; renderAllSlides(); };
  $('#cDelSlide').onclick = () => { if (slides.length <= 1) return toast('至少保留 1 页'); slides.splice(curIdx, 1); curIdx = Math.max(0, curIdx - 1); renderAllSlides(); };
  $('#cSlideTitle').oninput = e => { slides[curIdx].title = e.target.value; drawXhsSlide($(`#xcv_${curIdx}`), slides[curIdx], curIdx, slides.length, theme, author); };
  $('#cSlideBody').oninput = e => { slides[curIdx].body = e.target.value; drawXhsSlide($(`#xcv_${curIdx}`), slides[curIdx], curIdx, slides.length, theme, author); };
  $('#cGrid').onclick = e => {
    const dl = e.target.closest('[data-sdown]');
    if (dl) return downloadOne(+dl.dataset.sdown);
    const w = e.target.closest('[data-si]');
    if (w) { curIdx = +w.dataset.si; $$('#cGrid .xhs-slide-wrap').forEach((x, i) => x.classList.toggle('sel', i === curIdx)); syncEditor(); }
  };
  $('#cDownWxBanner').onclick = () => {
    const T = CARD_THEMES[theme] || CARD_THEMES.obsidian;
    const cv = document.createElement('canvas');
    cv.width = 900; cv.height = 383;
    const ctx = cv.getContext('2d');
    const g = ctx.createLinearGradient(0, 0, 900, 383);
    g.addColorStop(0, T.bg1); g.addColorStop(1, T.bg2);
    ctx.fillStyle = g; ctx.fillRect(0, 0, 900, 383);
    ctx.fillStyle = T.acc; ctx.fillRect(0, 0, 900, 7);
    ctx.fillStyle = T.badge; ctx.beginPath(); ctx.roundRect(54, 48, 200, 38, 19); ctx.fill();
    ctx.fillStyle = T.acc; ctx.font = '700 20px -apple-system, "PingFang SC", sans-serif';
    ctx.fillText('★ 深度干货 · 精选', 74, 74);
    ctx.fillStyle = T.fg; ctx.font = '800 44px -apple-system, "PingFang SC", sans-serif';
    const title = (slides[0]?.title || '公众号头图标题').trim();
    let line = '', y = 160;
    for (const ch of title) {
      if (ctx.measureText(line + ch).width > 780 && line) { ctx.fillText(line, 54, y); y += 60; line = ch; if (y > 280) break; }
      else line += ch;
    }
    if (line && y <= 280) ctx.fillText(line, 54, y);
    ctx.fillStyle = T.sub; ctx.font = '600 22px -apple-system, "PingFang SC", sans-serif';
    ctx.fillText(author || '@TrendOS 创作者', 54, 336);
    const a = document.createElement('a'); a.download = 'wechat_banner_900x383.png'; a.href = cv.toDataURL('image/png'); a.click();
    toast('已导出 900×383 公众号 2.35:1 高清头图');
  };
  $('#cDownAll').onclick = () => {
    slides.forEach((_, i) => setTimeout(() => downloadOne(i), i * 260));
    toast(`正在批量导出 ${slides.length} 张 1080×1440 高清 PNG…`);
  };
}

/* ---------------- 🎯 对标博主雷达 + 913 公众号对标账号库 + 905 爆款选题库 ---------------- */
async function renderCompetitors() {
  if (!S.bench) {
    S.bench = {tab: 'accounts', cat: '', status: '', region: '', new_only: 0, q: '', sort: 'posts_n', page: 1,
               theme: '', pattern: '', tq: '', tpage: 1, tnew: 0};
  }
  const B = S.bench;
  const tabHead = (aTotal, tTotal, mTotal) => `
    <div class="page-head">
      <div><h1>对标账号与爆款选题库</h1><p>内置 913 个真实公众号对标账号 + 905 条 10万+ 爆款选题，一键套用风格写公众号长文或小红书多图</p></div>
      <div class="row">
        <div class="seg" id="cpTabs">
          <span class="${B.tab === 'accounts' ? 'active' : ''}" data-bt="accounts">公众号账号库 (${aTotal})</span>
          <span class="${B.tab === 'topics' ? 'active' : ''}" data-bt="topics">爆款选题库 (${tTotal})</span>
          <span class="${B.tab === 'mine' ? 'active' : ''}" data-bt="mine">我的雷达 (${mTotal})</span>
        </div>
        <button class="btn primary" id="cpAdd">＋ 建档博主</button>
      </div>
    </div>`;

  const [aData, tData, myRows] = await Promise.all([
    api('/api/bench/accounts?' + new URLSearchParams({cat: B.cat, status: B.status, region: B.region, new_only: B.new_only, q: B.q, sort: B.sort, page: B.page, limit: 40})),
    api('/api/bench/topics?' + new URLSearchParams({theme: B.theme, pattern: B.pattern, new_only: B.tnew, q: B.tq, page: B.tpage, limit: 40})),
    api('/api/competitors'),
  ]);

  let bodyHtml = '';
  if (B.tab === 'accounts') {
    const pages = Math.max(1, Math.ceil(aData.total / aData.limit));
    const stMap = {ever: '<span class="dtag free">常青</span>', cur: '<span class="dtag low">本期</span>', old: '<span class="badge">往期</span>'};
    bodyHtml = `
      <div class="kpi-4">
        <div class="kpi-tile spot"><b>${aData.all_total}</b><span>在库公众号总数</span></div>
        <div class="kpi-tile spot"><b style="color:var(--accent-green)">${aData.ever_count}</b><span>跨期常青账号</span></div>
        <div class="kpi-tile spot"><b style="color:var(--warn)">${aData.new_count}</b><span>本期新收录</span></div>
        <div class="kpi-tile spot"><b>${aData.total}</b><span>当前筛选命中</span></div>
      </div>
      <div class="deals-filter-card" style="margin-bottom:14px">
        <div class="df-top">
          <div class="seg" id="baSt">
            ${[['', '全部'], ['ever', '常青'], ['cur', '本期'], ['old', '往期']].map(([k, l]) => `<span class="${B.status === k ? 'active' : ''}" data-bs="${k}">${l}</span>`).join('')}
          </div>
          <div class="row" style="gap:8px;flex-wrap:wrap">
            <select id="baReg"><option value="">全部地区</option>${(aData.regions || []).map(r => `<option value="${esc(r)}" ${B.region === r ? 'selected' : ''}>${esc(r)}</option>`).join('')}</select>
            <select id="baSort"><option value="posts_n" ${B.sort === 'posts_n' ? 'selected' : ''}>按发文量排序</option><option value="growth" ${B.sort === 'growth' ? 'selected' : ''}>按一年新增排序</option></select>
            <label class="small ink2"><input type="checkbox" id="baNew" ${B.new_only ? 'checked' : ''}> 只看新收录</label>
            <input type="text" id="baQ" value="${esc(B.q)}" placeholder="搜账号名、细分或地区…" style="width:210px">
          </div>
        </div>
        <div class="df-row">
          <span class="df-lab">领域</span>
          <span class="df-chip ${!B.cat ? 'on' : ''}" data-bcat="">全部</span>
          ${(aData.cats || []).map(c => `<span class="df-chip ${B.cat === c.name ? 'on' : ''}" data-bcat="${esc(c.name)}">${esc(c.name)}<span class="n">${c.count}</span></span>`).join('')}
        </div>
      </div>
      <div class="panel" style="padding:0;overflow:auto">
        <table>
          <tr><th>公众号名称</th><th>领域 / 细分</th><th>发文量</th><th>日更</th><th>地区</th><th>状态</th><th>一年新增</th><th>操作</th></tr>
          ${(() => {
            const catVis = (cat = '') => {
              if (/美食|饮品/.test(cat)) return {ico: '🍜', bg: 'linear-gradient(135deg,#f97316,#ea580c)'};
              if (/科技|数码|AI|软件|小程序/.test(cat)) return {ico: '💻', bg: 'linear-gradient(135deg,#2563eb,#4f46e5)'};
              if (/历史|近代|文化|书画|艺术/.test(cat)) return {ico: '🏛️', bg: 'linear-gradient(135deg,#b45309,#78350f)'};
              if (/汽车|摩托/.test(cat)) return {ico: '🚗', bg: 'linear-gradient(135deg,#334155,#0f172a)'};
              if (/情感|女性|育儿|教育/.test(cat)) return {ico: '💗', bg: 'linear-gradient(135deg,#ec4899,#be185d)'};
              if (/健康|养生|养老|民生/.test(cat)) return {ico: '🌿', bg: 'linear-gradient(135deg,#10b981,#047857)'};
              if (/财经|搞钱|商业|职场/.test(cat)) return {ico: '💰', bg: 'linear-gradient(135deg,#eab308,#ca8a04)'};
              if (/影视|娱乐|游戏|动漫/.test(cat)) return {ico: '🎬', bg: 'linear-gradient(135deg,#8b5cf6,#6d28d9)'};
              if (/旅游|摄影|自然|地理/.test(cat)) return {ico: '🗺️', bg: 'linear-gradient(135deg,#06b6d4,#0284c7)'};
              if (/军事|国际|时政/.test(cat)) return {ico: '🛡️', bg: 'linear-gradient(135deg,#dc2626,#991b1b)'};
              return {ico: '📰', bg: 'linear-gradient(135deg,#6366f1,#4338ca)'};
            };
            const maxPosts = Math.max(500, ...((aData.items || []).map(x => Number(x.posts_n) || 0)));
            return (aData.items || []).map(a => {
              const cv = catVis(a.cat);
              const volPct = Math.max(8, Math.min(100, Math.round(((Number(a.posts_n) || 0) / maxPosts) * 100)));
              return `<tr>
                <td>
                  <div class="acc-cell">
                    <span class="acc-ava" style="background:${cv.bg}" title="${esc(a.cat)}">${cv.ico}</span>
                    <div>
                      <b>${esc(a.name)}</b> ${a.new ? '<span class="dtag limit">新</span>' : ''}
                    </div>
                  </div>
                </td>
                <td><span class="acc-cat-chip">${cv.ico} ${esc(a.cat)}</span>${a.sub ? `<div class="small muted" style="margin-top:3px">${esc(a.sub)}</div>` : ''}</td>
                <td>
                  <div class="acc-vol">
                    <span class="mono" style="font-weight:700">${esc(a.posts || a.posts_n)}</span>
                    <div class="acc-vol-track"><div class="acc-vol-fill" style="width:${volPct}%"></div></div>
                  </div>
                </td>
                <td class="mono small">${esc(a.daily || '-')}</td>
                <td class="small muted">${esc(a.region || '-')}</td>
                <td>${stMap[a.status] || ''}</td>
                <td>${a.growth ? `<span class="acc-grow-pill">▲ +${a.growth}</span>` : '<span class="muted small">-</span>'}</td>
                <td>
                  <button class="btn sm ghost" data-btrack="${esc(a.name)}" data-bcat2="${esc(a.cat)}">加入雷达</button>
                  <button class="btn sm primary" data-bwx="${esc(a.name + '（' + a.cat + '）赛道爆款')}">写同赛道</button>
                </td>
              </tr>`;
            }).join('') || '<tr><td colspan="8" class="muted">无匹配账号</td></tr>';
          })()}
        </table>
      </div>
      ${pages > 1 ? `<div class="row" style="margin-top:14px;justify-content:center">
        <button class="btn sm" id="baPrev" ${B.page <= 1 ? 'disabled' : ''}>上一页</button>
        <span class="muted small">${B.page} / ${pages}</span>
        <button class="btn sm" id="baNext" ${B.page >= pages ? 'disabled' : ''}>下一页</button>
      </div>` : ''}`;
  } else if (B.tab === 'topics') {
    const pages = Math.max(1, Math.ceil(tData.total / tData.limit));
    bodyHtml = `
      <div class="kpi-4">
        <div class="kpi-tile spot"><b>${tData.all_total}</b><span>爆款选题总数</span></div>
        <div class="kpi-tile spot"><b style="color:var(--danger)">${tData.hot_10w}</b><span>10万+ 爆文标题</span></div>
        <div class="kpi-tile spot"><b>${(tData.patterns || []).length}</b><span>高频标题套路</span></div>
        <div class="kpi-tile spot"><b>${tData.total}</b><span>当前筛选命中</span></div>
      </div>
      <div class="deals-filter-card" style="margin-bottom:14px">
        <div class="df-top">
          <div class="df-row" style="flex:1">
            <span class="df-lab">套路</span>
            <span class="df-chip ${!B.pattern ? 'on' : ''}" data-bpat="">全部</span>
            ${(tData.patterns || []).map(p => `<span class="df-chip ${B.pattern === p.name ? 'on' : ''}" data-bpat="${esc(p.name)}">${esc(p.name)}<span class="n">${p.count}</span></span>`).join('')}
          </div>
          <input type="text" id="btQ" value="${esc(B.tq)}" placeholder="搜爆款标题或关键词…" style="width:220px">
        </div>
        <div class="df-row">
          <span class="df-lab">主题</span>
          <span class="df-chip ${!B.theme ? 'on' : ''}" data-bth="">全部</span>
          ${(tData.themes || []).map(t => `<span class="df-chip ${B.theme === t.name ? 'on' : ''}" data-bth="${esc(t.name)}">${esc(t.name)}<span class="n">${t.count}</span></span>`).join('')}
        </div>
      </div>
      <div class="panel" style="padding:0;overflow:auto">
        <table>
          <tr><th>阅读量</th><th>爆款选题标题</th><th>主题</th><th>标题套路</th><th>一键创作</th></tr>
          ${(tData.items || []).map(t => {
            const is10w = (t.reads_n || 0) >= 100000;
            return `<tr>
              <td style="white-space:nowrap"><span class="wb-badge ${is10w ? 'red' : ''}">${esc(t.reads || t.reads_n)}</span></td>
              <td class="wrap-col" style="font-weight:550;color:var(--ink);min-width:240px">${esc(t.title)}</td>
              <td class="small muted" style="white-space:nowrap">${esc(t.theme || '-')}</td>
              <td style="white-space:nowrap">${(t.patterns || []).map(p => `<span class="comp-hook" style="margin-right:4px">${esc(p)}</span>`).join('')}</td>
              <td style="white-space:nowrap">
                <button class="btn sm primary" data-bpack="${esc(t.title)}">⚡ 全套发布包</button>
                <button class="btn sm" data-bwx="${esc(t.title)}">写公众号</button>
                <button class="btn sm ghost" data-copy="${esc(t.title)}">复制</button>
              </td>
            </tr>`;
          }).join('') || '<tr><td colspan="5" class="muted">无匹配选题</td></tr>'}
        </table>
      </div>
      ${pages > 1 ? `<div class="row" style="margin-top:14px;justify-content:center">
        <button class="btn sm" id="btPrev" ${B.tpage <= 1 ? 'disabled' : ''}>上一页</button>
        <span class="muted small">${B.tpage} / ${pages}</span>
        <button class="btn sm" id="btNext" ${B.tpage >= pages ? 'disabled' : ''}>下一页</button>
      </div>` : ''}`;
  } else {
    bodyHtml = `<div class="comp-grid" id="cpGrid">${myRows.map(c => `
      <div class="comp-card spot" data-cid="${c.id}">
        <div class="row">
          <div><b style="font-size:15.5px">${esc(c.name)}</b> <span class="badge">${esc(c.platform)}</span></div>
          <button class="btn sm ghost red" data-cpdel="${c.id}">删除</button>
        </div>
        ${c.niche ? `<div class="small muted">赛道：${esc(c.niche)}</div>` : ''}
        <div class="comp-hooks">${(c.hooks || []).map(h => `<span class="comp-hook">${esc(h)}</span>`).join('')}</div>
        <div class="small ink2" style="background:rgba(255,255,255,0.03);padding:9px 11px;border-radius:8px;line-height:1.55">${esc(c.style_prompt)}</div>
        <div style="display:flex;flex-direction:column;gap:4px">
          ${(c.samples || []).slice(0, 3).map(s => `<div class="small muted" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">• ${esc(s)}</div>`).join('')}
        </div>
        <div class="row" style="margin-top:auto;padding-top:8px;border-top:1px solid var(--border)">
          <input type="text" class="cp-topic" placeholder="输入你的新选题，按 TA 风格仿写…" style="flex:1">
          <button class="btn sm primary" data-cpmimic="${c.id}">⚡ 套用风格</button>
        </div>
      </div>`).join('')}</div>`;
  }

  $('#main').innerHTML = `<div class="page">${tabHead(aData.all_total, tData.all_total, myRows.length)}${bodyHtml}</div>`;

  $$('#cpTabs span').forEach(s => s.onclick = () => { B.tab = s.dataset.bt; renderCompetitors(); });
  // Accounts tab bindings
  $$('#baSt span').forEach(s => s.onclick = () => { B.status = s.dataset.bs; B.page = 1; renderCompetitors(); });
  $$('[data-bcat]').forEach(s => s.onclick = () => { B.cat = s.dataset.bcat; B.page = 1; renderCompetitors(); });
  if ($('#baReg')) $('#baReg').onchange = e => { B.region = e.target.value; B.page = 1; renderCompetitors(); };
  if ($('#baSort')) $('#baSort').onchange = e => { B.sort = e.target.value; B.page = 1; renderCompetitors(); };
  if ($('#baNew')) $('#baNew').onchange = e => { B.new_only = e.target.checked ? 1 : 0; B.page = 1; renderCompetitors(); };
  let tmA; if ($('#baQ')) $('#baQ').oninput = e => { clearTimeout(tmA); tmA = setTimeout(() => { B.q = e.target.value; B.page = 1; renderCompetitors(); }, 250); };
  if ($('#baPrev')) $('#baPrev').onclick = () => { B.page--; renderCompetitors(); };
  if ($('#baNext')) $('#baNext').onclick = () => { B.page++; renderCompetitors(); };

  // Topics tab bindings
  $$('[data-bth]').forEach(s => s.onclick = () => { B.theme = s.dataset.bth; B.tpage = 1; renderCompetitors(); });
  $$('[data-bpat]').forEach(s => s.onclick = () => { B.pattern = s.dataset.bpat; B.tpage = 1; renderCompetitors(); });
  let tmT; if ($('#btQ')) $('#btQ').oninput = e => { clearTimeout(tmT); tmT = setTimeout(() => { B.tq = e.target.value; B.tpage = 1; renderCompetitors(); }, 250); };
  if ($('#btPrev')) $('#btPrev').onclick = () => { B.tpage--; renderCompetitors(); };
  if ($('#btNext')) $('#btNext').onclick = () => { B.tpage++; renderCompetitors(); };

  $('#main').onclick = async e => {
    const pk = e.target.closest('[data-bpack]');
    if (pk) {
      pk.disabled = true; pk.textContent = '生成中…';
      toast('Codex 正在为你一键生成全平台发布包（公众号 + 5张小红书多图 + X + 抖音）…', 5000);
      try {
        const r = await api('/api/publish_pack', {method: 'POST', body: {topic: pk.dataset.bpack}});
        S.art = {mode: 'edit', curId: r.article.id, plat: 'wechat', monthOffset: 0};
        goView('drafts');
      } catch (err) { toast('生成失败：' + err.message); pk.disabled = false; pk.textContent = '⚡ 全套发布包'; }
      return;
    }
    const trk = e.target.closest('[data-btrack]');
    if (trk) {
      await api('/api/competitors', {method: 'POST', body: {name: trk.dataset.btrack, platform: '公众号', niche: trk.dataset.bcat2, samples: ''}});
      toast(`已将「${trk.dataset.btrack}」加入我的对标雷达`); return;
    }
    const wx = e.target.closest('[data-bwx]');
    if (wx) { S._wxSeed = {title: wx.dataset.bwx, content: wx.dataset.bwx}; goView('wechat'); toast('已带入公众号排版与 AI 扩写工作台'); return; }
    const crd = e.target.closest('[data-bcards]');
    if (crd) { S._cardsRaw = crd.dataset.bcards + '\n\n01｜核心观点拆解\n把这篇 10万+ 爆款选题改成你的真实经历与干货步骤。\n\n02｜实操方法清单\n列出 3 条读者看完立刻就能照做的行动建议。\n\n03｜收藏总结\n点个赞和收藏，防止刷着刷着找不到了。'; S._cardSlides = []; goView('cards'); return; }
  };

  $('#cpAdd').onclick = () => {
    modal(`<div class="row"><h3>建档新对标博主</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
      <div class="form" style="margin-top:14px">
        <label>博主昵称</label><input type="text" id="cnName" placeholder="例如：某某AI实战派">
        <label>主平台</label><select id="cnPlat"><option>小红书</option><option>抖音</option><option>X</option><option>公众号</option></select>
        <label>赛道标签</label><input type="text" id="cnNiche" placeholder="例如：AI 工具 / 副业变现">
        <label>主页链接(选填)</label><input type="text" id="cnUrl" placeholder="https://...">
        <label>代表爆款标题</label><div><div class="row" style="margin-bottom:6px"><span class="small muted">可手动粘贴，或直接用 OpenCLI 从平台自动抓</span><button class="btn sm" id="cnOcGrab">⚡ 自动抓 TA 爆款</button></div><textarea id="cnSamp" rows="5" placeholder="粘贴 TA 的 3~8 条高赞标题（每行一条），系统自动拆解钩子公式"></textarea></div>
      </div>
      <div class="row" style="margin-top:16px;justify-content:flex-end"><button class="btn" onclick="closeModal()">取消</button><button class="btn primary" id="cnGo">自动拆解并建档</button></div>`);
    $('#cnOcGrab').onclick = async () => {
      const q = $('#cnName').value.trim() || $('#cnNiche').value.trim();
      if (!q) return toast('请先输入博主昵称或赛道关键词');
      const b = $('#cnOcGrab'); b.disabled = true; b.textContent = '抓取中…';
      try {
        const r = await api('/api/opencli/competitor', {method: 'POST', body: {platform: $('#cnPlat').value, query: q}});
        if (r.ok && r.titles?.length) { $('#cnSamp').value = r.titles.join('\n'); toast(`已抓到 ${r.titles.length} 条爆款标题`); }
        else toast(r.err || '未抓到标题', 5000);
      } catch (e) { toast(e.message); }
      b.disabled = false; b.textContent = '⚡ 自动抓 TA 爆款';
    };
    $('#cnGo').onclick = async () => {
      try {
        await api('/api/competitors', {method: 'POST', body: {name: $('#cnName').value, platform: $('#cnPlat').value, niche: $('#cnNiche').value, handle_url: $('#cnUrl').value, samples: $('#cnSamp').value}});
        toast('对标博主已建档并拆解爆款公式'); B.tab = 'mine'; closeModal(); renderCompetitors();
      } catch (e) { toast(e.message); }
    };
  };

  if ($('#cpGrid')) $('#cpGrid').onclick = async e => {
    const del = e.target.closest('[data-cpdel]');
    if (del) { await api(`/api/competitors/${del.dataset.cpdel}`, {method: 'DELETE'}); renderCompetitors(); return; }
    const m = e.target.closest('[data-cpmimic]');
    if (!m) return;
    const card = m.closest('[data-cid]');
    const topic = $('.cp-topic', card).value.trim();
    if (!topic) return toast('请先输入你的新选题');
    m.disabled = true; m.textContent = '仿写中…';
    try {
      const r = await api(`/api/competitors/${m.dataset.cpmimic}/mimic`, {method: 'POST', body: {topic}});
      modal(`<div class="row"><h3>对标风格爆款已生成</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
        <div class="callout" style="margin:12px 0;font-size:12.5px">${esc(r.why || '')}</div>
        <div style="margin-bottom:12px"><b>3 个高点击备选标题：</b>${(r.titles || []).map(t => `<div class="wb-row" style="margin-top:6px"><span class="wb-row-t">${esc(t)}</span><button class="btn sm" data-copy="${esc(t)}">复制</button></div>`).join('')}</div>
        <div class="panel"><div class="row" style="margin-bottom:8px"><b>完整正文</b><div class="row" style="gap:6px"><button class="btn sm" data-copy="${esc(r.body || '')}">复制正文</button><button class="btn sm primary" id="cpToCards">转小红书多图 →</button></div></div><pre style="white-space:pre-wrap;font:inherit;margin:0;line-height:1.7">${esc(r.body || '')}</pre></div>`);
      $('#cpToCards').onclick = () => { S._cardsRaw = (r.titles?.[0] || topic) + '\n\n' + (r.body || ''); S._cardSlides = []; closeModal(); goView('cards'); };
    } catch (err) { toast(err.message); }
    m.disabled = false; m.textContent = '⚡ 套用风格';
  };
}

/* ---------------- 📡 推送中枢（微信 / 飞书 / 钉钉 / Telegram 早报 & 羊毛秒推） ---------------- */
async function renderNotify() {
  const data = await api('/api/notify');
  const c = data.cfg;
  $('#main').innerHTML = `<div class="page">
    <div class="page-head">
      <div><h1>早报与高分羊毛秒推中枢</h1><p>每日定时推送全网爆款早报 + 命中高分/AI网关羊毛秒推到微信、飞书、钉钉或 Telegram</p></div>
      <div class="row">
        <button class="btn" id="ntTest">⚡ 立即发一次测试早报</button>
        <button class="btn primary" id="ntSave">保存推送配置</button>
      </div>
    </div>
    <div class="two">
      <div class="panel">
        <h4 style="margin-top:0">推送开关与渠道配置（任填 1 个即可生效）</h4>
        <div class="form">
          <label>总开关</label><label class="small"><input type="checkbox" id="ntEn" ${c.enabled ? 'checked' : ''}> 开启每日定时早报与羊毛秒推</label>
          <label>早报时间</label><input type="text" id="ntTime" value="${esc(c.daily_time)}" placeholder="08:30">
          <label>高分羊毛秒推</label><label class="small"><input type="checkbox" id="ntInst" ${c.instant_deals ? 'checked' : ''}> 新帖综合分 ≥ <input type="number" id="ntMin" value="${c.min_deal_score}" style="width:64px"> 或命中 AI网关 时秒推</label>
          <label>飞书 Webhook</label><input type="text" id="ntFs" value="${esc(c.feishu_webhook)}" placeholder="https://open.feishu.cn/open-apis/bot/v2/hook/...">
          <label>钉钉 Webhook</label><input type="text" id="ntDd" value="${esc(c.dingtalk_webhook)}" placeholder="https://oapi.dingtalk.com/robot/send?access_token=...">
          <label>企业微信 Webhook</label><input type="text" id="ntWc" value="${esc(c.wecom_webhook)}" placeholder="https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=...">
          <label>微信 PushPlus</label><input type="text" id="ntPp" value="${esc(c.pushplus_token)}" placeholder="PushPlus Token（关注公众号免费领）">
          <label>微信 Server酱</label><input type="text" id="ntSc" value="${esc(c.serverchan_key)}" placeholder="SCT... SendKey">
          <label>Telegram Bot</label><input type="text" id="ntTgT" value="${esc(c.tg_token)}" placeholder="Bot Token">
          <label>Telegram ChatID</label><input type="text" id="ntTgC" value="${esc(c.tg_chat_id)}" placeholder="Chat ID">
        </div>
      </div>
      <div style="display:flex;flex-direction:column;gap:14px">
        <div class="panel">
          <div class="row" style="margin-bottom:8px"><b>今日早报实时预览</b><button class="btn sm ghost" data-copy="${esc(data.preview_body)}">复制早报</button></div>
          <pre style="white-space:pre-wrap;font-size:12.5px;line-height:1.65;color:var(--ink-2);max-height:320px;overflow:auto;margin:0">${esc(data.preview_body)}</pre>
        </div>
        <div class="panel">
          <b style="display:block;margin-bottom:8px">最近推送记录</b>
          ${(data.logs || []).slice(0, 6).map(l => `<div class="wb-row"><span class="wb-row-t">${esc(l.title)}</span><span class="wb-badge ${l.ok ? 'green' : 'red'}">${l.ok ? '成功' : '失败'}</span><span class="small muted">${ago(l.at)}</span></div>`).join('') || '<div class="muted small">暂无推送记录</div>'}
        </div>
      </div>
    </div>
  </div>`;

  const collect = () => ({
    enabled: $('#ntEn').checked, daily_time: $('#ntTime').value.trim() || '08:30',
    instant_deals: $('#ntInst').checked, min_deal_score: parseFloat($('#ntMin').value) || 16,
    feishu_webhook: $('#ntFs').value.trim(), dingtalk_webhook: $('#ntDd').value.trim(),
    wecom_webhook: $('#ntWc').value.trim(), pushplus_token: $('#ntPp').value.trim(),
    serverchan_key: $('#ntSc').value.trim(), tg_token: $('#ntTgT').value.trim(), tg_chat_id: $('#ntTgC').value.trim(),
  });
  $('#ntSave').onclick = async () => { await api('/api/notify', {method: 'POST', body: collect()}); toast('推送配置已保存'); };
  $('#ntTest').onclick = async () => {
    const b = $('#ntTest'); b.disabled = true; b.textContent = '发送中…';
    try {
      const r = await api('/api/notify/test', {method: 'POST', body: collect()});
      toast(r.ok ? '推送成功！请查收消息' : (r.msg || '部分渠道推送失败，请检查 Webhook/Token'));
      renderNotify();
    } catch (e) { toast(e.message); b.disabled = false; b.textContent = '⚡ 立即发一次测试早报'; }
  };
}

/* ---------------- 📊 账号复盘 & 爆款数据看板 ---------------- */
async function renderAnalytics() {
  const a = await api('/api/analytics');
  const maxP = Math.max(1, ...(a.by_platform || []).map(x => x.views || x.count));
  const maxC = Math.max(1, ...(a.by_category || []).map(x => x.views || x.count));
  $('#main').innerHTML = `<div class="page">
    <div class="page-head">
      <div><h1>账号复盘 & 爆款数据看板</h1><p>追踪已发作品播放/点赞与互动率，自动提炼你的黄金发布时段与高转化赛道</p></div>
      <button class="btn primary" id="anLog">＋ 登记新发帖</button>
    </div>
    <div class="kpi-4">
      <div class="kpi-tile spot"><b>${a.total_posts}</b><span>累计已发作品</span></div>
      <div class="kpi-tile spot"><b>${a.total_views.toLocaleString()}</b><span>累计总播放 / 曝光</span></div>
      <div class="kpi-tile spot"><b>${a.total_likes.toLocaleString()}</b><span>累计总点赞</span></div>
      <div class="kpi-tile spot"><b style="color:var(--accent-green)">${a.eng_rate}%</b><span>平均赞播比 · 黄金时段 ${String(a.best_hour).padStart(2, '0')}:00</span></div>
    </div>
    <div class="panel" style="margin-bottom:16px">
      <b style="display:block;margin-bottom:8px">⚡ 复盘增长洞察</b>
      ${(a.insights || []).map(s => `<div class="small ink2" style="margin:5px 0">• ${esc(s).replace(/\*\*(.+?)\*\*/g, '<b style="color:var(--accent)">$1</b>')}</div>`).join('')}
    </div>
    <div class="two" style="margin-bottom:16px">
      <div class="panel">
        <b style="display:block;margin-bottom:10px">各平台表现分布</b>
        ${(a.by_platform || []).map(p => `<div class="bar-row"><span>${esc(p.name)}</span><div class="bar-track"><div class="bar-fill" style="width:${Math.max(8, Math.round(((p.views || p.count) / maxP) * 100))}%"></div></div><span class="mono small">${p.views || p.count + '条'}</span></div>`).join('') || '<div class="muted small">暂无数据</div>'}
      </div>
      <div class="panel">
        <b style="display:block;margin-bottom:10px">内容分类表现分布</b>
        ${(a.by_category || []).map(c => `<div class="bar-row"><span>${esc(c.name)}</span><div class="bar-track"><div class="bar-fill" style="width:${Math.max(8, Math.round(((c.views || c.count) / maxC) * 100))}%"></div></div><span class="mono small">${c.views || c.count + '条'}</span></div>`).join('') || '<div class="muted small">暂无数据</div>'}
      </div>
    </div>
    <div class="panel">
      <b style="display:block;margin-bottom:10px">已发布作品明细（直接修改播放 / 点赞实时保存）</b>
      <table><tr><th>平台</th><th>分类</th><th>标题</th><th>播放/阅读</th><th>点赞</th><th>发布时间</th><th>操作</th></tr>
        ${(a.posts || []).map(p => `<tr data-pid="${p.id}">
          <td><span class="badge">${esc(p.platform)}</span></td>
          <td>${esc(p.category)}</td>
          <td>${p.url ? `<a href="${esc(p.url)}" target="_blank" style="color:var(--accent)">${esc(p.title)}</a>` : esc(p.title)}</td>
          <td><input type="number" class="an-v" value="${p.views || 0}" style="width:82px"></td>
          <td><input type="number" class="an-l" value="${p.likes || 0}" style="width:72px"></td>
          <td class="muted small">${ago(p.posted_at)}</td>
          <td><button class="btn sm" data-ansave="${p.id}">保存</button></td>
        </tr>`).join('') || '<tr><td colspan="7" class="muted">暂无已发记录，点右上角「登记新发帖」开始沉淀你的爆款数据</td></tr>'}
      </table>
    </div>
  </div>`;
  $('#anLog').onclick = () => openLogPost();
  $('#main').onclick = async e => {
    const b = e.target.closest('[data-ansave]'); if (!b) return;
    const tr = b.closest('tr');
    await api(`/api/posts/${b.dataset.ansave}`, {method: 'PATCH', body: {views: +$('.an-v', tr).value, likes: +$('.an-l', tr).value}});
    toast('数据已更新'); renderAnalytics();
  };
}

/* ---------------- 🌍 全球作战台 (Intel War Room · 零套娃沉浸全屏) ---------------- */
async function renderWarroom() {
  $('#main').classList.add('fullbleed');
  $('#main').innerHTML = `<iframe class="wr-frame" id="wrFrame" src="/warroom/index.html?embed=1&t=${Date.now()}"></iframe>`;
}

window.addEventListener('message', async e => {
  if (!e.data || e.data.type !== 'warroom_import' || !e.data.url) return;
  toast('正在导入全球情报并生成四轨文案…');
  try {
    const it = await api('/api/import', {method: 'POST', body: {url: e.data.url}});
    openRewrite(it.id);
  } catch (err) { toast('导入失败：' + err.message); }
});

/* ---------------- 🎨 AI 生图台 (连通 ChatGPT2API 号池 / 万相 / CogView / 硅基流动 / 即梦) ---------------- */
const IMG_STYLE_LIST = [
  ['holo', 'VisionOS 全息玻璃'],
  ['editorial', '纽约客社论插画'],
  ['xhs_photo', '小红书晨光实拍'],
  ['isometric', '3D 等距微缩工坊'],
  ['oriental', '新中式宋韵水墨'],
  ['cyber_blueprint', '极客发光蓝图'],
];

async function renderImgStudio() {
  const [bk, assets] = await Promise.all([api('/api/backends'), api('/api/assets?kind=ai')]);
  const imgBks = bk.image_backends || [];
  let ratio = S._imgRatio || '16:9';
  let style = S._imgStyle || 'holo';
  const seedPrompt = S._imgSeed || ''; S._imgSeed = '';
  const items = assets.items || [];
  const latest = items[0];

  $('#main').innerHTML = `<div class="page">
    <div class="page-head">
      <div><h1>🎨 AI 视觉生图台</h1><p>直连 ChatGPT2API 本机号池 / 通义万相 / 智谱 CogView / 硅基流动 / 即梦，生成封面与配图自动归入素材库</p></div>
      <div class="row">
        <button class="btn" id="isGoPrompts">❝ 挑选大师提示词</button>
        <button class="btn" id="isCfgPool">⚙️ 管理生图号池 (${imgBks.length})</button>
      </div>
    </div>

    <div class="img-studio-grid">
      <div class="panel" style="display:flex;flex-direction:column;gap:13px">
        <div>
          <div class="row" style="margin-bottom:6px"><b class="small">1. 生图后端引擎</b><a class="small" style="color:var(--accent-ink);cursor:pointer" id="isAddPool">＋ 添加供应商</a></div>
          <select id="isBackend" style="width:100%">
            <option value="">自动容灾调度（${imgBks.length ? esc(imgBks[0].name + ' · ' + imgBks[0].model) : '免 Key 视觉引擎'}）</option>
            ${imgBks.map(b => `<option value="${b.id}">${esc(b.name)} · ${esc(b.model)}</option>`).join('')}
          </select>
        </div>

        <div>
          <b class="small" style="display:block;margin-bottom:6px">2. 平台画幅比例</b>
          <div class="ratio-pills" id="isRatios">
            ${[['16:9', '16:9 横图'], ['2.35:1', '2.35 公众号'], ['3:4', '3:4 小红书'], ['1:1', '1:1 方图'], ['9:16', '9:16 竖屏']].map(([r, l]) => `<div class="rpill ${ratio === r ? 'on' : ''}" data-ir="${r}">${l}</div>`).join('')}
          </div>
        </div>

        <div>
          <b class="small" style="display:block;margin-bottom:6px">3. 艺术审美滤镜</b>
          <div class="theme-swatches" id="isStyles">
            ${IMG_STYLE_LIST.map(([k, l]) => `<span class="tsw ${style === k ? 'on' : ''}" data-ist="${k}">${l}</span>`).join('')}
          </div>
        </div>

        <div>
          <div class="row" style="margin-bottom:6px"><b class="small">4. 画面描述 / 提示词</b><button class="btn sm ghost" id="isPolish">✨ AI 扩写大师词</button></div>
          <textarea id="isPrompt" rows="5" placeholder="输入文章标题或画面想法（例如：一人公司用 AI 智能体自动化工作流，悬浮全息仪表盘）…">${esc(seedPrompt || '未来感个人创作者全息控制台，悬浮透明数据卡片与脉冲光轨')}</textarea>
        </div>

        <button class="btn primary" id="isGenBtn" style="padding:10px;font-size:14px">🎨 立即生成高清视觉图</button>
      </div>

      <div>
        <div class="panel" id="isStage" style="margin-bottom:16px">
          ${latest ? `<div class="row" style="margin-bottom:10px;flex-wrap:wrap">
            <span class="badge ok">最新生成 · ${esc(latest.sub)}</span>
            <div class="row" style="gap:6px;flex-wrap:wrap">
              <button class="btn sm" data-toart="${esc(latest.url)}">设为文章封面</button>
              <button class="btn sm" data-towx="${esc(latest.url)}">送去公众号排版</button>
              <a class="btn sm primary" href="${esc(latest.url)}" download>⬇ 下载原图</a>
            </div>
          </div>
          <div style="text-align:center;background:#040812;border-radius:10px;padding:12px;border:1px solid var(--border)">
            <img src="${esc(latest.url)}" style="max-width:100%;max-height:430px;border-radius:8px">
          </div>
          <div class="small ink2" style="margin-top:8px">${esc(latest.title)}</div>`
          : `<div class="empty" style="padding:72px 16px">左侧输入任意标题或画面描述，点「🎨 立即生成高清视觉图」即可出图</div>`}
        </div>

        <div class="row" style="margin-bottom:10px"><b>近期 AI 生图画廊 (${items.length})</b><a class="small" style="color:var(--accent-ink);cursor:pointer" onclick="goView('assets')">打开完整素材库 →</a></div>
        <div class="asset-grid" id="isGal">
          ${items.slice(0, 8).map(m => `<div class="asset-card">
            <div class="asset-thumb" data-zoom="${esc(m.url)}"><img src="${esc(m.url)}" loading="lazy"></div>
            <div class="asset-body">
              <div class="asset-title">${esc(m.title)}</div>
              <div class="row"><span class="muted small">${esc(m.sub.split('·')[0])}</span><a class="btn sm ghost" href="${esc(m.url)}" download>下载</a></div>
            </div>
          </div>`).join('')}
        </div>
      </div>
    </div>
  </div>`;

  $('#isGoPrompts').onclick = () => { S._promptFilter = 'image'; goView('prompts'); };
  $('#isCfgPool').onclick = () => goView('settings');
  $('#isAddPool').onclick = () => goView('settings');
  $$('#isRatios [data-ir]').forEach(el => el.onclick = () => { ratio = S._imgRatio = el.dataset.ir; $$('#isRatios [data-ir]').forEach(x => x.classList.toggle('on', x === el)); });
  $$('#isStyles [data-ist]').forEach(el => el.onclick = () => { style = S._imgStyle = el.dataset.ist; $$('#isStyles [data-ist]').forEach(x => x.classList.toggle('on', x === el)); });
  $('#isPolish').onclick = async () => {
    const b = $('#isPolish'); b.disabled = true; b.textContent = '扩写中…';
    try { const r = await api('/api/image/polish', {method: 'POST', body: {prompt: $('#isPrompt').value}}); $('#isPrompt').value = r.prompt; toast('已扩写为大师级生图提示词'); }
    catch (e) { toast(e.message); }
    b.disabled = false; b.textContent = '✨ AI 扩写大师词';
  };
  $('#isGenBtn').onclick = async () => {
    const p = $('#isPrompt').value.trim(); if (!p) return toast('请输入画面描述');
    const b = $('#isGenBtn'); b.disabled = true; b.textContent = '🎨 正在渲染高清画面…';
    try {
      const r = await api('/api/image/generate', {method: 'POST', body: {prompt: p, ratio, style, backend_id: $('#isBackend').value || null}});
      toast(`生图完成（${r.backend}）`); S._imgSeed = p; loadMeta(); renderImgStudio();
    } catch (e) { toast(e.message); b.disabled = false; b.textContent = '🎨 立即生成高清视觉图'; }
  };
  $('#main').onclick = async e => {
    const z = e.target.closest('[data-zoom]');
    if (z) return modal(`<div style="text-align:center"><img src="${z.dataset.zoom}" style="max-width:100%;max-height:82vh;border-radius:8px"></div>`);
    const ta = e.target.closest('[data-toart]');
    if (ta) {
      const created = await api('/api/articles', {method: 'POST', body: {title: $('#isPrompt').value.slice(0, 28) || '新视觉文章', cover: ta.dataset.toart, variants: {origin: ''}}});
      S.art = {mode: 'edit', curId: created.id, plat: 'wechat', monthOffset: 0};
      return goView('drafts');
    }
    const tw = e.target.closest('[data-towx]');
    if (tw) {
      S._wxSeed = {title: '视觉图文新稿', source_label: 'AI生图台', content: `![配图](${tw.dataset.towx})\n\n在这里继续撰写正文…`};
      return goView('wechat');
    }
  };
}

/* ---------------- Aa 模板中心 & ❝ 提示词库 ---------------- */
async function renderTemplates() {
  const {templates} = await api('/api/templates');
  S._tplCache = templates;
  let cat = S._tplCat || '';
  const cats = [...new Set(templates.map(t => t.cat))];
  const shown = cat ? templates.filter(t => t.cat === cat) : templates;

  $('#main').innerHTML = `<div class="page">
    <div class="page-head">
      <div><h1>Aa 模板中心</h1><p>精选高转化公众号深度测评、小红书 5 图清单、X 暴论推文与抖音 60s 口播模板，填空即出成稿</p></div>
      <button class="btn" onclick="goView('prompts')">切换到「❝ 提示词库」→</button>
    </div>
    <div class="pills" id="tplCats">
      <span class="pill ${!cat ? 'active' : ''}" data-tc="">全部模板<span class="c">${templates.length}</span></span>
      ${cats.map(c => `<span class="pill ${cat === c ? 'active' : ''}" data-tc="${esc(c)}">${esc(c)}</span>`).join('')}
    </div>
    <div class="tpl-grid" id="tplGrid">
      ${shown.map(t => `<div class="tpl-card spot">
        <div>
          <div class="row" style="margin-bottom:8px"><span class="badge">${esc(t.cat)}</span><span class="wb-badge green">${esc(t.badge)}</span></div>
          <b style="font-size:15.5px;display:block;margin-bottom:6px">${esc(t.title)}</b>
          <div class="small ink2" style="margin-bottom:10px">${esc(t.desc)}</div>
          <div class="tpl-pre">${esc(t.content.slice(0, 145))}…</div>
        </div>
        <div class="row" style="padding-top:10px;border-top:1px solid var(--border)">
          <span class="small muted">含 ${t.vars.length} 个填空变量</span>
          <button class="btn sm primary" data-usetpl="${esc(t.id)}">⚡ 填空一键开写</button>
        </div>
      </div>`).join('')}
    </div>
  </div>`;

  $$('#tplCats [data-tc]').forEach(p => p.onclick = () => { S._tplCat = p.dataset.tc; renderTemplates(); });
  $$('[data-usetpl]').forEach(btn => btn.onclick = () => {
    const t = templates.find(x => x.id === btn.dataset.usetpl); if (!t) return;
    modal(`<div class="row"><h3>⚡ 套用模板：${esc(t.title)}</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
      <div class="form" style="margin-top:14px">
        ${t.vars.map((v, i) => `<label>${esc(v)}</label><input type="text" data-tv="${i}" placeholder="填入「${esc(v)}」…">`).join('')}
      </div>
      <div class="row" style="margin-top:16px;justify-content:flex-end">
        <button class="btn" onclick="closeModal()">取消</button>
        <button class="btn primary" id="tplGo">${t.platform === 'cards' ? '🖼️ 生成小红书 5 图卡片' : '📝 生成成稿并进入精编'}</button>
      </div>`);
    $('#tplGo').onclick = async () => {
      let out = t.content;
      t.vars.forEach((v, i) => {
        const val = ($(`[data-tv="${i}"]`)?.value || '').trim() || v;
        out = out.split(`{${v}}`).join(val);
      });
      closeModal();
      if (t.platform === 'cards') {
        S._cardsRaw = out; S._cardSlides = []; return goView('cards');
      }
      const title = (out.match(/^#\s+(.+)$/m) || [])[1] || out.split('\n')[0].slice(0, 36);
      const created = await api('/api/articles', {method: 'POST', body: {title, variants: {[t.platform]: out, origin: out}}});
      S.art = {mode: 'edit', curId: created.id, plat: t.platform, monthOffset: 0};
      goView('drafts');
    };
  });
}

async function ensurePromptContent(p) {
  if (p.content && p.content.trim().length >= 16) return p;
  const full = await api(`/api/prompts/${p.id}/detail`);
  p.content = full.content || p.title;
  p.preview_hint = full.preview_hint || p.preview_hint;
  return p;
}

async function openPromptDetail(p, allItems = [], shuffleIdx = -1) {
  const isShuffle = shuffleIdx >= 0 && allItems.length > 1;
  const fullImg = p.cover ? p.cover.replace('.w480.webp', '.webp') : '';
  const paintModal = (item, loading = false) => {
    modal(`<div class="row" style="flex-wrap:wrap;gap:8px">
        <div class="row" style="gap:8px">
          <span class="badge ok">${item.kind === 'video' ? '🎬 视频提示词' : item.kind === 'writing' ? '✍️ 写作指令' : '🖼️ 图片提示词'}</span>
          <span class="badge">${esc(item.category)}</span>
          ${item.model ? `<span class="badge mono">${esc(item.model)}</span>` : ''}
        </div>
        <div class="row" style="gap:6px">
          ${isShuffle ? `<button class="btn sm" id="shPrev">← 上一个</button><span class="small muted mono">${shuffleIdx + 1}/${allItems.length}</span><button class="btn sm primary" id="shNext">下一个 →</button>` : ''}
          <button class="btn sm ghost" onclick="closeModal()">关闭</button>
        </div>
      </div>
      <h3 style="margin:10px 0 4px">${esc(item.title)}</h3>
      ${item.preview_hint ? `<div class="small muted">${esc(item.preview_hint)}</div>` : ''}
      <div class="${fullImg ? 'yoo-split' : ''}" style="margin-top:12px">
        ${fullImg ? `<div style="background:var(--bg);border:1px solid var(--border);border-radius:12px;overflow:hidden;text-align:center">
          <img src="${esc(img(fullImg))}" onerror="this.src='${esc(img(item.cover))}'" style="max-width:100%;max-height:420px;display:block;margin:0 auto">
        </div>` : ''}
        <div>
          <div class="row" style="margin-bottom:8px">
            <b class="small">完整提示词（一键复制即用）</b>
            <div class="row" style="gap:6px">
              <button class="btn sm" id="pdCopyBtn" ${loading ? 'disabled' : ''}>📋 复制完整词</button>
              ${item.kind !== 'writing' ? `<button class="btn sm primary" id="pdToImg" ${loading ? 'disabled' : ''}>🎨 送去 AI 生图台</button>` : ''}
              ${item.source_url ? `<a class="btn sm ghost" href="${esc(item.source_url)}" target="_blank">原图 ↗</a>` : ''}
            </div>
          </div>
          <div class="yoo-prompt-box" id="pdPromptBox">${loading ? '正在拉取完整提示词原文…' : esc(item.content)}</div>
          ${!loading ? `<div class="pr-remix-box">
            <div class="row" style="gap:6px">
              <input type="text" id="pdRemixIn" placeholder="输入换主体/改风格要求（如：把主角换成国风橘猫 / 翻译成中文）…" style="flex:1">
              <button class="btn sm" id="pdTransBtn">🌐 译成中文</button>
              <button class="btn sm primary" id="pdRemixBtn">✨ AI 换主体改写</button>
            </div>
            <div id="pdRemixOut"></div>
          </div>` : ''}
        </div>
      </div>`);
    if ($('#pdCopyBtn') && !loading) $('#pdCopyBtn').onclick = () => copy(item.content);
    if ($('#pdToImg') && !loading) $('#pdToImg').onclick = () => { S._imgSeed = item.content; closeModal(); goView('imgstudio'); };
    if (!loading) {
      const doRemix = async (inst, btn) => {
        const oldTxt = btn.textContent;
        btn.disabled = true; btn.textContent = '改写中…';
        try {
          const r = await api('/api/prompts/remix', {method: 'POST', body: {prompt: item.content, instruction: inst}});
          const out = r.output || '';
          $('#pdRemixOut').innerHTML = `<div style="margin-top:6px">
            <div class="row" style="margin-bottom:5px"><b class="small" style="color:var(--accent-ink)">✨ 改写 / 翻译结果</b>
              <div class="row" style="gap:6px">
                <button class="btn sm" data-copy="${esc(out)}">📋 复制新词</button>
                <button class="btn sm primary" id="pdRemixImg">🎨 用新词去生图</button>
              </div>
            </div>
            <div class="yoo-prompt-box" style="max-height:170px">${esc(out)}</div>
          </div>`;
          if ($('#pdRemixImg')) $('#pdRemixImg').onclick = () => { S._imgSeed = out; closeModal(); goView('imgstudio'); };
        } catch (e) { toast('改写失败：' + e.message); }
        btn.disabled = false; btn.textContent = oldTxt;
      };
      if ($('#pdTransBtn')) $('#pdTransBtn').onclick = () => doRemix('翻译成自然流畅的中文，并保留一份可直接用于生图的英文提示词', $('#pdTransBtn'));
      if ($('#pdRemixBtn')) $('#pdRemixBtn').onclick = () => {
        const inst = $('#pdRemixIn').value.trim();
        if (!inst) return toast('请先输入你想替换的主体或风格要求');
        doRemix(inst, $('#pdRemixBtn'));
      };
      if ($('#pdRemixIn')) $('#pdRemixIn').onkeydown = e => { if (e.key === 'Enter') $('#pdRemixBtn').click(); };
    }
    if (isShuffle) {
      const goSh = ni => openPromptDetail(allItems[(ni + allItems.length) % allItems.length], allItems, (ni + allItems.length) % allItems.length);
      $('#shPrev').onclick = () => goSh(shuffleIdx - 1);
      $('#shNext').onclick = () => goSh(shuffleIdx + 1);
      const onKey = e => {
        if ($('#modal').classList.contains('hidden')) { document.removeEventListener('keydown', onKey); return; }
        if (e.key === 'ArrowLeft') { e.preventDefault(); document.removeEventListener('keydown', onKey); goSh(shuffleIdx - 1); }
        if (e.key === 'ArrowRight') { e.preventDefault(); document.removeEventListener('keydown', onKey); goSh(shuffleIdx + 1); }
      };
      document.addEventListener('keydown', onKey);
    }
  };
  if (!p.content || p.content.trim().length < 16) {
    paintModal(p, true);
    try { await ensurePromptContent(p); } catch (e) { p.content = p.title; }
  }
  paintModal(p, false);
}

const DLB_MOOD_ZH = {
  cozy: '温馨 Cozy', eerie: '诡谲 Eerie', nostalgic: '怀旧 Nostalgic', epic: '史诗 Epic',
  playful: '俏皮 Playful', tense: '悬疑 Tense', dreamy: '梦核 Dreamy', gritty: '冷峻 Gritty',
  elegant: '优雅 Elegant', kinetic: '动感 Kinetic', melancholy: '忧郁 Melancholy', hopeful: '希望 Hopeful',
  futuristic: '赛博 Futuristic', handmade: '手作 Handmade', serene: '静谧 Serene', bold: '鲜明 Bold',
};
const DLB_KIND_ZH = {
  move: '运镜', lens: '镜头', light: '布光', shot: '景别', angle: '机位',
  stock: '胶片', medium: '画风', look: '质感', era: '年代', anime: '动漫',
  palette: '调色板', serif: '衬线体', sans: '无衬线', display: '标题体', script: '手写体', mono: '等宽体',
  folk: '民谣', synth: '合成器', jazz: '爵士', ambient: '氛围', orchestral: '管弦乐', rock: '摇滚', lofi: 'Lo-Fi',
  scroll: '滚动动效', layout: '版式', hover: '微交互', hero: '首屏',
};
const DLB_SUIT_META = {
  film: {label: '🎞️ 胶片与风格', ico: '🎞️'},
  camera: {label: '🎥 镜头与布光', ico: '🎥'},
  color: {label: '🎨 色彩分级', ico: '🎨'},
  score: {label: '🎵 配乐与声景', ico: '🎵'},
  type: {label: '🔤 电影字体', ico: '🔤'},
  web: {label: '🌐 动效网页', ico: '🌐'},
};
const DLB_SCENE_PRESETS = [
  {ico: '🌧️', label: '雨夜街角咖啡馆', subj: 'a corner cafe in the rain at night, glowing warm window reflections on wet asphalt'},
  {ico: '🌃', label: '东京赛博霓虹街头', subj: 'a lone traveler walking through a neon-lit Tokyo alley in the rain at midnight'},
  {ico: '🕯️', label: '复古暖光手工蜡烛店', subj: 'a hand-poured candle glowing on a rustic wooden shelf in an autumn apothecary shop'},
  {ico: '🏜️', label: '公路电影日落敞篷车', subj: 'a vintage convertible cruising down an empty desert highway at sunset'},
  {ico: '🍵', label: '凌晨两点日式便利店', subj: 'a quiet Japanese konbini glowing softly at 2 a.m. on an empty suburban street'},
  {ico: '🏛️', label: '暗黑学院古典图书馆', subj: 'sunbeams slicing through dust motes inside a towering dark wood classical library'},
];
const DLB_ASPECTS = [
  {r: '4:5', label: '4:5 小红书', w: 12, h: 15, fw: 96, fh: 120},
  {r: '16:9', label: '16:9 横屏电影', w: 18, h: 10, fw: 168, fh: 95},
  {r: '9:16', label: '9:16 竖屏视频', w: 10, h: 18, fw: 76, fh: 132},
  {r: '2.39:1', label: '2.39:1 宽银幕', w: 22, h: 9, fw: 196, fh: 82},
  {r: '1:1', label: '1:1 方形封面', w: 13, h: 13, fw: 112, fh: 112},
];
function dlbKindLabel(c) {
  if (!c) return '';
  const k = (c.kind || '').toLowerCase();
  return DLB_KIND_ZH[k] || c.kind || c.suit;
}
function dlbCardArtHtml(c) {
  if (!c) return '<div class="dlb-art" style="background:linear-gradient(135deg,#1e293b,#0f172a)"></div>';
  const tag = `<span class="dlb-suit-tag">${(DLB_SUIT_META[c.suit] || {ico: '🎞️'}).ico} ${esc(dlbKindLabel(c))}</span>`;
  if (c.colors && c.colors.length) {
    return `<div class="dlb-art">
      <div class="dlb-swatches">${c.colors.map(x => `<i style="background:${esc(x.hex)}" title="${esc(x.role || '')} ${esc(x.hex)}"></i>`).join('')}</div>
      <div class="dlb-art-scrim"></div>${tag}
    </div>`;
  }
  if (c.swatch && typeof c.swatch === 'object') {
    const sw = c.swatch;
    const bg = `linear-gradient(180deg, ${sw.sky || '#1e293b'} 0%, ${sw.sun || '#f59e0b'} 54%, ${sw.land || '#0f172a'} 100%)`;
    const dot = sw.extra ? `<span style="position:relative;z-index:1;width:16px;height:16px;border-radius:99px;background:${sw.extra};border:2px solid rgba(255,255,255,.75)"></span>` : '';
    return `<div class="dlb-art" style="background:${bg}"><span class="dlb-film-holes"></span>${tag}${dot}</div>`;
  }
  if (c.photo) {
    const u = `https://directorslookbook.app/faces/${c.id}.jpg`;
    return `<div class="dlb-art" style="background:linear-gradient(135deg,#1e293b,#334155)">
      <img loading="lazy" src="${esc(img(u))}" onerror="this.remove()">
      <div class="dlb-art-scrim"></div>${tag}
    </div>`;
  }
  if (c.suit === 'camera') {
    return `<div class="dlb-art" style="background:linear-gradient(135deg,#0f172a,#1e3a5f)">
      <div class="dlb-art-svg"><svg width="110" height="54" viewBox="0 0 110 54" fill="none" stroke="rgba(255,255,255,.38)" stroke-width="1.4">
        <path d="M12 14V6h12M98 14V6H86M12 40v8h12M98 40v8H86"/>
        <circle cx="55" cy="27" r="13" stroke="rgba(96,165,250,.7)"/>
        <line x1="55" y1="9" x2="55" y2="18"/><line x1="55" y1="36" x2="55" y2="45"/>
        <line x1="36" y1="27" x2="46" y2="27"/><line x1="64" y1="27" x2="74" y2="27"/>
      </svg></div>${tag}
    </div>`;
  }
  if (c.suit === 'score') {
    const bars = [14, 28, 42, 22, 36, 46, 26, 34, 18, 40, 24, 16];
    return `<div class="dlb-art" style="background:linear-gradient(135deg,#311068,#1e1b4b)">
      <div class="dlb-art-svg"><svg width="120" height="48" viewBox="0 0 120 48">
        ${bars.map((bh, i) => `<rect x="${12 + i * 8.5}" y="${(48 - bh) / 2}" width="4" height="${bh}" rx="2" fill="rgba(196,181,253,.55)"/>`).join('')}
      </svg></div>${tag}${c.bpm ? `<span class="dlb-suit-tag">${esc(c.bpm)} BPM</span>` : ''}
    </div>`;
  }
  if (c.suit === 'type') {
    return `<div class="dlb-art" style="background:linear-gradient(135deg,#27272a,#18181b)">
      <div class="dlb-art-svg" style="font-size:38px;font-weight:800;letter-spacing:-.02em;color:rgba(255,255,255,.28);font-family:Georgia,serif">Aa</div>${tag}
    </div>`;
  }
  return `<div class="dlb-art" style="background:linear-gradient(135deg,#064e3b,#0f172a)">
    <div class="dlb-art-svg"><svg width="92" height="50" viewBox="0 0 92 50" fill="none" stroke="rgba(110,231,183,.45)" stroke-width="1.4">
      <rect x="6" y="6" width="80" height="38" rx="5"/><line x1="6" y1="15" x2="86" y2="15"/>
      <rect x="14" y="21" width="26" height="16" rx="2"/><line x1="48" y1="24" x2="76" y2="24"/><line x1="48" y1="31" x2="68" y2="31"/>
    </svg></div>${tag}
  </div>`;
}

async function renderLookbookInPrompts(kc) {
  if (!S._lookbookData) S._lookbookData = await api('/api/lookbook');
  const D = S._lookbookData || {moods: [], examples: [], cards: []};
  const cards = D.cards || [];
  const byId = Object.fromEntries(cards.map(c => [c.id, c]));
  if (!S._dlb) {
    const ex0 = (D.examples || [])[0] || {};
    S._dlb = {
      subject: ex0.subject || 'a car on a wet city street at night',
      aspect: ex0.aspect || '4:5',
      activeExTitle: ex0.title || '',
      activeExImg: ex0.img || '',
      mood: '',
      suit: '',
      q: '',
      limit: 48,
      showAllEx: false,
      prevHand: {},
      hand: {
        camera: byId['camera-truck'] || cards.find(c => c.suit === 'camera'),
        film: byId['film-tungsten-halation-800'] || cards.find(c => c.suit === 'film'),
        color: byId['color-neon-noir'] || cards.find(c => c.suit === 'color'),
        extra: cards.find(c => c.suit === 'score'),
      },
    };
  }
  const st = S._dlb;
  const pickRand = (suit, mood, avoidId) => {
    let pool = cards.filter(c => (suit === 'extra' ? (c.suit === 'score' || c.suit === 'type' || c.suit === 'web') : c.suit === suit));
    if (mood) {
      const mp = pool.filter(c => (c.moods || []).includes(mood));
      if (mp.length) pool = mp;
    }
    if (avoidId && pool.length > 1) pool = pool.filter(c => c.id !== avoidId);
    return pool[Math.floor(Math.random() * pool.length)] || cards[0];
  };
  const buildPrompt = () => {
    const parts = [st.subject.trim() || 'cinematic scene'];
    ['camera', 'film', 'color'].forEach(k => { if (st.hand[k] && st.hand[k].ask) parts.push(st.hand[k].ask); });
    if (st.hand.extra && st.hand.extra.suit === 'type' && st.hand.extra.ask) parts.push(st.hand.extra.ask);
    parts.push(`aspect ratio ${st.aspect}`);
    return parts.join(', ');
  };
  const suitCounts = {all: cards.length};
  cards.forEach(c => { suitCounts[c.suit] = (suitCounts[c.suit] || 0) + 1; });
  const qLow = (st.q || '').trim().toLowerCase();
  const filtered = cards.filter(c => {
    if (st.suit && c.suit !== st.suit) return false;
    if (st.mood && !(c.moods || []).includes(st.mood)) return false;
    if (qLow) {
      const hay = `${c.name} ${c.kind || ''} ${dlbKindLabel(c)} ${(c.aka || []).join(' ')} ${(c.feels || []).join(' ')} ${c.what || ''} ${c.ask || ''}`.toLowerCase();
      if (!hay.includes(qLow)) return false;
    }
    return true;
  });
  const exList = st.showAllEx ? (D.examples || []) : (D.examples || []).slice(0, 12);
  const pickedIds = new Set(Object.values(st.hand).filter(Boolean).map(c => c.id));
  const promptText = buildPrompt();
  const arObj = DLB_ASPECTS.find(a => a.r === st.aspect) || DLB_ASPECTS[0];
  const colorSwatches = (st.hand.color && st.hand.color.colors) ? st.hand.color.colors.map(x => x.hex)
    : (st.hand.film && st.hand.film.swatch) ? [st.hand.film.swatch.sky, st.hand.film.swatch.sun, st.hand.film.swatch.land, st.hand.film.swatch.extra].filter(Boolean)
    : ['#1e293b', '#3b82f6', '#f59e0b', '#0f172a'];
  const monBgStyle = colorSwatches.length >= 2
    ? `background:linear-gradient(135deg, ${colorSwatches[0]}, ${colorSwatches[Math.min(1, colorSwatches.length - 1)]}, ${colorSwatches[colorSwatches.length - 1]})`
    : 'background:#0b0f17';

  $('#main').innerHTML = `<div class="page dlb-wrap">
    <div class="st-banner">
      <div class="st-ban-left">
        <div class="st-ban-title">
          <h1>❝ AI 提示词画廊 · 🎞️ 导演美学卡组</h1>
          <p>先看大片样片挑感觉，再用 4 张导演牌（镜头 · 胶片 · 调色 · 配乐）像打牌一样自由换牌，实时生成专业级英文提示词。</p>
        </div>
      </div>
      <div class="row" style="gap:8px;flex-wrap:wrap">
        <button class="btn primary" id="dlbDeal">🎲 随机发一副导演牌</button>
      </div>
    </div>

    <div class="st-chan-box" id="prKinds">
      <div class="st-chan" data-pk="image"><span>🖼️ 图片提示词</span><span class="cnt">${kc.image}</span></div>
      <div class="st-chan" data-pk="video"><span>🎬 视频提示词</span><span class="cnt">${kc.video}</span></div>
      <div class="st-chan active" data-pk="lookbook"><span>🎞️ 导演美学卡组</span><span class="cnt">${cards.length}</span></div>
      <div class="st-chan" data-pk="writing"><span>✍️ 写作指令</span><span class="cnt">${kc.writing}</span></div>
    </div>

    <!-- 最直观入口：38 套现成电影大片样片，看图点一下直接套用整套 4 张导演牌 -->
    <div>
      <div class="row" style="margin-bottom:8px">
        <b style="font-size:15px">🌟 第一步：看图挑风格（点任意大片样片，一键上齐 4 张导演牌）</b>
        <button class="btn sm ghost" id="dlbExAll">${st.showAllEx ? '收起成横向滑条 ▴' : `展开全部 ${(D.examples || []).length} 套样片 ▾`}</button>
      </div>
      <div class="dlb-ex-ribbon ${st.showAllEx ? 'expanded' : ''}" id="dlbExGrid">
        ${exList.map((ex, i) => `<div class="dlb-ex-card ${st.activeExTitle === ex.title ? 'active' : ''}" data-dex="${i}">
          <span class="dlb-ex-badge">${esc(ex.aspect || '4:5')}</span>
          <img loading="lazy" src="${esc(img('https://directorslookbook.app/' + ex.img))}" alt="${esc(ex.title)}">
          <div class="dlb-ex-ov">
            <b>${esc(ex.title)}</b>
            <span>${esc(ex.subject)}</span>
          </div>
        </div>`).join('')}
      </div>
    </div>

    <!-- 电影监视器 + 3 步极简控制台 -->
    <div class="dlb-studio">
      <div class="dlb-monitor-grid">
        <div class="dlb-monitor">
          <div class="dlb-mon-bg" style="${monBgStyle}">
            ${st.activeExImg ? `<img src="${esc(img('https://directorslookbook.app/' + st.activeExImg))}" onerror="this.remove()">` : ''}
            <div class="dlb-mon-scrim"></div>
          </div>
          <div class="dlb-mon-top">
            <span class="dlb-rec"><i></i>REC · 24FPS</span>
            <span>${esc(st.aspect)} · ${esc(st.mood ? (DLB_MOOD_ZH[st.mood] || st.mood) : '自由美学')}</span>
          </div>
          <div class="dlb-mon-frame" id="dlbMonFrame" style="width:${arObj.fw}px;height:${arObj.fh}px">
            <span>${esc(arObj.label)}</span>
          </div>
          <div class="dlb-mon-bot">
            <div style="font-size:12px;font-weight:700;margin-bottom:3px">${esc(st.activeExTitle || '自定义导演组合')}</div>
            <div style="font-size:11px;opacity:.82;line-height:1.4">
              🎥 ${esc(st.hand.camera ? st.hand.camera.name : '-')} · 🎞️ ${esc(st.hand.film ? st.hand.film.name : '-')} · 🎨 ${esc(st.hand.color ? st.hand.color.name : '-')}
            </div>
            <div class="dlb-mon-pal">${colorSwatches.map(h => `<i style="background:${esc(h)}"></i>`).join('')}</div>
          </div>
        </div>

        <div class="dlb-step-box">
          <div>
            <div class="dlb-step-lbl"><span class="dlb-step-num">1</span> 输入想拍的画面主体（或点下方中文热门场景）</div>
            <div class="dlb-controls">
              <input type="text" id="dlbSubj" value="${esc(st.subject)}" placeholder="输入中英文画面主体，如：雨夜街角咖啡馆…">
              <button class="btn primary" id="dlbDeal2">🎲 按情绪重发 4 张牌</button>
            </div>
            <div class="dlb-presets" style="margin-top:8px" id="dlbPresets">
              ${DLB_SCENE_PRESETS.map((p, i) => `<span class="dlb-preset" data-dp="${i}">${p.ico} ${p.label}</span>`).join('')}
            </div>
          </div>

          <div>
            <div class="dlb-step-lbl"><span class="dlb-step-num">2</span> 选择画幅比例（实时同步左侧监视器取景框）</div>
            <div class="dlb-aspects" id="dlbAspects">
              ${DLB_ASPECTS.map(a => `<button class="dlb-ar-btn ${st.aspect === a.r ? 'on' : ''}" data-dar="${a.r}"><i style="width:${a.w}px;height:${a.h}px"></i>${a.label}</button>`).join('')}
            </div>
          </div>

          <div>
            <div class="dlb-step-lbl"><span class="dlb-step-num">3</span> 选择氛围情绪（点一下立刻按该情绪发牌）</div>
            <div class="dlb-moods" id="dlbMoods">
              <span class="dlb-mood ${!st.mood ? 'on' : ''}" data-dm="">全部情绪</span>
              ${(D.moods || []).map(m => `<span class="dlb-mood ${st.mood === m ? 'on' : ''}" data-dm="${esc(m)}">${esc(DLB_MOOD_ZH[m] || m)}</span>`).join('')}
            </div>
          </div>
        </div>
      </div>

      <!-- 4 张实体化导演手牌 -->
      <div class="dlb-hand">
        ${[
          ['camera', '🎥 镜头与布光', 'camera'],
          ['film', '🎞️ 胶片与风格', 'film'],
          ['color', '🎨 色彩分级', 'color'],
          ['extra', '🎵 配乐 / 字体', 'score'],
        ].map(([slot, label, filterSuit]) => {
          const c = st.hand[slot];
          const hasPrev = !!st.prevHand[slot];
          return `<div class="dlb-slot">
            ${dlbCardArtHtml(c)}
            <div class="dlb-slot-body">
              <div>
                <div class="row" style="margin-bottom:5px;gap:4px">
                  <span class="small muted" style="font-weight:700">${label}</span>
                  <div class="row" style="gap:4px">
                    ${hasPrev ? `<button class="btn sm ghost" data-dundo="${slot}" title="撤销回上一张">↩️</button>` : ''}
                    <button class="btn sm ghost" data-dswap="${slot}">🎲 换牌</button>
                    <button class="btn sm ghost" data-dpick="${filterSuit}" title="去下方图鉴库挑选">挑</button>
                  </div>
                </div>
                <b>${esc(c ? c.name : '未选择')}</b>
                <p style="margin-top:4px">${esc(c ? (c.what || c.ask || '') : '')}</p>
                ${c && c.colors ? `<div class="dlb-hex-dots">${c.colors.map(x => `<i style="background:${esc(x.hex)}" title="${esc(x.hex)}"></i>`).join('')}</div>` : ''}
              </div>
            </div>
          </div>`;
        }).join('')}
      </div>

      <!-- 实时合成 Prompt 输出区 -->
      <div>
        <div class="row" style="margin-bottom:6px;flex-wrap:wrap;gap:8px">
          <span class="small muted" style="font-weight:700">✨ 实时合成导演级 Prompt（直接适配 Midjourney / Flux / Wan / Kling / 即梦）</span>
          <div class="row" style="gap:8px">
            <button class="btn sm" id="dlbCopy">📋 复制完整 Prompt</button>
            <button class="btn sm primary" id="dlbGen">🎨 直接去 AI 生图</button>
          </div>
        </div>
        <div class="dlb-prompt-box" id="dlbOut">${esc(promptText)}</div>
        ${st.hand.extra && st.hand.extra.suit === 'score' && st.hand.extra.ask ? `<div class="small muted" style="margin-top:6px">🎵 配套 Suno / BGM 音乐提示词：<code style="font-family:var(--mono)">${esc(st.hand.extra.ask)}</code> <button class="btn sm ghost" data-copy="${esc(st.hand.extra.ask)}">复制配乐词</button></div>` : ''}
      </div>
    </div>

    <!-- 845 张完整图鉴库 -->
    <div id="dlbCatalogSec">
      <div class="st-tag-row" id="dlbSuits">
        <div class="st-tag ${!st.suit ? 'active' : ''}" data-ds="">全部卡牌 <span>${suitCounts.all}</span></div>
        ${['film', 'camera', 'color', 'score', 'type', 'web'].map(s =>
          `<div class="st-tag ${st.suit === s ? 'active' : ''}" data-ds="${s}">${DLB_SUIT_META[s].label} <span>${suitCounts[s] || 0}</span></div>`
        ).join('')}
      </div>
      <div class="st-filter-bar">
        <input type="text" id="dlbQ" value="${esc(st.q)}" placeholder="搜索胶片型号（Kodak/Cinestill/Fujifilm）、运镜、布光、色彩或情绪…">
        <span class="spacer"></span>
        <span class="small muted">命中 ${filtered.length} 张 · 点击任意卡片立即换入上方手牌</span>
      </div>
      <div class="dlb-grid" id="dlbLib">
        ${filtered.slice(0, st.limit).map(c => `<article class="dlb-card ${pickedIds.has(c.id) ? 'picked' : ''}" data-dcid="${esc(c.id)}">
          ${dlbCardArtHtml(c)}
          <div class="dlb-card-b">
            <b>${esc(c.name)}</b>
            <p>${esc(c.what || c.ask || '')}</p>
            <div class="row" style="margin-top:auto;padding-top:6px">
              <span class="small muted">${(c.moods || []).slice(0, 2).map(m => (DLB_MOOD_ZH[m] || m).split(' ')[0]).join(' · ')}</span>
              <span class="small" style="color:var(--accent-ink);font-weight:600">${pickedIds.has(c.id) ? '✓ 已上牌' : '+ 换入'}</span>
            </div>
          </div>
        </article>`).join('')}
      </div>
      ${filtered.length > st.limit ? `<div style="text-align:center;margin-top:16px"><button class="btn primary" id="dlbMore">加载更多（还有 ${filtered.length - st.limit} 张）</button></div>` : ''}
    </div>
  </div>`;

  $$('#prKinds [data-pk]').forEach(s => s.onclick = () => { S._promptFilter = s.dataset.pk; S._promptCat = ''; S._promptModel = ''; S._promptLimit = 60; renderPrompts(); });
  const doDeal = () => {
    st.prevHand = {...st.hand};
    st.activeExTitle = '';
    st.activeExImg = '';
    st.hand = {
      camera: pickRand('camera', st.mood, st.hand.camera && st.hand.camera.id),
      film: pickRand('film', st.mood, st.hand.film && st.hand.film.id),
      color: pickRand('color', st.mood, st.hand.color && st.hand.color.id),
      extra: pickRand('extra', st.mood, st.hand.extra && st.hand.extra.id),
    };
    renderLookbookInPrompts(kc);
  };
  $('#dlbDeal').onclick = doDeal;
  $('#dlbDeal2').onclick = doDeal;
  $('#dlbSubj').oninput = e => { st.subject = e.target.value; $('#dlbOut').textContent = buildPrompt(); };
  $$('#dlbPresets [data-dp]').forEach(el => el.onclick = () => {
    const p = DLB_SCENE_PRESETS[+el.dataset.dp]; if (!p) return;
    st.subject = p.subj;
    st.activeExTitle = p.label;
    $('#dlbSubj').value = p.subj;
    $('#dlbOut').textContent = buildPrompt();
    toast(`已填入场景：${p.label}`);
  });
  $$('#dlbAspects [data-dar]').forEach(el => el.onclick = () => { st.aspect = el.dataset.dar; renderLookbookInPrompts(kc); });
  $$('#dlbMoods [data-dm]').forEach(el => el.onclick = () => { st.mood = el.dataset.dm; doDeal(); });
  $$('[data-dswap]').forEach(b => b.onclick = () => {
    const slot = b.dataset.dswap;
    st.prevHand[slot] = st.hand[slot];
    st.hand[slot] = pickRand(slot, st.mood, st.hand[slot] && st.hand[slot].id);
    renderLookbookInPrompts(kc);
  });
  $$('[data-dundo]').forEach(b => b.onclick = () => {
    const slot = b.dataset.dundo;
    if (!st.prevHand[slot]) return;
    const cur = st.hand[slot];
    st.hand[slot] = st.prevHand[slot];
    st.prevHand[slot] = cur;
    renderLookbookInPrompts(kc);
  });
  $$('[data-dpick]').forEach(b => b.onclick = () => {
    st.suit = b.dataset.dpick; st.limit = 48;
    renderLookbookInPrompts(kc);
    setTimeout(() => { const el = $('#dlbCatalogSec'); if (el) el.scrollIntoView({behavior: 'smooth', block: 'start'}); }, 60);
  });
  $('#dlbCopy').onclick = () => copy(buildPrompt());
  $('#dlbGen').onclick = () => { S._imgSeedPrompt = buildPrompt(); goView('imgstudio'); };
  $('#dlbExAll').onclick = () => { st.showAllEx = !st.showAllEx; renderLookbookInPrompts(kc); };
  $$('#dlbExGrid [data-dex]').forEach(el => el.onclick = () => {
    const ex = exList[+el.dataset.dex]; if (!ex) return;
    st.prevHand = {...st.hand};
    st.subject = ex.subject || st.subject;
    st.aspect = ex.aspect || st.aspect;
    st.activeExTitle = ex.title || '';
    st.activeExImg = ex.img || '';
    (ex.cards || []).forEach(cid => {
      const c = byId[cid]; if (!c) return;
      if (c.suit === 'camera' || c.suit === 'film' || c.suit === 'color') st.hand[c.suit] = c;
      else st.hand.extra = c;
    });
    toast(`已装载电影样片：${ex.title}`);
    renderLookbookInPrompts(kc);
  });
  $$('#dlbSuits [data-ds]').forEach(el => el.onclick = () => { st.suit = el.dataset.ds; st.limit = 48; renderLookbookInPrompts(kc); });
  let dtm; $('#dlbQ').oninput = e => { clearTimeout(dtm); dtm = setTimeout(() => { st.q = e.target.value; st.limit = 48; renderLookbookInPrompts(kc); }, 220); };
  $('#dlbLib').onclick = e => {
    const cardEl = e.target.closest('[data-dcid]'); if (!cardEl) return;
    const c = byId[cardEl.dataset.dcid]; if (!c) return;
    const slot = (c.suit === 'camera' || c.suit === 'film' || c.suit === 'color') ? c.suit : 'extra';
    st.prevHand[slot] = st.hand[slot];
    st.hand[slot] = c;
    toast(`已换入：${c.name}`);
    renderLookbookInPrompts(kc);
  };
  if ($('#dlbMore')) $('#dlbMore').onclick = () => { st.limit += 48; renderLookbookInPrompts(kc); };
}

async function renderPrompts() {
  const kf = S._promptFilter || 'image';
  const cf = S._promptCat || '';
  const mf = S._promptModel || '';
  const q = S._promptQ || '';
  const limit = S._promptLimit || 60;
  const data = await api('/api/prompts?' + new URLSearchParams({kind: kf === 'lookbook' ? 'image' : kf, category: cf, model: mf, q}));
  const kc = data.kind_counts || {all: 0, image: 0, video: 0, writing: 0};
  if (kf === 'lookbook') return renderLookbookInPrompts(kc);
  const items = data.items || [];
  const cats = data.categories || [];
  const models = data.models || [];
  S._promptsCache = items;
  const isVisual = kf === 'image' || kf === 'video';
  const allShown = isVisual ? items.filter(p => !!p.cover) : items;
  const shownItems = allShown.slice(0, limit);

  $('#main').innerHTML = `<div class="page">
    <div class="st-banner">
      <div class="st-ban-left">
        <div class="st-ban-title">
          <h1>❝ AI 提示词画廊</h1>
          <p>聚合图片 · 视频 · 丹青画廊 · 导演美学卡组（845 张）· 写作指令，看图一键复制完整提示词或直接生图。</p>
        </div>
      </div>
      <div class="row" style="gap:8px;flex-wrap:wrap">
        <button class="btn" id="prShuffle">🎲 随心看盲盒</button>
        <button class="btn" id="prSync">🔄 更新抓取提示词</button>
        <button class="btn primary" id="prAdd">＋ 新增提示词</button>
      </div>
    </div>

    <div class="st-chan-box" id="prKinds">
      <div class="st-chan ${kf === 'image' ? 'active' : ''}" data-pk="image"><span>🖼️ 图片提示词</span><span class="cnt">${kc.image}</span></div>
      <div class="st-chan ${kf === 'video' ? 'active' : ''}" data-pk="video"><span>🎬 视频提示词</span><span class="cnt">${kc.video}</span></div>
      <div class="st-chan ${kf === 'lookbook' ? 'active' : ''}" data-pk="lookbook"><span>🎞️ 导演美学卡组</span><span class="cnt">845</span></div>
      <div class="st-chan ${kf === 'writing' ? 'active' : ''}" data-pk="writing"><span>✍️ 写作指令</span><span class="cnt">${kc.writing}</span></div>
    </div>

    <div class="st-tag-row" id="prCats">
      <div class="st-tag ${!cf ? 'active' : ''}" data-pc="">全部分类 <span>${allShown.length}</span></div>
      ${cats.map(c => `<div class="st-tag ${cf === c.name ? 'active' : ''}" data-pc="${esc(c.name)}">${esc(c.name)} <span>${c.count}</span></div>`).join('')}
    </div>

    <div class="st-filter-bar">
      <input type="text" id="prQ" value="${esc(q)}" placeholder="搜索提示词标题、画面风格、人物或模型…">
      ${models.length ? `<span class="small muted">适用模型</span>
      <select id="prModel">
        <option value="">全部模型 (${models.length})</option>
        ${models.map(m => `<option value="${esc(m.name)}" ${mf === m.name ? 'selected' : ''}>${esc(m.name)} (${m.count})</option>`).join('')}
      </select>` : '<select id="prModel" class="hidden"></select>'}
      <span class="spacer"></span>
      <span class="small muted">共 ${allShown.length} 条 · 点任意作品看大图与完整提示词</span>
    </div>

    <div class="${isVisual ? 'yoo-masonry' : 'tpl-grid'}" id="prGrid">
      ${shownItems.map(p => {
        if (!isVisual) {
          return `<div class="tpl-card" data-pid="${p.id}">
            <div>
              <div class="row" style="margin-bottom:8px"><span class="badge">${esc(p.category)}</span><button class="btn sm ghost" data-pact="star">${p.starred ? '★ 已置顶' : '☆ 收藏'}</button></div>
              <b style="font-size:15px;display:block;margin-bottom:6px">${esc(p.title)}</b>
              <div class="tpl-pre" style="font-family:var(--mono);font-size:11.5px">${esc(p.content)}</div>
            </div>
            <div class="row" style="padding-top:10px;border-top:1px solid var(--border)">
              <button class="btn sm" data-pact="copy">📋 复制</button>
              <button class="btn sm primary" data-pact="run">⚡ 填入主题试跑</button>
            </div>
          </div>`;
        }
        return `<article class="yoo-card" data-pid="${p.id}">
          <div class="yoo-thumb" data-pact="detail">
            <img loading="lazy" src="${esc(img(p.cover))}" onerror="this.closest('.yoo-card').style.display='none'">
            ${p.model ? `<span class="yoo-mod-badge">${esc(p.model)}</span>` : ''}
            <span class="yoo-kind-badge">${esc(p.category)}</span>
          </div>
          <div class="yoo-body">
            <div class="yoo-title" data-pact="detail" title="${esc(p.title)}">${esc(p.title)}</div>
            <div class="yoo-foot">
              <button class="btn sm" data-pact="copy">📋 复制</button>
              <button class="btn sm primary" data-pact="run">🎨 去生图</button>
              <button class="btn sm ghost" data-pact="star" title="收藏">${p.starred ? '★' : '☆'}</button>
            </div>
          </div>
        </article>`;
      }).join('') || '<div class="empty">当前分类暂无提示词，点右上角「🔄 更新抓取提示词」即可拉取</div>'}
    </div>
    ${allShown.length > limit ? `<div style="text-align:center;margin-top:20px"><button class="btn primary" id="prMore">加载更多（还有 ${allShown.length - limit} 条）</button></div>` : ''}
  </div>`;

  if ($('#prMore')) $('#prMore').onclick = () => { S._promptLimit = limit + 60; renderPrompts(); };
  $$('#prKinds [data-pk]').forEach(s => s.onclick = () => { S._promptFilter = s.dataset.pk; S._promptCat = ''; S._promptModel = ''; S._promptLimit = 60; renderPrompts(); });
  $$('#prCats [data-pc]').forEach(s => s.onclick = () => { S._promptCat = s.dataset.pc; S._promptLimit = 60; renderPrompts(); });
  $('#prModel').onchange = e => { S._promptModel = e.target.value; S._promptLimit = 60; renderPrompts(); };
  let tm; $('#prQ').oninput = e => { clearTimeout(tm); tm = setTimeout(() => { S._promptQ = e.target.value; renderPrompts(); }, 250); };
  $('#prShuffle').onclick = () => {
    if (!allShown.length) return toast('提示词库为空');
    const start = Math.floor(Math.random() * allShown.length);
    openPromptDetail(allShown[start], allShown, start);
  };
  $('#prSync').onclick = async () => {
    const b = $('#prSync'); b.disabled = true; b.textContent = '🔄 正在全分类批量抓取中…';
    try {
      const r = await api('/api/prompts/sync', {method: 'POST', body: {per_img_cat: 45, per_vid_cat: 30}});
      toast(r.msg || `新增 ${r.added} 条`, 4500);
      renderPrompts();
    } catch (e) { toast(e.message); b.disabled = false; b.textContent = '🔄 更新抓取提示词'; }
  };
  $('#prAdd').onclick = () => {
    modal(`<div class="row"><h3>＋ 新增提示词</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
      <div class="form" style="margin-top:12px">
        <label>类型</label><select id="npKind"><option value="image">🖼️ 图片提示词</option><option value="video">🎬 视频提示词</option><option value="writing">✍️ 写作指令</option></select>
        <label>分类标签</label><input type="text" id="npCat" value="人像" placeholder="如：人像 / 动漫插画 / 平面设计 / 影视短片">
        <label>适用模型</label><input type="text" id="npMod" placeholder="如：GPT Image 2.6 / Flux / Seedance 2.5（选填）">
        <label>标题</label><input type="text" id="npTitle" placeholder="给这条提示词起个好记的名字">
        <label>提示词内容</label><textarea id="npBody" rows="5" placeholder="粘贴提示词，可用 {主题} 作为变量占位符…"></textarea>
      </div>
      <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn" onclick="closeModal()">取消</button><button class="btn primary" id="npSave">保存入库</button></div>`);
    $('#npSave').onclick = async () => {
      await api('/api/prompts', {method: 'POST', body: {kind: $('#npKind').value, category: $('#npCat').value, model: $('#npMod').value, title: $('#npTitle').value, content: $('#npBody').value}});
      closeModal(); toast('已存入提示词库'); renderPrompts();
    };
  };
  $('#prGrid').onclick = async e => {
    const b = e.target.closest('[data-pact]'); if (!b) return;
    const pid = +b.closest('[data-pid]').dataset.pid;
    const cur = items.find(x => x.id === pid);
    if (!cur) return;
    if (b.dataset.pact === 'detail') return openPromptDetail(cur);
    if (b.dataset.pact === 'copy') {
      const oldTxt = b.textContent; b.textContent = '拉取中…';
      try { await ensurePromptContent(cur); copy(cur.content); } catch (err) { toast(err.message); }
      b.textContent = oldTxt; return;
    }
    if (b.dataset.pact === 'star') { await api(`/api/prompts/${pid}/star`, {method: 'POST'}); renderPrompts(); }
    if (b.dataset.pact === 'del') { await api(`/api/prompts/${pid}`, {method: 'DELETE'}); renderPrompts(); }
    if (b.dataset.pact === 'run') {
      if (cur.kind !== 'writing') {
        const oldTxt = b.textContent; b.textContent = '加载中…';
        try { await ensurePromptContent(cur); } catch (err) {}
        b.textContent = oldTxt;
        if (cur.content.includes('{主题}')) {
          modal(`<div class="row"><h3>🎨 套用生图提示词</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
            <div class="form" style="margin-top:12px"><label>画面核心主题</label><input type="text" id="prTopic" value="AI 智能体工作台" placeholder="替换 {主题} 的具体画面主体…"></div>
            <div class="row" style="margin-top:14px;justify-content:flex-end"><button class="btn primary" id="prGoImg">进入 AI 生图台</button></div>`);
          $('#prGoImg').onclick = () => {
            S._imgSeed = cur.content.replace(/\{主题\}/g, $('#prTopic').value.trim() || 'AI 智能体');
            closeModal(); goView('imgstudio');
          };
        } else {
          S._imgSeed = cur.content; goView('imgstudio');
        }
      } else {
        modal(`<div class="row"><h3>⚡ 执行写作指令：${esc(cur.title)}</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
          <div class="row" style="gap:8px;margin:12px 0"><input type="text" id="prWTopic" placeholder="输入你要写的 {主题}，例如：普通人如何用 AI 做副业…" style="flex:1"><button class="btn primary" id="prWRun">立即生成</button></div>
          <div class="panel" id="prWOut"><div class="empty">输入主题后点击「立即生成」</div></div>`);
        $('#prWRun').onclick = async () => {
          const rb = $('#prWRun'); rb.disabled = true; rb.textContent = '生成中…';
          try {
            const r = await api(`/api/prompts/${pid}/run`, {method: 'POST', body: {topic: $('#prWTopic').value}});
            $('#prWOut').innerHTML = `<h5><span>生成结果</span><div class="row"><button class="btn sm" data-copy="${esc(r.output)}">复制</button><button class="btn sm primary" id="prToArt">存为新文章</button></div></h5><div class="pre">${esc(r.output)}</div>`;
            $('#prToArt').onclick = async () => {
              const art = await api('/api/articles', {method: 'POST', body: {title: $('#prWTopic').value.trim() || cur.title, variants: {wechat: r.output, origin: r.output}}});
              closeModal(); S.art = {mode: 'edit', curId: art.id, plat: 'wechat', monthOffset: 0}; goView('drafts');
            };
          } catch (err) { toast(err.message); }
          rb.disabled = false; rb.textContent = '重新生成';
        };
      }
    }
  };
}

/* ---------------- 💡 灵感裂变中心 & 闪念速记本 ---------------- */
async function renderInspiration() {
  const tab = S._inspTab || 'hotboard';
  const site = S._hbSite || 'weibo';
  const [{items}, hb] = await Promise.all([
    api('/api/inspirations'),
    tab === 'hotboard' ? api('/api/hotboard?' + new URLSearchParams({site})) : Promise.resolve(null),
  ]);
  const angles = S._sparkAngles || [];

  $('#main').innerHTML = `<div class="page">
    <div class="st-banner">
      <div class="st-ban-left">
        <div class="st-ban-title">
          <h1>💡 灵感中心 · 全网热榜与爆款裂变</h1>
          <p>17 大主流平台实时热榜一站巡航 + AI 选题裂变 + 个人闪念池，点任意热榜直接进「8 步暴力创作流水线」。</p>
        </div>
      </div>
      <div class="row" style="gap:8px;flex-wrap:wrap">
        <div class="seg" id="inspTabs">
          <span class="${tab === 'hotboard' ? 'active' : ''}" data-it="hotboard">🔥 全网热榜 (17 平台)</span>
          <span class="${tab === 'spark' ? 'active' : ''}" data-it="spark">💡 AI 裂变与闪念池 (${items.length})</span>
        </div>
        <button class="btn" onclick="goView('competitors')">913 对标库 →</button>
      </div>
    </div>

    ${tab === 'hotboard' ? `<div class="panel">
      <div class="row" style="margin-bottom:10px">
        <b style="font-size:14.5px">🌐 全网实时热榜平台矩阵</b>
        <span class="small muted">选择任意平台查看实时热榜，点击标题跳转原文，或直接点「⚡ 8 步出稿」</span>
      </div>
      <div class="hb-pills" id="hbPills">
        ${((hb && hb.platforms) || []).map(p => `<span class="hb-pill ${site === p.id ? 'on' : ''}" data-hbs="${esc(p.id)}">${p.ico} ${esc(p.name)}</span>`).join('')}
      </div>
      <div class="hb-list" id="hbList">
        ${((hb && hb.items) || []).map((it, idx) => `<div class="hb-row">
          <span class="hb-rk ${idx < 3 ? 'top' : ''}">${it.index || (idx + 1)}</span>
          <a class="hb-title" href="${esc(it.url || '#')}" target="_blank" rel="noopener" title="${esc(it.title)}">${esc(it.title)}</a>
          ${it.hot ? `<span class="small muted mono" style="white-space:nowrap">${esc(it.hot)}</span>` : ''}
          <button class="btn sm ghost" data-hbpin="${esc(it.title)}">＋ 存闪念</button>
          <button class="btn sm primary" data-hbpack="${esc(it.title)}">⚡ 8 步出稿</button>
        </div>`).join('') || '<div class="empty">当前平台暂未返回热榜数据，点其他平台胶囊试试</div>'}
      </div>
    </div>` : `
    <div class="wb-reactor" style="margin-bottom:18px">
      <div class="row" style="margin-bottom:8px"><b>⚡ AI 爆款选题裂变矩阵</b><span class="small muted">覆盖：反常识暴论 · 亲测数字复盘 · 踩坑避雷 · 保姆级清单</span></div>
      <div class="wb-input-wrap" style="margin-bottom:0">
        <input type="text" class="wb-input" id="spKw" value="${esc(S._sparkKw || '')}" placeholder="输入一个宽泛词（例如：AI 编程 / 独立开发 / 精力管理 / 副业变现）…">
        <button class="btn primary" id="spBtn">⚡ 裂变爆款选题</button>
      </div>
      ${angles.length ? `<div class="tpl-grid" style="margin-top:14px">${angles.map((a, i) => `<div class="wb-pod">
        <div class="row"><span class="badge ok">${esc(a.type)}</span><span class="mono small" style="color:var(--accent-ink)">预估点击分 ${a.ctr || 90}</span></div>
        <b style="font-size:14.5px;line-height:1.45;margin:4px 0">${esc(a.title)}</b>
        <div class="small ink2">${esc(a.hook || '')}</div>
        <div class="row" style="margin-top:8px;padding-top:8px;border-top:1px solid var(--border)">
          <button class="btn sm ghost" data-sppin="${i}">＋ 存入闪念</button>
          <button class="btn sm primary" data-sppack="${i}">⚡ 一键生成发布包</button>
        </div>
      </div>`).join('')}</div>` : ''}
    </div>

    <div class="panel">
      <div class="row" style="margin-bottom:10px"><b>📥 闪念收件箱 (${items.length})</b><span class="small muted">随时记录痛点、金句或同行好选题，不让灵感溜走</span></div>
      <div class="row" style="gap:8px;margin-bottom:14px">
        <input type="text" id="inTxt" placeholder="记下一句闪念、选题点子或痛点观察，回车即可保存…" style="flex:1">
        <button class="btn primary" id="inAdd">记一笔</button>
      </div>
      <div class="bk-list" id="inList">
        ${items.map(it => `<div class="bk-row" data-iid="${it.id}">
          <div class="bk-ico">💡</div>
          <div class="bk-info">
            <div class="bk-name" style="font-weight:600">${esc(it.text)}</div>
            <div class="bk-sub">${ago(it.created_at)}</div>
          </div>
          <div class="bk-acts">
            <button class="btn sm primary" data-inwrite="${esc(it.text)}">⚡ 扩写成套稿</button>
            <button class="btn sm ghost red" data-indel="${it.id}">删除</button>
          </div>
        </div>`).join('') || '<div class="empty">收件箱空空如也，上方输入一句话随时捕集灵感</div>'}
      </div>
    </div>`}
  </div>`;

  $$('#inspTabs [data-it]').forEach(el => el.onclick = () => { S._inspTab = el.dataset.it; renderInspiration(); });
  const packTopic = async topic => {
    toast('正在一键生成全平台发布包并进入 8 步流水线…', 5000);
    const r = await api('/api/publish_pack', {method: 'POST', body: {topic}});
    S.art = {mode: 'edit', curId: r.article.id, plat: 'wechat', monthOffset: 0};
    goView('drafts');
  };
  if (tab === 'hotboard') {
    $$('#hbPills [data-hbs]').forEach(el => el.onclick = () => { S._hbSite = el.dataset.hbs; renderInspiration(); });
    $('#hbList').onclick = async e => {
      const pin = e.target.closest('[data-hbpin]');
      if (pin) { await api('/api/inspirations', {method: 'POST', body: {text: pin.dataset.hbpin}}); return toast('已存入闪念池'); }
      const pk = e.target.closest('[data-hbpack]');
      if (pk) { pk.disabled = true; pk.textContent = '生成中…'; try { await packTopic(pk.dataset.hbpack); } catch (err) { toast(err.message); pk.disabled = false; pk.textContent = '⚡ 8 步出稿'; } }
    };
    return;
  }

  const runSpark = async () => {
    const kw = $('#spKw').value.trim(); if (!kw) return toast('请输入赛道或关键词');
    const b = $('#spBtn'); b.disabled = true; b.textContent = '裂变中…';
    try {
      const r = await api('/api/inspirations/spark', {method: 'POST', body: {keyword: kw}});
      S._sparkKw = kw; S._sparkAngles = r.angles || []; renderInspiration();
    } catch (e) { toast(e.message); b.disabled = false; b.textContent = '⚡ 裂变爆款选题'; }
  };
  $('#spBtn').onclick = runSpark;
  $('#spKw').onkeydown = e => { if (e.key === 'Enter') runSpark(); };
  $$('[data-sppin]').forEach(b => b.onclick = async () => {
    const a = angles[+b.dataset.sppin];
    await api('/api/inspirations', {method: 'POST', body: {text: `【${a.type}】${a.title} —— ${a.hook}`}});
    toast('已收入闪念收件箱'); renderInspiration();
  });
  $$('[data-sppack]').forEach(b => b.onclick = () => packTopic(angles[+b.dataset.sppack].title));

  const saveIdea = async () => {
    const v = $('#inTxt').value.trim(); if (!v) return;
    await api('/api/inspirations', {method: 'POST', body: {text: v}});
    $('#inTxt').value = ''; renderInspiration();
  };
  $('#inAdd').onclick = saveIdea;
  $('#inTxt').onkeydown = e => { if (e.key === 'Enter') saveIdea(); };
  $('#inList').onclick = async e => {
    const d = e.target.closest('[data-indel]');
    if (d) { await api(`/api/inspirations/${d.dataset.indel}`, {method: 'DELETE'}); renderInspiration(); return; }
    const w = e.target.closest('[data-inwrite]');
    if (w) packTopic(w.dataset.inwrite);
  };
}

/* ---------------- 📁 素材库 & 🕒 创作记录 ---------------- */
async function renderAssets() {
  const kf = S._assetKind || '';
  const q = S._assetQ || '';
  const {items} = await api('/api/assets?' + new URLSearchParams({kind: kf, q}));

  $('#main').innerHTML = `<div class="page">
    <div class="page-head">
      <div><h1>📁 素材库</h1><p>统一管理 AI 生成配图、剪贴板 ⌘V 截图、本地上传图片与热榜抓取实图</p></div>
      <div class="row">
        <input type="file" id="asFile" accept="image/*" class="hidden">
        <button class="btn" id="asUpBtn">📤 上传本地图片</button>
        <button class="btn primary" onclick="goView('imgstudio')">🎨 去 AI 生图台</button>
      </div>
    </div>
    <div class="toolbar">
      <div class="seg" id="asKinds">
        <span class="${!kf ? 'active' : ''}" data-ak="">全部 (${items.length})</span>
        <span class="${kf === 'ai' ? 'active' : ''}" data-ak="ai">🎨 AI 生图</span>
        <span class="${kf === 'upload' ? 'active' : ''}" data-ak="upload">📋 粘贴 / 上传</span>
        <span class="${kf === 'capture' ? 'active' : ''}" data-ak="capture">🌐 网页抓图</span>
      </div>
      <input type="text" id="asQ" value="${esc(q)}" placeholder="搜索提示词或文件名…" style="width:240px">
      <span class="small muted">提示：在本页直接按 <b>⌘V</b> 即可把剪贴板截图存入素材库</span>
    </div>
    <div class="asset-grid" id="asGrid">
      ${items.map(m => `<div class="asset-card" data-aname="${esc(m.name)}">
        <div class="asset-thumb" data-zoom="${esc(m.url)}"><img src="${esc(m.url)}" loading="lazy"></div>
        <div class="asset-body">
          <div>
            <div class="asset-title" title="${esc(m.title)}">${esc(m.title)}</div>
            <div class="small muted" style="margin-top:3px">${esc(m.sub)} · ${m.size_kb}KB</div>
          </div>
          <div class="row" style="padding-top:6px;border-top:1px solid var(--border)">
            <button class="btn sm ghost" data-copy="${esc(location.origin + m.url)}">复制链接</button>
            <a class="btn sm ghost" href="${esc(m.url)}" download>下载</a>
            <button class="btn sm ghost red" data-asdel="${esc(m.name)}">删除</button>
          </div>
        </div>
      </div>`).join('') || '<div class="empty" style="grid-column:1/-1">暂无图片素材，可点右上角上传、直接 ⌘V 粘贴截图，或去 AI 生图台生成</div>'}
    </div>
  </div>`;

  $$('#asKinds [data-ak]').forEach(s => s.onclick = () => { S._assetKind = s.dataset.ak; renderAssets(); });
  let tm; $('#asQ').oninput = e => { clearTimeout(tm); tm = setTimeout(() => { S._assetQ = e.target.value; renderAssets(); }, 250); };
  $('#asUpBtn').onclick = () => $('#asFile').click();
  $('#asFile').onchange = e => {
    const f = e.target.files[0]; if (!f) return;
    const rd = new FileReader();
    rd.onload = async () => { await api('/api/media/upload', {method: 'POST', body: {data_url: rd.result}}); toast('已上传入素材库'); renderAssets(); };
    rd.readAsDataURL(f);
  };
  $('#asGrid').onclick = async e => {
    const z = e.target.closest('[data-zoom]');
    if (z) return modal(`<div style="text-align:center"><img src="${z.dataset.zoom}" style="max-width:100%;max-height:82vh;border-radius:8px"></div>`);
    const del = e.target.closest('[data-asdel]');
    if (del) { await api(`/api/assets/${encodeURIComponent(del.dataset.asdel)}`, {method: 'DELETE'}); toast('已删除'); renderAssets(); }
  };
}

async function renderHistory() {
  const kf = S._histKind || '';
  const q = S._histQ || '';
  const {items} = await api('/api/history?' + new URLSearchParams({kind: kf, q}));
  S._histCache = items;

  $('#main').innerHTML = `<div class="page">
    <div class="page-head">
      <div><h1>🕒 创作记录</h1><p>全站 AI 产出的多平台长文、四轨爆款改写、AI 视觉生图与神评候选统一归档回溯，永不丢失</p></div>
    </div>
    <div class="toolbar">
      <div class="seg" id="hiKinds">
        <span class="${!kf ? 'active' : ''}" data-hk="">全部 (${items.length})</span>
        <span class="${kf === 'article' ? 'active' : ''}" data-hk="article">📝 多平台文章</span>
        <span class="${kf === 'rewrite' ? 'active' : ''}" data-hk="rewrite">⚡ 四轨改写</span>
        <span class="${kf === 'image' ? 'active' : ''}" data-hk="image">🎨 AI 生图</span>
        <span class="${kf === 'comment' ? 'active' : ''}" data-hk="comment">💬 神评抢位</span>
      </div>
      <input type="text" id="hiQ" value="${esc(q)}" placeholder="全文检索历史标题、文案或提示词…" style="width:280px">
    </div>
    <div class="feed-box" id="hiList">
      ${items.map((it, idx) => `<div class="frow" data-hidx="${idx}">
        ${it.cover ? `<div class="fthumb" data-zoom="${esc(it.cover)}"><img src="${esc(it.cover)}" loading="lazy"></div>` : ''}
        <div class="fmain">
          <div class="fmeta">
            <span class="badge ${it.type === 'article' ? 'ok' : ''}">${esc(it.type_label)}</span>
            <span>${esc(it.meta)}</span>
            <span>·</span><span>${ago(it.at)}</span>
          </div>
          <div class="ftitle">${esc(it.title)}</div>
          ${it.summary ? `<div class="fsub">${esc(it.summary)}</div>` : ''}
        </div>
        <div class="factions">
          <button class="btn sm" data-copy="${esc(it.copy_text || it.title)}">复制内容</button>
          ${it.type === 'article' ? `<button class="btn sm primary" data-hopen="article" data-hid="${it.id}">打开精编</button>` : ''}
          ${it.type === 'rewrite' ? `<button class="btn sm primary" data-hopen="rewrite" data-hid="${esc(it.id)}">查看四轨</button>` : ''}
          ${it.type === 'comment' ? `<button class="btn sm primary" data-hopen="comment" data-hid="${esc(it.id)}">查看神评</button>` : ''}
        </div>
      </div>`).join('') || '<div class="empty">暂无创作记录，快去工作台或 AI 创作空间试试吧</div>'}
    </div>
  </div>`;

  $$('#hiKinds [data-hk]').forEach(s => s.onclick = () => { S._histKind = s.dataset.hk; renderHistory(); });
  let tm; $('#hiQ').oninput = e => { clearTimeout(tm); tm = setTimeout(() => { S._histQ = e.target.value; renderHistory(); }, 250); };
  $('#hiList').onclick = e => {
    const z = e.target.closest('[data-zoom]');
    if (z) return modal(`<div style="text-align:center"><img src="${z.dataset.zoom}" style="max-width:100%;max-height:82vh;border-radius:8px"></div>`);
    const op = e.target.closest('[data-hopen]'); if (!op) return;
    if (op.dataset.hopen === 'article') { S.art = {mode: 'edit', curId: +op.dataset.hid, plat: 'wechat', monthOffset: 0}; goView('drafts'); }
    if (op.dataset.hopen === 'rewrite') openRewrite(op.dataset.hid, 0);
    if (op.dataset.hopen === 'comment') openComments(op.dataset.hid, 0);
  };
}

/* ---------------- 🌟 超爆选题 (明日之星级极致清晰双列图文卡 + 日历撕页 + 评论AI + 爆款拆解) ---------------- */
const DAILY_QUOTES = [
  ['夺取全国胜利，这只是万里长征走完了第一步。', '《在中国共产党第七届中央委员会第二次全体会议上的报告》'],
  ['没有调查，就没有发言权；做内容先看真实数据，再下笔。', '实事求是创作论'],
  ['完成比完美值钱十倍，持续在场的人终会迎来复利爆发。', 'TrendOS 创作者手记'],
  ['天下难事，必作于易；天下大事，必作于细。', '《道德经》'],
];

const POSTER_PALETTES = {
  xhs: 'linear-gradient(145deg, #FF2442, #BE123C)',
  douyin: 'linear-gradient(145deg, #111827, #312E81)',
  github: 'linear-gradient(145deg, #0F172A, #334155)',
  bili: 'linear-gradient(145deg, #0284C7, #EC4899)',
  zhihu: 'linear-gradient(145deg, #1D4ED8, #1E3A8A)',
  default: 'linear-gradient(145deg, #0F766E, #111827)',
};

function fmtDateShort(ts) {
  if (!ts) return '';
  const d = new Date(ts * 1000);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

window._posterFallback = function(imgEl) {
  const box = imgEl.parentNode;
  if (!box) return;
  const title = box.dataset.ptitle || '热门选题';
  const plat = box.dataset.pplat || '精选';
  imgEl.remove();
  const div = document.createElement('div');
  div.className = 'st-cov-poster';
  div.innerHTML = `<b>${esc(title.slice(0, 18))}</b><small>${esc(plat)}</small>`;
  box.appendChild(div);
};

function renderSuperCard(it, idx, isTrash = false) {
  const m = it.metrics || {}, ex = it.extra || {};
  const cleanTitle = ((ex.zh_title || it.title) || '').replace(/^【[^】]+】/, '').trim();
  const th = realThumbUrl(it);
  const src = it.source || '';
  const bg = src.startsWith('xhs') ? POSTER_PALETTES.xhs : src.startsWith('douyin') ? POSTER_PALETTES.douyin
    : src.startsWith('github') ? POSTER_PALETTES.github : src.startsWith('bili') ? POSTER_PALETTES.bili
    : src.startsWith('zhihu') ? POSTER_PALETTES.zhihu : POSTER_PALETTES.default;

  const likes = m.likes ?? m.stars ?? it.heat ?? 0;
  const collects = m.collects ?? m.bookmarks ?? m.rts ?? m.forks ?? '';
  const fans = m.fans ?? m.followers ?? '';
  const isStar = it.status === 'starred';

  return `<article class="st-card" data-id="${esc(it.id)}">
    <div class="st-cov" style="background:${bg}" data-ptitle="${esc(cleanTitle)}" data-pplat="${esc(it.source_label)}" data-sact="open">
      <span class="st-rank">${idx + 1}</span>
      <div class="st-cov-poster"><b>${esc(cleanTitle.slice(0, 18))}</b><small>${esc(it.source_label)}</small></div>
      ${th ? `<img loading="lazy" src="${th}" onload="if(this.naturalWidth<90||this.naturalHeight<60)this.remove()" onerror="this.remove()">` : ''}
    </div>
    <div class="st-body">
      <div>
        <div class="st-title" data-sact="rewrite" title="${esc(cleanTitle)}">${esc(cleanTitle)}</div>
        <div class="st-author-row" style="margin-top:5px">
          <span>${esc(it.source_label)}</span>
          ${it.author && it.author !== it.source_label ? `<span>${esc(it.author)}</span>` : ''}
          <span>${fmtDateShort(it.published_at)}</span>
        </div>
      </div>

      <div class="st-metrics">
        ${src.startsWith('github')
          ? `<span><b>${fnum(likes)}</b>Stars</span>${m.stars_today ? `<span><b>+${fnum(m.stars_today)}</b>今日</span>` : ''}`
          : `<span><b>${fnum(likes)}</b>${m.likes !== undefined ? '赞' : '热度'}</span>
             <span><b>${collects !== '' ? fnum(collects) : '—'}</b>收藏</span>
             <span><b>${fans !== '' ? fnum(fans) : '—'}</b>粉丝</span>`}
      </div>

      <div class="st-acts">
        ${isTrash
          ? `<button class="act-pick" data-sact="restore">恢复选题</button>`
          : `<button class="act-pick ${isStar ? 'on' : ''}" data-sact="star">${isStar ? '✓ 已入选题' : '加入选题'}</button>
             <button class="act-cmt" data-sact="cmt">💬 评论AI分析</button>
             <button class="act-dec" data-sact="dec">🎬 视频拆解</button>
             <button class="act-pass" data-sact="ignore">✨ 不合适</button>`}
      </div>
    </div>
  </article>`;
}

async function openCommentAnalysis(id, force = 0) {
  modal(`<div class="row"><h3>💬 评论区 AI 痛点与变现分析</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div><div class="empty">正在透视受众情绪与高频追问…</div>`);
  try {
    const [it, r] = await Promise.all([api(`/api/items/${encodeURIComponent(id)}/detail`), api(`/api/items/${encodeURIComponent(id)}/comment_analysis?force=${force}`, {method: 'POST'})]);
    modal(`<div class="row"><h3>💬 评论区 AI 洞察</h3>
      <div class="row">
        <button class="btn sm" id="caRerun">重新分析</button>
        <button class="btn sm primary" id="caWriteNext">⚡ 写衍生爆款</button>
        <button class="btn sm ghost" onclick="closeModal()">关闭</button>
      </div></div>
      <div class="callout" style="margin:12px 0"><b>受众核心风向：</b>${esc(r.sentiment)}</div>
      <div class="two">
        <div class="panel">
          <h5><span>🔥 观众最关心的 3 大痛点</span></h5>
          ${(r.pain_points || []).map((p, i) => `<p class="small ink2" style="margin:8px 0"><b>0${i + 1}.</b> ${esc(p)}</p>`).join('')}
        </div>
        <div class="panel">
          <h5><span>📌 评论区置顶引流 / 互动话术</span></h5>
          ${(r.pinned_hooks || []).map(h => `<div class="wb-row" style="margin:6px 0"><span class="small" style="flex:1">${esc(h)}</span><button class="btn sm" data-copy="${esc(h)}">复制</button></div>`).join('')}
        </div>
      </div>
      <div class="panel" style="margin-top:12px">
        <div class="row"><span>💡 <b>衍生必爆新选题：</b>${esc(r.follow_topic || '')}</span><button class="btn sm primary" id="caPack">一键生成全套稿</button></div>
      </div>`);
    $('#caRerun').onclick = () => openCommentAnalysis(id, 1);
    const goNew = async () => {
      closeModal(); toast('正在生成衍生爆款全套发布包…', 5000);
      const res = await api('/api/publish_pack', {method: 'POST', body: {input: r.follow_topic || it.title}});
      S.art = {mode: 'edit', curId: res.article.id, plat: 'wechat', monthOffset: 0}; goView('drafts');
    };
    $('#caWriteNext').onclick = goNew;
    $('#caPack').onclick = goNew;
  } catch (e) { modal(`<div class="row"><h3>分析失败</h3><button class="btn sm" onclick="closeModal()">关闭</button></div><p>${esc(e.message)}</p>`); }
}

async function renderSuperTopics() {
  const sf = S.super;
  const dpOff = S._dpOff || 0;
  const dpFold = localStorage.getItem('trendos_dp_fold') === '1';
  const [data, dp] = await Promise.all([
    api('/api/super_topics?' + new URLSearchParams(sf)),
    api('/api/daily_picks?offset=' + dpOff).catch(() => ({picks: []})),
  ]);
  const picks = dp.picks || [];
  const now = new Date();
  const wk = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][now.getDay()];
  const qt = DAILY_QUOTES[now.getDate() % DAILY_QUOTES.length];

  if ($('#n-super')) $('#n-super').textContent = data.total_all || '';
  if ($('#n-starred')) $('#n-starred').textContent = data.starred_count || '';

  $('#main').innerHTML = `<div class="page">
    <div class="st-banner">
      <div class="st-ban-left">
        <div class="cal-flip">
          <div class="cal-flip-m">${now.getMonth() + 1}月</div>
          <div class="cal-flip-d">${now.getDate()}</div>
          <div class="cal-flip-w">${wk}</div>
        </div>
        <div class="st-ban-title">
          <h1>超爆选题</h1>
          <p>支持多渠道低粉爆款、开源榜单与 AI 长视频筛选、加入选题及一键拆解成稿。</p>
        </div>
      </div>
      <div class="st-quote">
        <div><span class="qmark">❝</span><b>${esc(qt[0])}</b></div>
        <small>—— ${esc(qt[1])}</small>
      </div>
    </div>

    ${picks.length ? `<div class="dp-wrap">
      <div class="dp-head">
        <div class="row" style="gap:8px">
          <b style="font-size:15px">⚡ 今日必做 3 题</b>
          <span class="small muted">省去翻 3,000 条 · 打开工作台点 1 下直接出全套成稿</span>
        </div>
        <div class="row" style="gap:6px">
          <button class="btn sm ghost" id="dpNext">🔄 换 3 条</button>
          <button class="btn sm ghost" id="dpToggle">${dpFold ? '展开 ▾' : '收起 ▴'}</button>
        </div>
      </div>
      ${dpFold ? '' : `<div class="dp-grid" id="dpGrid">
        ${picks.map((p, i) => `<div class="dp-card">
          <div>
            <div class="row" style="margin-bottom:6px">
              <span class="badge ok">${esc(p.slot)}</span>
              <span class="small muted mono">${esc(p.source)} · ${esc(p.score)}</span>
            </div>
            <div class="dp-title" title="${esc(p.title)}">${esc(p.title)}</div>
            <div class="dp-reason" style="margin-top:5px">${esc(p.reason)}</div>
          </div>
          <div class="row" style="margin-top:6px">
            ${p.item_id ? `<button class="btn sm ghost" data-dpdec="${esc(p.item_id)}">拆解</button>` : '<span></span>'}
            <button class="btn sm primary" data-dppack="${i}">⚡ 一键出全套</button>
          </div>
        </div>`).join('')}
      </div>`}
    </div>` : ''}

    <div class="st-chan-box" id="stChans">
      ${data.channels.map(c => `<div class="st-chan ${sf.channel === c.id && !sf.trash ? 'active' : ''}" data-sch="${esc(c.id)}">
        <span>${esc(c.label)}</span><span class="cnt">${c.count}</span>
      </div>`).join('')}
      <button class="st-mine-btn" id="stMineBtn">🔥 我的搜题</button>
    </div>

    <div class="st-tag-row" id="stTags">
      ${data.tags.map(t => `<div class="st-tag ${sf.tag === t.name ? 'active' : ''}" data-stag="${esc(t.name)}">
        ${esc(t.label)} <span>${t.count}</span>
      </div>`).join('')}
    </div>

    <div class="st-filter-bar">
      <input type="text" id="stQ" value="${esc(sf.q)}" placeholder="搜索标题、作者、话题…">
      <span class="small muted">形式</span>
      <select id="stFmt">
        <option value="" ${!sf.fmt ? 'selected' : ''}>全部</option>
        <option value="image" ${sf.fmt === 'image' ? 'selected' : ''}>图文</option>
        <option value="video" ${sf.fmt === 'video' ? 'selected' : ''}>视频</option>
      </select>
      <span class="small muted">发布日期</span>
      <select id="stDays">
        <option value="0" ${sf.days === 0 ? 'selected' : ''}>全部日期</option>
        <option value="1" ${sf.days === 1 ? 'selected' : ''}>24小时内</option>
        <option value="3" ${sf.days === 3 ? 'selected' : ''}>近3天</option>
        <option value="7" ${sf.days === 7 ? 'selected' : ''}>近7天</option>
      </select>
      <span class="spacer"></span>
      <button class="btn sm" id="stRefresh">🔄 刷新热榜</button>
      <button class="btn sm ${sf.trash ? 'primary' : ''}" id="stTrash">🗑 垃圾篓 (${data.trash_count})</button>
    </div>

    <div class="st-sec-bar">
      <div>
        <b style="font-size:17px">${sf.trash ? '垃圾篓（已过滤不合适选题）' : '全部素材'}</b>
        <span class="small muted" style="margin-left:8px">共匹配 ${data.matched} 条 · 点标题直接改写四轨文案</span>
      </div>
      <div class="st-sorts" id="stSorts">
        ${[['score', '综合 ↓'], ['heat', '热度 ↕'], ['likes', '点赞 ↕'], ['collects', '收藏 ↕'], ['new', '发布时间 ↕']].map(([k, l]) =>
          `<span class="st-sort ${sf.sort === k ? 'active' : ''}" data-ssort="${k}">${l}</span>`).join('')}
      </div>
    </div>

    <div class="st-grid" id="stGrid">
      ${data.items.map((it, idx) => renderSuperCard(it, idx, !!sf.trash)).join('') || '<div class="empty" style="grid-column:1/-1">当前筛选条件下暂无素材，可点「🔥 我的搜题」实时挖掘或切换「全部选题」</div>'}
    </div>
  </div>`;

  if ($('#dpNext')) $('#dpNext').onclick = () => { S._dpOff = ((S._dpOff || 0) + 1) % 10; renderSuperTopics(); };
  if ($('#dpToggle')) $('#dpToggle').onclick = () => { localStorage.setItem('trendos_dp_fold', dpFold ? '0' : '1'); renderSuperTopics(); };
  $$('[data-dpdec]').forEach(b => b.onclick = () => { S._decItemId = b.dataset.dpdec; goView('deconstruct'); });
  $$('[data-dppack]').forEach(b => b.onclick = async () => {
    const p = picks[+b.dataset.dppack]; if (!p) return;
    b.disabled = true; b.textContent = '生成全套中…';
    try {
      const r = await api('/api/publish_pack', {method: 'POST', body: {input: p.input || p.title}});
      toast('已生成全套发布包（公众号 + 小红书 + X + 抖音 + 多图卡片）！', 4000);
      S.art = {mode: 'edit', curId: r.article.id, plat: 'wechat', monthOffset: 0};
      goView('drafts');
    } catch (e) { toast(e.message); b.disabled = false; b.textContent = '⚡ 一键出全套'; }
  });
  $$('#stChans [data-sch]').forEach(el => el.onclick = () => { sf.channel = el.dataset.sch; sf.trash = 0; renderSuperTopics(); });
  $$('#stTags [data-stag]').forEach(el => el.onclick = () => { sf.tag = el.dataset.stag; renderSuperTopics(); });
  $$('#stSorts [data-ssort]').forEach(el => el.onclick = () => { sf.sort = el.dataset.ssort; renderSuperTopics(); });
  $('#stFmt').onchange = e => { sf.fmt = e.target.value; renderSuperTopics(); };
  $('#stDays').onchange = e => { sf.days = +e.target.value; renderSuperTopics(); };
  $('#stTrash').onclick = () => { sf.trash = sf.trash ? 0 : 1; renderSuperTopics(); };
  $('#stRefresh').onclick = async () => { await api('/api/refresh', {method: 'POST', body: {preset: 'all'}}); toast('正在刷新多平台选题，约 10 秒后同步'); setTimeout(() => S.view === 'super' && renderSuperTopics(), 10000); };
  let tm; $('#stQ').oninput = e => { clearTimeout(tm); tm = setTimeout(() => { sf.q = e.target.value; renderSuperTopics(); }, 260); };

  $('#stMineBtn').onclick = () => {
    modal(`<div class="row"><h3>🔥 我的搜题（按赛道关键词实时挖低粉爆款）</h3><button class="btn sm ghost" onclick="closeModal()">关闭</button></div>
      <div class="form" style="margin-top:14px">
        <label>挖掘平台</label><select id="smPlat"><option value="xiaohongshu">小红书</option><option value="douyin">抖音</option><option value="twitter">X / Twitter</option></select>
        <label>赛道关键词</label><input type="text" id="smKw" value="${esc(sf.q || 'AI 智能体 工作流')}" placeholder="如：AI短剧 / 豆包教程 / 提示词 / 副业">
      </div>
      <div class="row" style="margin-top:16px;justify-content:flex-end"><button class="btn" onclick="closeModal()">取消</button><button class="btn primary" id="smGo">立即搜题入库</button></div>`);
    $('#smGo').onclick = async () => {
      const b = $('#smGo'); b.disabled = true; b.textContent = '搜题挖掘中…';
      try {
        const kw = $('#smKw').value.trim();
        await api('/api/burst/mine', {method: 'POST', body: {keyword: kw}}).catch(() => {});
        await api('/api/opencli/burst', {method: 'POST', body: {platform: $('#smPlat').value, query: kw}}).catch(() => {});
        closeModal(); sf.q = kw; toast('搜题完成，已刷新展示'); renderSuperTopics();
      } catch (e) { toast(e.message); b.disabled = false; b.textContent = '立即搜题入库'; }
    };
  };

  $('#stGrid').onclick = async e => {
    const act = e.target.closest('[data-sact]'); if (!act) return;
    const card = act.closest('[data-id]'); const id = card.dataset.id;
    const a = act.dataset.sact;
    if (a === 'open') { const it = data.items.find(x => x.id === id); if (it && it.url) window.open(it.url, '_blank'); return; }
    if (a === 'rewrite') return openRewrite(id);
    if (a === 'cmt') return openCommentAnalysis(id);
    if (a === 'dec') { S._decItemId = id; return goView('deconstruct'); }
    if (a === 'star') {
      const on = act.classList.contains('on');
      await api(`/api/items/${encodeURIComponent(id)}/status`, {method: 'POST', body: {status: on ? 'new' : 'starred'}});
      act.classList.toggle('on', !on);
      act.textContent = !on ? '✓ 已入选题' : '加入选题';
      loadMeta();
      toast(!on ? '已加入「我的选题」' : '已移出我的选题');
    }
    if (a === 'ignore') {
      await api(`/api/items/${encodeURIComponent(id)}/status`, {method: 'POST', body: {status: 'ignored'}});
      card.remove(); toast('已移入垃圾篓');
    }
    if (a === 'restore') {
      await api(`/api/items/${encodeURIComponent(id)}/status`, {method: 'POST', body: {status: 'new'}});
      card.remove(); toast('已恢复选题');
    }
  };
}

/* ---------------- ✨ 超棒视频与爆款拆解中心 ---------------- */
async function renderDeconstruct() {
  const autoId = S._decItemId || ''; S._decItemId = '';
  const hist = (await api('/api/deconstruct/list')).items || [];
  let cur = S._curDec || hist[0] || null;

  const paint = () => {
    const d = cur ? (cur.data || {}) : null;
    $('#main').innerHTML = `<div class="page">
      <div class="page-head">
        <div><h1>✨ 超棒爆款视频 / 图文拆解</h1><p>粘贴任意小红书、抖音、B站、YouTube、公众号链接或从「超爆选题」一键送入，像素级拆出黄金钩子、分镜节奏与 1:1 仿写新稿</p></div>
      </div>

      <div class="wb-reactor" style="margin-bottom:18px">
        <div class="wb-input-wrap" style="margin-bottom:0">
          <input type="text" class="wb-input" id="decIn" placeholder="粘贴爆款视频/文章链接，或直接输入爆款标题与台词文本…">
          <button class="btn primary" id="decRun">✨ 立即深度拆解</button>
        </div>
      </div>

      ${d ? `<div class="panel" style="margin-bottom:18px">
        <div class="row" style="flex-wrap:wrap;margin-bottom:12px">
          <div>
            <span class="badge ok">${esc(cur.platform || '爆款拆解')}</span>
            <b style="font-size:17px;margin-left:8px">${esc(cur.title)}</b>
          </div>
          <div class="row" style="gap:8px">
            ${cur.url ? `<a class="btn sm ghost" href="${esc(cur.url)}" target="_blank">查看原帖 ↗</a>` : ''}
            <button class="btn sm" data-copy="${esc(d.clone_script || '')}">复制仿写稿</button>
            <button class="btn sm primary" id="decToArt">📝 送入多平台文案精编</button>
          </div>
        </div>

        <div class="callout" style="margin-bottom:14px"><b>🎯 黄金前 3 秒钩子解析：</b>${esc(d.hook_3s || '')}</div>
        <div class="pills" style="margin-bottom:14px">${(d.viral_genes || []).map(g => `<span class="pill active">🔥 ${esc(g)}</span>`).join('')}</div>

        <div class="two" style="margin-bottom:14px">
          <div class="panel" style="background:var(--bg)">
            <h5><span>🎬 分镜 / 段落节奏时间轴</span></h5>
            ${(d.segments || []).map(s => `<div style="padding:8px 0;border-bottom:1px dashed var(--border)">
              <div class="row"><span class="badge mono">${esc(s.time)}</span><b>${esc(s.stage)}</b><span class="spacer"></span></div>
              <div class="small ink2" style="margin-top:4px">${esc(s.action)}</div>
            </div>`).join('')}
          </div>
          <div style="display:flex;flex-direction:column;gap:12px">
            <div class="panel" style="background:var(--bg)">
              <h5><span>📐 万能可套用句式骨架</span><button class="btn sm" data-copy="${esc(d.skeleton || '')}">复制骨架</button></h5>
              <div class="pre">${esc(d.skeleton || '')}</div>
            </div>
            <div class="panel" style="background:var(--bg)">
              <h5><span>⚡ 1:1 结构级仿写新稿</span><button class="btn sm primary" data-copy="${esc(d.clone_script || '')}">复制成稿</button></h5>
              <div class="pre">${esc(d.clone_script || '')}</div>
            </div>
          </div>
        </div>
      </div>` : ''}

      <div class="panel">
        <b style="display:block;margin-bottom:10px">📚 历史拆解档案 (${hist.length})</b>
        <div class="bk-list" id="decHist">
          ${hist.map((h, i) => `<div class="bk-row" style="cursor:pointer" data-dhidx="${i}">
            <div class="bk-ico">✨</div>
            <div class="bk-info">
              <div class="bk-name">${esc(h.title)}</div>
              <div class="bk-sub">${esc(h.platform)} · ${ago(h.created_at)}</div>
            </div>
            <div class="bk-acts">
              <button class="btn sm" data-dhview="${i}">查看报告</button>
              <button class="btn sm ghost red" data-dhdel="${h.id}">删除</button>
            </div>
          </div>`).join('') || '<div class="empty">尚无拆解档案，上方粘贴链接或在「超爆选题」点「🎬 视频拆解」即可生成</div>'}
        </div>
      </div>
    </div>`;

    $('#decRun').onclick = async () => {
      const val = $('#decIn').value.trim(); if (!val) return toast('请粘贴链接或输入内容');
      const b = $('#decRun'); b.disabled = true; b.textContent = '✨ 正在像素级拆解…';
      try {
        cur = S._curDec = await api('/api/deconstruct', {method: 'POST', body: {input: val}});
        renderDeconstruct();
      } catch (e) { toast(e.message); b.disabled = false; b.textContent = '✨ 立即深度拆解'; }
    };
    if ($('#decToArt') && cur) $('#decToArt').onclick = async () => {
      const sc = (cur.data || {}).clone_script || '';
      const art = await api('/api/articles', {method: 'POST', body: {title: '【仿写】' + cur.title.slice(0, 32), variants: {douyin: sc, xhs: sc, wechat: `# ${cur.title}\n\n${sc}`, origin: sc}}});
      S.art = {mode: 'edit', curId: art.id, plat: 'douyin', monthOffset: 0}; goView('drafts');
    };
    $('#decHist').onclick = async e => {
      const del = e.target.closest('[data-dhdel]');
      if (del) { e.stopPropagation(); await api(`/api/deconstruct/${del.dataset.dhdel}`, {method: 'DELETE'}); S._curDec = null; renderDeconstruct(); return; }
      const row = e.target.closest('[data-dhidx]');
      if (row) { cur = S._curDec = hist[+row.dataset.dhidx]; paint(); }
    };
  };

  if (autoId) {
    $('#main').innerHTML = `<div class="page"><div class="empty" style="padding:80px 16px">✨ 正在对该选题进行前 3 秒钩子、分镜节奏与 1:1 仿写拆解…</div></div>`;
    try { cur = S._curDec = await api('/api/deconstruct', {method: 'POST', body: {item_id: autoId}}); }
    catch (e) { toast(e.message); }
    return renderDeconstruct();
  }
  paint();
}

document.addEventListener('paste', async e => {
  if (S.view !== 'assets') return;
  const item = [...(e.clipboardData?.items || [])].find(i => i.type.startsWith('image/'));
  if (!item) return;
  const rd = new FileReader();
  rd.onload = async () => { await api('/api/media/upload', {method: 'POST', body: {data_url: rd.result}}); toast('剪贴板截图已存入素材库'); renderAssets(); };
  rd.readAsDataURL(item.getAsFile());
});

async function renderMyTopics() {
  const rows = await api('/api/items?status=starred&hours=0&limit=120');
  $('#main').innerHTML = `<div class="page">
    <div class="st-banner">
      <div class="st-ban-left">
        <div class="st-ban-title">
          <h1>🔖 我的选题篮 (${rows.length})</h1>
          <p>在「超爆选题」加入的待写素材全部汇聚于此，支持一键生成四轨文案、评论 AI 痛点分析与像素级拆解。</p>
        </div>
      </div>
      <div class="row" style="gap:8px">
        <button class="btn" onclick="goView('super')">＋ 去超爆选题挑素材</button>
        <button class="btn primary" onclick="goView('drafts')">进入多平台文案精编 →</button>
      </div>
    </div>
    <div class="st-grid" id="myTopicGrid">
      ${rows.map((it, idx) => renderSuperCard(it, idx, false)).join('') || '<div class="empty" style="grid-column:1/-1">选题篮还是空的，去「超爆选题」点「加入选题」收进来吧！</div>'}
    </div>
  </div>`;
  $('#myTopicGrid').onclick = async e => {
    const act = e.target.closest('[data-sact]'); if (!act) return;
    const card = act.closest('[data-id]'); const id = card.dataset.id;
    const a = act.dataset.sact;
    if (a === 'open') { const it = rows.find(x => x.id === id); if (it && it.url) window.open(it.url, '_blank'); return; }
    if (a === 'rewrite') return openRewrite(id);
    if (a === 'cmt') return openCommentAnalysis(id);
    if (a === 'dec') { S._decItemId = id; return goView('deconstruct'); }
    if (a === 'star' || a === 'ignore') {
      await api(`/api/items/${encodeURIComponent(id)}/status`, {method: 'POST', body: {status: a === 'ignore' ? 'ignored' : 'new'}});
      card.remove(); loadMeta(); toast('已从我的选题移出');
    }
  };
}

/* ---------------- 🧩 Agent Skill 技能抓取雷达 (直连 skills.sh 全球热榜) ---------------- */
const SKILL_CAT_META = {
  '视频与多媒体': {ico: '🎬', st: 'background:rgba(236,72,153,.11);color:#db2777;border-color:rgba(236,72,153,.24)'},
  '浏览器与自动化': {ico: '🌐', st: 'background:rgba(6,182,212,.11);color:#0891b2;border-color:rgba(6,182,212,.24)'},
  '前端与设计': {ico: '🎨', st: 'background:rgba(139,92,246,.11);color:#7c3aed;border-color:rgba(139,92,246,.24)'},
  '编程与架构': {ico: '⚙️', st: 'background:rgba(37,99,235,.11);color:#2563eb;border-color:rgba(37,99,235,.24)'},
  '写作与营销': {ico: '✍️', st: 'background:rgba(245,158,11,.12);color:#d97706;border-color:rgba(245,158,11,.25)'},
  '效率与研究': {ico: '⚡', st: 'background:rgba(16,185,129,.11);color:#059669;border-color:rgba(16,185,129,.24)'},
};
function skillSparkSvg(series) {
  let arr = Array.isArray(series) ? series : [];
  if (typeof series === 'string') { try { arr = JSON.parse(series); } catch { arr = []; } }
  if (!arr.length) return '';
  const vals = arr.map(v => Number(v) || 0);
  const max = Math.max(1, ...vals);
  const min = Math.min(...vals);
  const span = Math.max(1, max - min);
  const w = 96, h = 30, pad = 3;
  const pts = vals.map((v, i) => {
    const x = vals.length === 1 ? w / 2 : pad + (i / (vals.length - 1)) * (w - pad * 2);
    const y = h - pad - ((v - min) / span) * (h - pad * 2);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  const area = `${pad},${h} ${pts.join(' ')} ${w - pad},${h}`;
  const trendUp = vals[vals.length - 1] >= vals[0];
  const stroke = trendUp ? '#10b981' : '#6366f1';
  const fill = trendUp ? 'rgba(16,185,129,.18)' : 'rgba(99,102,241,.16)';
  return `<svg class="sk-spark" viewBox="0 0 ${w} ${h}" title="近 ${vals.length} 周安装趋势：${vals.join(' → ')}">
    <polygon points="${area}" fill="${fill}"/>
    <polyline points="${pts.join(' ')}" fill="none" stroke="${stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
  </svg>`;
}
async function renderSkills() {
  const cf = S._skillCat || '';
  const q = S._skillQ || '';
  const sort = S._skillSort || 'installs';
  const data = await api('/api/skills?' + new URLSearchParams({category: cf, q, sort}));
  const items = data.items || [];
  const cats = data.categories || [];
  const avaColors = ['#2563eb', '#7c3aed', '#059669', '#d97706', '#db2777', '#0891b2', '#4f46e5'];

  $('#main').innerHTML = `<div class="page">
    <div class="st-banner">
      <div class="st-ban-left">
        <div class="st-ban-title">
          <h1>🧩 Agent Skill 技能雷达 (${data.total})</h1>
          <p>直连 skills.sh 全球实时榜单（支持 Claude Code / Codex / Cursor / Antigravity）· 附作者头像与 8 周安装趋势曲线。</p>
        </div>
      </div>
      <div class="row" style="gap:8px">
        <button class="btn primary" id="skSync">🔄 抓取最新 Skill 榜单</button>
      </div>
    </div>

    <div class="st-tag-row" id="skCats">
      <div class="st-tag ${!cf ? 'active' : ''}" data-sc="">全部技能 <span>${data.total}</span></div>
      ${cats.map(c => {
        const cm = SKILL_CAT_META[c.name] || {ico: '🧩'};
        return `<div class="st-tag ${cf === c.name ? 'active' : ''}" data-sc="${esc(c.name)}">${cm.ico} ${esc(c.name)} <span>${c.count}</span></div>`;
      }).join('')}
    </div>

    <div class="st-filter-bar">
      <input type="text" id="skQ" value="${esc(q)}" placeholder="搜索 Skill 名称、作者仓库或功能…">
      <span class="spacer"></span>
      <div class="st-sorts" id="skSorts">
        <span class="st-sort ${sort === 'installs' ? 'active' : ''}" data-ss="installs">总安装量 ↓</span>
        <span class="st-sort ${sort === 'weekly' ? 'active' : ''}" data-ss="weekly">近期飙升 ↕</span>
      </div>
    </div>

    <div class="sk-grid" id="skGrid">
      ${items.map((s, idx) => {
        const owner = (s.source || '').split('/')[0] || 'skill';
        const avaBg = avaColors[idx % avaColors.length];
        const avaUrl = `https://github.com/${encodeURIComponent(owner)}.png?size=96`;
        const cm = SKILL_CAT_META[s.category] || {ico: '🧩', st: 'background:var(--bg-soft);color:var(--ink2);border-color:var(--border)'};
        return `<article class="sk-card" data-sid="${s.id}">
        <div>
          <div class="sk-head">
            <div class="sk-ava" style="background:${avaBg}" title="${esc(owner)}">
              <img loading="lazy" src="${esc(img(avaUrl))}" alt="${esc(owner)}" onerror="this.remove()">
              <span class="sk-rank-dot">#${idx + 1}</span>
            </div>
            <div style="flex:1;min-width:0">
              <div class="row" style="gap:6px;margin-bottom:4px">
                <div class="row" style="gap:6px;min-width:0">
                  <b style="font-size:15px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(s.name)}</b>
                  ${s.is_official ? '<span class="badge ok">✓ 官方</span>' : ''}
                </div>
                <button class="btn sm ghost" data-skstar="${s.id}">${s.starred ? '★ 已收藏' : '☆ 收藏'}</button>
              </div>
              <div class="row small muted" style="justify-content:flex-start;gap:8px;flex-wrap:wrap">
                <span class="sk-cat-pill" style="${cm.st}">${cm.ico} ${esc(s.category)}</span>
                <span class="mono" style="font-size:11.5px">${esc(s.source)}</span>
              </div>
            </div>
          </div>
          <div class="sk-metrics-row">
            <div class="st-metrics" style="margin:0;gap:14px">
              <span><b>${fnum(s.installs)}</b>累计安装</span>
              ${s.weekly_total ? `<span><b style="color:var(--accent-green)">+${fnum(s.weekly_total)}</b>近两周</span>` : ''}
            </div>
            ${skillSparkSvg(s.weekly_series)}
          </div>
          <div class="sk-cmd">
            <code title="${esc(s.install_cmd)}">${esc(s.install_cmd)}</code>
            <button class="btn sm" data-copy="${esc(s.install_cmd)}">复制</button>
          </div>
        </div>
        <div class="row" style="padding-top:8px;border-top:1px solid var(--border)">
          <div class="row" style="gap:6px">
            <a class="btn sm ghost" href="${esc(s.url)}" target="_blank">skills.sh ↗</a>
            <a class="btn sm ghost" href="${esc(s.github_url)}" target="_blank">GitHub ↗</a>
          </div>
          <button class="btn sm primary" data-skwrite="${idx}">⚡ 写爆款推荐帖</button>
        </div>
      </article>`;
      }).join('') || '<div class="empty" style="grid-column:1/-1">暂无 Skill 数据，点右上角「🔄 抓取最新 Skill 榜单」实时拉取</div>'}
    </div>
  </div>`;

  $$('#skCats [data-sc]').forEach(el => el.onclick = () => { S._skillCat = el.dataset.sc; renderSkills(); });
  $$('#skSorts [data-ss]').forEach(el => el.onclick = () => { S._skillSort = el.dataset.ss; renderSkills(); });
  let tm; $('#skQ').oninput = e => { clearTimeout(tm); tm = setTimeout(() => { S._skillQ = e.target.value; renderSkills(); }, 240); };
  $('#skSync').onclick = async () => {
    const b = $('#skSync'); b.disabled = true; b.textContent = '🔄 抓取中…';
    try { const r = await api('/api/skills/sync', {method: 'POST'}); toast(r.msg, 4500); renderSkills(); }
    catch (e) { toast(e.message); b.disabled = false; b.textContent = '🔄 抓取最新 Skill 榜单'; }
  };
  $('#skGrid').onclick = async e => {
    const st = e.target.closest('[data-skstar]');
    if (st) { await api(`/api/skills/${st.dataset.skstar}/star`, {method: 'POST'}); renderSkills(); return; }
    const wr = e.target.closest('[data-skwrite]');
    if (wr) {
      const s = items[+wr.dataset.skwrite]; if (!s) return;
      wr.disabled = true; wr.textContent = '生成中…';
      try {
        const topic = `爆火 Agent Skill 推荐：${s.name}（${s.source}，累计安装 ${fnum(s.installs)}，安装命令：${s.install_cmd}）`;
        const r = await api('/api/publish_pack', {method: 'POST', body: {input: topic}});
        toast('已生成全平台 Skill 种草发布包！');
        S.art = {mode: 'edit', curId: r.article.id, plat: 'wechat', monthOffset: 0}; goView('drafts');
      } catch (err) { toast(err.message); wr.disabled = false; wr.textContent = '⚡ 写爆款推荐帖'; }
    }
  };
}

/* ---------------- ⭐ 个人收藏（精选外链一键跳转 · 功能一目了然） ---------------- */
async function renderBookmarks() {
  const data = await api('/api/bookmarks');
  const items = data.items || [];
  const tagF = S._bmTag || '';
  const q = S._bmQ || '';
  const ql = q.trim().toLowerCase();
  const tags = [...new Set(items.map(x => x.tag).filter(Boolean))];
  const shown = items.filter(x => {
    if (tagF && x.tag !== tagF) return false;
    if (ql) {
      const hay = `${x.title} ${x.desc || ''} ${x.url || ''} ${x.tag || ''} ${(x.highlights || []).join(' ')}`.toLowerCase();
      if (!hay.includes(ql)) return false;
    }
    return true;
  });
  const hostOf = u => { try { return new URL(u).hostname.replace(/^www\./, ''); } catch { return u; } };

  $('#main').innerHTML = `<div class="page">
    <div class="st-banner">
      <div class="st-ban-left">
        <div class="st-ban-title">
          <h1>⭐ 个人收藏 (${items.length})</h1>
          <p>每个网站一句话讲清「干嘛用的」+ 核心亮点标签，点击整张卡片直接新窗口跳转。</p>
        </div>
      </div>
      <div class="row" style="gap:8px">
        <button class="btn primary" id="bmAdd">＋ 添加收藏网址</button>
      </div>
    </div>

    <div class="st-tag-row" id="bmTags">
      <div class="st-tag ${!tagF ? 'active' : ''}" data-bt="">全部收藏 <span>${items.length}</span></div>
      ${tags.map(t => `<div class="st-tag ${tagF === t ? 'active' : ''}" data-bt="${esc(t)}">${esc(t)} <span>${items.filter(x => x.tag === t).length}</span></div>`).join('')}
    </div>

    <div class="st-filter-bar">
      <input type="text" id="bmQ" value="${esc(q)}" placeholder="搜索网站名、用途（如：算法/隐私/设计/提示词/Gemini）…">
      <span class="spacer"></span>
      <span class="small muted">共 ${shown.length} 个宝藏站点 · 点任意卡片即刻直达</span>
    </div>

    <div class="bm-grid" id="bmGrid">
      ${shown.map(b => {
        const host = hostOf(b.url);
        const hl = b.highlights || [];
        return `<div class="bm-card spot clickable" data-bmopen="${esc(b.url)}">
          <div>
            <div class="bm-head">
              <div class="bm-ico" style="background:${esc(b.color || '#2563eb')}">
                <span>${esc(b.ico || '⭐')}</span>
              </div>
              <div style="flex:1;min-width:0">
                <div class="row" style="gap:6px;margin-bottom:3px">
                  <b style="font-size:15.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(b.title)}</b>
                  ${b.tag ? `<span class="badge">${esc(b.tag)}</span>` : ''}
                </div>
                <div class="bm-url" title="${esc(b.url)}">${esc(host)}</div>
              </div>
            </div>
            ${b.desc ? `<p class="bm-desc" style="margin-top:11px;color:var(--ink2);font-weight:500">${esc(b.desc)}</p>` : ''}
            ${hl.length ? `<div class="row" style="justify-content:flex-start;gap:5px;flex-wrap:wrap;margin-top:9px">${hl.map(h => `<span class="acc-cat-chip" style="font-size:11px;padding:2px 7px">✦ ${esc(h)}</span>`).join('')}</div>` : ''}
          </div>
          <div class="row" style="padding-top:10px;border-top:1px solid var(--border)">
            <button class="btn sm ghost" data-bmdel="${esc(b.id)}">移除</button>
            <a class="btn sm primary" href="${esc(b.url)}" target="_blank" rel="noopener">打开网站 ↗</a>
          </div>
        </div>`;
      }).join('') || '<div class="empty" style="grid-column:1/-1">没有匹配的收藏网址</div>'}
    </div>
  </div>`;

  $$('#bmTags [data-bt]').forEach(el => el.onclick = () => { S._bmTag = el.dataset.bt; renderBookmarks(); });
  let btm; $('#bmQ').oninput = e => { clearTimeout(btm); btm = setTimeout(() => { S._bmQ = e.target.value; renderBookmarks(); }, 200); };
  $('#bmAdd').onclick = () => {
    openModal(`
      <h3 style="margin:0 0 12px">⭐ 添加个人收藏网址</h3>
      <div style="display:flex;flex-direction:column;gap:10px">
        <input type="text" id="bmInUrl" placeholder="网址（如 https://...）">
        <input type="text" id="bmInTitle" placeholder="标题（选填，留空自动用域名）">
        <input type="text" id="bmInDesc" placeholder="一句话说明这个网站干嘛用的（推荐填写）">
        <div class="row" style="gap:8px">
          <input type="text" id="bmInTag" placeholder="分类（AI 案例 / 效率工具 / 视觉设计 / 互动学习）" value="个人收藏" style="flex:1">
          <input type="text" id="bmInIco" placeholder="图标" value="⭐" style="width:72px;text-align:center">
        </div>
        <div class="row" style="justify-content:flex-end;gap:8px;margin-top:6px">
          <button class="btn" onclick="closeModal()">取消</button>
          <button class="btn primary" id="bmSave">保存收藏</button>
        </div>
      </div>
    `);
    $('#bmSave').onclick = async () => {
      const url = $('#bmInUrl').value.trim();
      if (!url) return toast('请先输入网址');
      await api('/api/bookmarks', {
        method: 'POST',
        body: {
          url,
          title: $('#bmInTitle').value.trim(),
          desc: $('#bmInDesc').value.trim(),
          tag: $('#bmInTag').value.trim() || '个人收藏',
          ico: $('#bmInIco').value.trim() || '⭐',
        },
      });
      closeModal();
      toast('已加入个人收藏！');
      renderBookmarks();
    };
  };
  $('#bmGrid').onclick = async e => {
    const del = e.target.closest('[data-bmdel]');
    if (del) {
      e.stopPropagation();
      await api(`/api/bookmarks/${encodeURIComponent(del.dataset.bmdel)}`, {method: 'DELETE'});
      toast('已移除收藏');
      renderBookmarks();
      return;
    }
    if (e.target.closest('a,button')) return;
    const card = e.target.closest('[data-bmopen]');
    if (card) window.open(card.dataset.bmopen, '_blank', 'noopener');
  };
}

/* ---------------- 🏷️ 自媒体流量标签与官方活动 (小红书/抖音/豆包扶持) ---------------- */
const TT_PLAT_META = {
  '小红书': {ico: '📕', bg: '#ef4444'},
  '抖音': {ico: '🎵', bg: '#111827'},
  '豆包': {ico: '🤖', bg: '#2563eb'},
  '视频号': {ico: '📹', bg: '#059669'},
  '公众号': {ico: '💬', bg: '#10b981'},
  'B站': {ico: '📺', bg: '#ec4899'},
  '综合': {ico: '🏷️', bg: '#6366f1'},
};
async function renderTrafficTags() {
  const pf = S._ttPlat || '';
  const sf = S._ttStatus || 'active';
  const q = S._ttQ || '';
  if (!S._ttBasket) S._ttBasket = [];
  const basketSet = new Set(S._ttBasket);
  const data = await api('/api/traffic_tags?' + new URLSearchParams({platform: pf, status: sf, q}));
  const items = data.items || [];
  const plats = data.platforms || [];

  $('#main').innerHTML = `<div class="page">
    <div class="st-banner">
      <div class="st-ban-left">
        <div class="st-ban-title">
          <h1>🏷️ 自媒体流量标签与官方活动 (${data.total})</h1>
          <p>聚合小红书 · 抖音 · 豆包等平台官方流量扶持话题 · 点单个标签加入底部「组合篮」并复制，一键带去写爆款。</p>
        </div>
      </div>
      <div class="row" style="gap:8px">
        <button class="btn primary" id="ttSync">🔄 同步最新流量标签</button>
      </div>
    </div>

    <div class="st-tag-row" id="ttPlats">
      <div class="st-tag ${!pf ? 'active' : ''}" data-tp="">全部平台 <span>${data.total}</span></div>
      ${plats.map(p => {
        const pm = TT_PLAT_META[p.name] || TT_PLAT_META['综合'];
        return `<div class="st-tag ${pf === p.name ? 'active' : ''}" data-tp="${esc(p.name)}">${pm.ico} ${esc(p.name)} <span>${p.count}</span></div>`;
      }).join('')}
    </div>

    <div class="st-filter-bar">
      <div class="seg" id="ttSt">
        <span class="${sf === 'active' ? 'active' : ''}" data-ts="active">🟢 进行中 / 长期有效 (${data.active_count || 0})</span>
        <span class="${sf === '' ? 'active' : ''}" data-ts="">全部 (${data.total})</span>
        <span class="${sf === 'ended' ? 'active' : ''}" data-ts="ended">⏳ 已结束</span>
      </div>
      <input type="text" id="ttQ" value="${esc(q)}" placeholder="搜索活动名称、#话题标签或扶持条件…" style="max-width:280px">
      <span class="spacer"></span>
      ${data.synced_at ? `<span class="small muted">上次同步 ${ago(data.synced_at)}</span>` : ''}
    </div>

    <div class="tt-grid" id="ttGrid">
      ${items.map((it, idx) => {
        const pm = TT_PLAT_META[it.platform] || TT_PLAT_META['综合'];
        const isEnd = it.status === '已结束';
        const stCls = isEnd ? 'badge' : (it.status === '长期有效' ? 'dtag free' : 'dtag limit');
        const allTags = (it.tags || []).join(' ');
        return `<article class="tt-card spot ${isEnd ? 'ended' : ''}">
          <div>
            <div class="row" style="margin-bottom:8px;gap:6px;flex-wrap:wrap">
              <div class="row" style="gap:6px">
                <span class="tt-plat" style="background:${pm.bg}">${pm.ico} ${esc(it.platform)}</span>
                <span class="${stCls}">${esc(it.status)}</span>
              </div>
              ${it.updated ? `<span class="small muted">${esc(it.updated)}</span>` : ''}
            </div>
            <div style="margin-bottom:8px">
              <a href="${esc(it.url)}" target="_blank" rel="noopener" style="font-size:15.5px;font-weight:750;color:var(--ink);text-decoration:none">${esc(it.title)} ↗</a>
            </div>
            ${it.desc ? `<p class="tt-desc" style="margin-bottom:10px">${esc(it.desc)}</p>` : ''}
            ${(it.tags || []).length ? `<div class="tt-tags">${it.tags.map(t => `<span class="tt-tag ${basketSet.has(t) ? 'picked' : ''}" data-tttag="${esc(t)}" title="点击加入/移出组合篮并复制">${basketSet.has(t) ? '✓ ' : ''}${esc(t)}</span>`).join('')}</div>` : ''}
          </div>
          <div class="row" style="padding-top:10px;border-top:1px solid var(--border);gap:6px;flex-wrap:wrap">
            ${allTags ? `<button class="btn sm" data-copy="${esc(allTags)}">📋 复制全部 (${it.tags.length})</button>` : '<span class="small muted">暂无固定标签</span>'}
            <button class="btn sm primary" data-ttwrite="${idx}">⚡ 带标签写爆款</button>
          </div>
        </article>`;
      }).join('') || '<div class="empty" style="grid-column:1/-1">暂无流量标签数据，点右上角「🔄 同步最新流量标签」实时拉取</div>'}
    </div>

    ${S._ttBasket.length ? `<div class="float-basket">
      <div class="float-basket-chips">
        <b class="small" style="align-self:center">🛒 已选流量标签 (${S._ttBasket.length})：</b>
        ${S._ttBasket.map(t => `<span class="tt-tag picked" data-tttag="${esc(t)}">${esc(t)} ×</span>`).join('')}
      </div>
      <div class="row" style="gap:6px">
        <button class="btn sm ghost" id="ttClr">清空</button>
        <button class="btn sm" data-copy="${esc(S._ttBasket.join(' '))}">📋 一键复制全部</button>
        <button class="btn sm primary" id="ttBasketGo">⚡ 用已选标签写爆款</button>
      </div>
    </div>` : ''}
  </div>`;

  $$('#ttPlats [data-tp]').forEach(el => el.onclick = () => { S._ttPlat = el.dataset.tp; renderTrafficTags(); });
  $$('#ttSt [data-ts]').forEach(el => el.onclick = () => { S._ttStatus = el.dataset.ts; renderTrafficTags(); });
  let tm; $('#ttQ').oninput = e => { clearTimeout(tm); tm = setTimeout(() => { S._ttQ = e.target.value; renderTrafficTags(); }, 240); };
  $('#ttSync').onclick = async () => {
    const b = $('#ttSync'); b.disabled = true; b.textContent = '🔄 同步中…';
    try { const r = await api('/api/traffic_tags/sync', {method: 'POST'}); toast(r.msg, 4000); renderTrafficTags(); }
    catch (e) { toast(e.message); b.disabled = false; b.textContent = '🔄 同步最新流量标签'; }
  };
  const toggleTag = t => {
    if (S._ttBasket.includes(t)) S._ttBasket = S._ttBasket.filter(x => x !== t);
    else { S._ttBasket.push(t); copy(t); }
    renderTrafficTags();
  };
  $$('[data-tttag]').forEach(el => el.onclick = () => toggleTag(el.dataset.tttag));
  if ($('#ttClr')) $('#ttClr').onclick = () => { S._ttBasket = []; renderTrafficTags(); };
  if ($('#ttBasketGo')) $('#ttBasketGo').onclick = async () => {
    const b = $('#ttBasketGo'); b.disabled = true; b.textContent = '生成中…';
    try {
      const topic = `围绕以下官方流量扶持标签创作一篇高互动爆款内容：${S._ttBasket.join(' ')}`;
      const r = await api('/api/publish_pack', {method: 'POST', body: {topic}});
      toast('已生成带组合流量标签的全平台发布包！');
      S.art = {mode: 'edit', curId: r.article.id, plat: 'xhs', monthOffset: 0};
      goView('drafts');
    } catch (err) { toast(err.message); b.disabled = false; b.textContent = '⚡ 用已选标签写爆款'; }
  };
  $('#ttGrid').onclick = async e => {
    const wr = e.target.closest('[data-ttwrite]');
    if (!wr) return;
    const it = items[+wr.dataset.ttwrite]; if (!it) return;
    wr.disabled = true; wr.textContent = '生成中…';
    try {
      const tagsStr = (it.tags || []).join(' ');
      const topic = `参与${it.platform}官方活动「${it.title}」的爆款内容（活动要求：${it.desc || '无'}；必须带上官方流量标签：${tagsStr}）`;
      const r = await api('/api/publish_pack', {method: 'POST', body: {topic}});
      toast('已生成带官方流量标签的全平台发布包！');
      S.art = {mode: 'edit', curId: r.article.id, plat: it.platform === '抖音' ? 'douyin' : 'xhs', monthOffset: 0};
      goView('drafts');
    } catch (err) { toast(err.message); wr.disabled = false; wr.textContent = '⚡ 带标签写爆款'; }
  };
}

/* ---------------- 💬 微信数据分析大屏 (H1088880/wechat-data-dashboard) ---------------- */
async function renderWechatDash() {
  const st = await api('/api/wechat_dash/status');
  const mode = S._wdMode || 'index';
  const iframeUrl = mode === 'bigscreen' ? st.bigscreen_url : st.index_url;

  $('#main').innerHTML = `<div class="page">
    <div class="st-banner">
      <div class="st-ban-left">
        <div class="st-ban-title">
          <h1>💬 微信数据分析大屏</h1>
          <p>集成开源项目 H1088880/wechat-data-dashboard · 只读、纯离线分析本机微信聊天记录、年度词云、关系热力图与活跃时段。</p>
        </div>
      </div>
      <div class="row" style="gap:8px;flex-wrap:wrap">
        ${st.running ? `
          <div class="seg" id="wdModeSeg">
            <span class="${mode === 'index' ? 'active' : ''}" data-wm="index">🔑 解密与数据入口</span>
            <span class="${mode === 'bigscreen' ? 'active' : ''}" data-wm="bigscreen">📺 全屏数据大屏</span>
          </div>
          <button class="btn sm" id="wdDemo" title="尚未解密本机微信时，一键加载模拟数据先看大屏效果">🧪 加载示例数据</button>
          <a class="btn sm" href="${esc(iframeUrl)}" target="_blank" rel="noopener">新窗口 ↗</a>
          <button class="btn sm ghost" id="wdStop">⏹ 停止</button>
        ` : `<button class="btn primary" id="wdStart">🚀 一键启动微信数据分析大屏</button>`}
      </div>
    </div>

    ${st.running ? `
      <div class="panel" style="padding:0;overflow:hidden;border-radius:14px">
        <iframe src="${esc(iframeUrl)}" style="width:100%;height:calc(100vh - 210px);min-height:620px;border:0;display:block;background:#0b0f17"></iframe>
      </div>
    ` : `
      <div class="panel" style="padding:28px;text-align:center;max-width:680px;margin:24px auto">
        <div style="font-size:40px;margin-bottom:10px">💬</div>
        <h2 style="margin:0 0 8px;font-size:18px">本地微信数据分析大屏（已内置就绪）</h2>
        <p class="muted" style="line-height:1.7;margin:0 0 18px">
          所有依赖（<code>pycryptodome / zstandard / jieba</code>）已自动装好。<br>
          点击下方按钮启动本地 <code>7890</code> 端口服务，即可在页面内直接完成一键探测、只读解密与年度可视化大屏展示（数据 100% 留在本机，绝不上传）。
        </p>
        <div class="row" style="justify-content:center;gap:10px">
          <button class="btn primary" id="wdStart2">🚀 一键启动微信数据分析大屏 (Port 7890)</button>
          <a class="btn ghost" href="https://github.com/H1088880/wechat-data-dashboard" target="_blank" rel="noopener">GitHub 项目说明 ↗</a>
        </div>
      </div>
    `}
  </div>`;

  const doStart = async (btn) => {
    btn.disabled = true; btn.textContent = '🚀 启动中（约 2 秒）…';
    try {
      const r = await api('/api/wechat_dash/start', {method: 'POST'});
      toast(r.msg || '已启动');
      renderWechatDash();
    } catch (e) { toast(e.message); btn.disabled = false; btn.textContent = '🚀 一键启动微信数据分析大屏'; }
  };
  if ($('#wdStart')) $('#wdStart').onclick = () => doStart($('#wdStart'));
  if ($('#wdStart2')) $('#wdStart2').onclick = () => doStart($('#wdStart2'));
  if ($('#wdDemo')) $('#wdDemo').onclick = async () => {
    const b = $('#wdDemo'); b.disabled = true; b.textContent = '🧪 生成示例库中…';
    try {
      const r = await api('/api/wechat_dash/demo', {method: 'POST'});
      toast(r.msg || '示例数据已就绪');
      S._wdMode = 'bigscreen';
      renderWechatDash();
    } catch (e) { toast(e.message); b.disabled = false; b.textContent = '🧪 加载示例数据'; }
  };
  if ($('#wdStop')) $('#wdStop').onclick = async () => {
    await api('/api/wechat_dash/stop', {method: 'POST'});
    toast('已停止微信数据分析大屏服务');
    renderWechatDash();
  };
  $$('#wdModeSeg [data-wm]').forEach(el => el.onclick = () => { S._wdMode = el.dataset.wm; renderWechatDash(); });
}

/* ---------------- ✈️ TG 频道与机器人专栏 (TGbox 实时同步) ---------------- */
async function renderTgbox() {
  const kf = S._tgKind || '';
  const q = S._tgQ || '';
  const limit = S._tgLimit || 36;
  const data = await api('/api/tgbox?' + new URLSearchParams({kind: kf, q}));
  const items = data.items || [];
  const shown = items.slice(0, limit);
  const kc = data.kind_counts || {'频道': 0, '群组': 0, '机器人': 0};
  const colors = ['#2563eb', '#0891b2', '#7c3aed', '#059669', '#d97706', '#db2777'];
  const kindBadge = k => k === '频道' ? '📢 频道' : k === '群组' ? '👥 群组' : '🤖 机器人';

  $('#main').innerHTML = `<div class="page">
    <div class="st-banner">
      <div class="st-ban-left">
        <div class="st-ban-title">
          <h1>✈️ TG 频道与机器人专栏 (${data.total})</h1>
          <p>聚合 TGbox 热门 Telegram 频道、高质量交流群组与实用机器人 · 支持关键词搜索、一键复制 @用户名 与直达 Telegram。</p>
        </div>
      </div>
      <div class="row" style="gap:8px;flex-wrap:wrap">
        <a class="btn ghost" href="https://tgbox.cc/" target="_blank" rel="noopener">访问 TGbox 原站 ↗</a>
        <button class="btn primary" id="tgSync">🔄 同步最新 TG 榜单</button>
      </div>
    </div>

    <div class="st-tag-row" id="tgKinds">
      <div class="st-tag ${!kf ? 'active' : ''}" data-tk="">全部资源 <span>${data.total}</span></div>
      <div class="st-tag ${kf === '频道' ? 'active' : ''}" data-tk="频道">📢 热门频道 <span>${kc['频道'] || 0}</span></div>
      <div class="st-tag ${kf === '群组' ? 'active' : ''}" data-tk="群组">👥 热门群组 <span>${kc['群组'] || 0}</span></div>
      <div class="st-tag ${kf === '机器人' ? 'active' : ''}" data-tk="机器人">🤖 实用机器人 <span>${kc['机器人'] || 0}</span></div>
    </div>

    <div class="st-filter-bar">
      <input type="text" id="tgQ" value="${esc(q)}" placeholder="搜索频道名称、@用户名、功能或关键词…">
      <span class="spacer"></span>
      ${data.synced_at ? `<span class="small muted">上次同步 ${ago(data.synced_at)} · 命中 ${items.length} 条</span>` : ''}
    </div>

    <div class="bm-grid" id="tgGrid">
      ${shown.map((it, idx) => {
        const bg = colors[idx % colors.length];
        return `<article class="bm-card spot">
          <div>
            <div class="bm-head">
              <div class="sk-ava" style="background:${bg};border-radius:999px">
                ${it.avatar ? `<img loading="lazy" src="${esc(img(it.avatar))}" alt="" onerror="this.remove()">` : ''}
                <span>${esc((it.title || it.handle || 'T').slice(0, 1))}</span>
              </div>
              <div style="flex:1;min-width:0">
                <div class="row" style="gap:6px;margin-bottom:3px">
                  <b style="font-size:14.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(it.title)}</b>
                  <span class="badge">${kindBadge(it.kind)}</span>
                </div>
                <div class="row small muted" style="justify-content:flex-start;gap:8px">
                  <span class="mono" style="cursor:pointer" data-copy="@${esc(it.handle)}" title="点击复制 @${esc(it.handle)}">@${esc(it.handle)}</span>
                  ${it.members ? `<span>👥 ${esc(it.members)}</span>` : ''}
                </div>
              </div>
            </div>
            ${it.desc ? `<p class="bm-desc" style="margin-top:10px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden">${esc(it.desc)}</p>` : ''}
          </div>
          <div class="row" style="padding-top:10px;border-top:1px solid var(--border);gap:6px">
            <div class="row" style="gap:4px">
              <button class="btn sm ghost" data-copy="@${esc(it.handle)}">复制 @</button>
              <a class="btn sm ghost" href="${esc(it.detail_url)}" target="_blank" rel="noopener">详情 ↗</a>
            </div>
            <a class="btn sm primary" href="${esc(it.tg_url)}" target="_blank" rel="noopener">✈️ 打开 Telegram ↗</a>
          </div>
        </article>`;
      }).join('') || '<div class="empty" style="grid-column:1/-1">暂无 TG 频道数据，点右上角「🔄 同步最新 TG 榜单」立即拉取</div>'}
    </div>
    ${items.length > limit ? `<div style="text-align:center;margin-top:18px"><button class="btn primary" id="tgMore">加载更多（还有 ${items.length - limit} 条）</button></div>` : ''}
  </div>`;

  $$('#tgKinds [data-tk]').forEach(el => el.onclick = () => { S._tgKind = el.dataset.tk; S._tgLimit = 36; renderTgbox(); });
  let tm; $('#tgQ').oninput = e => { clearTimeout(tm); tm = setTimeout(() => { S._tgQ = e.target.value; S._tgLimit = 36; renderTgbox(); }, 220); };
  if ($('#tgMore')) $('#tgMore').onclick = () => { S._tgLimit = limit + 36; renderTgbox(); };
  $('#tgSync').onclick = async () => {
    const b = $('#tgSync'); b.disabled = true; b.textContent = '🔄 同步中…';
    try { const r = await api('/api/tgbox/sync', {method: 'POST'}); toast(r.msg, 4000); renderTgbox(); }
    catch (e) { toast(e.message); b.disabled = false; b.textContent = '🔄 同步最新 TG 榜单'; }
  };
}

/* ---------------- 🎬 视频分镜动效专栏 (Video ShotCraft · 124 卡 / 150 动效预览) ---------------- */
const SC_CAT_ZH = {
  typography: '🔤 字体动效',
  'ui-entrance': '📱 UI 入场',
  effects: '✨ 视觉特效',
  transition: '🔀 丝滑转场',
  interaction: '👆 交互演示',
  opening: '🚀 吸睛开场',
  camera: '🎥 镜头运镜',
  rhythm: '🥁 节奏剪辑',
  outro: '🏁 结尾落版',
  data: '📊 数据动效',
};
async function renderShotcraft() {
  if (!S._scData) S._scData = await api('/api/shotcraft');
  const D = S._scData || {stats: {}, cards: []};
  const allCards = D.cards || [];
  const cf = S._scCat || '';
  const q = S._scQ || '';
  const limit = S._scLimit || 24;
  if (!S._scStyleIdx) S._scStyleIdx = {};
  const catCounts = {};
  allCards.forEach(c => { catCounts[c.category] = (catCounts[c.category] || 0) + 1; });
  const ql = q.trim().toLowerCase();
  const filtered = allCards.filter(c => {
    if (cf && c.category !== cf) return false;
    if (ql) {
      const hay = `${c.name} ${c.summary || ''} ${c.use || ''} ${c.intention || ''} ${SC_CAT_ZH[c.category] || ''}`.toLowerCase();
      if (!hay.includes(ql)) return false;
    }
    return true;
  });
  const baseMedia = 'https://vincentwei1021.github.io/video-shotcraft/';
  const mediaUrl = (u) => !u ? '' : (u.startsWith('http') ? u : baseMedia + u.replace(/^\.\//, ''));
  const shown = filtered.slice(0, limit);

  $('#main').innerHTML = `<div class="page">
    <div class="st-banner">
      <div class="st-ban-left">
        <div class="st-ban-title">
          <h1>🎬 视频分镜动效专栏 (${allCards.length} 配方卡 · ${(D.stats || {}).previewCount || 150} 动效预览)</h1>
          <p>复刻 Video ShotCraft（Remotion / AI 宣传片分镜库）· 悬停即看真实动效预览，一键复制分镜配方指令或生成视频脚本。</p>
        </div>
      </div>
      <div class="row" style="gap:8px;flex-wrap:wrap">
        <a class="btn ghost" href="https://vincentwei1021.github.io/video-shotcraft/" target="_blank" rel="noopener">原站 ↗</a>
        <button class="btn primary" id="scSync">🔄 同步最新分镜库</button>
      </div>
    </div>

    <div class="st-tag-row" id="scCats">
      <div class="st-tag ${!cf ? 'active' : ''}" data-scc="">全部分镜 <span>${allCards.length}</span></div>
      ${Object.entries(SC_CAT_ZH).map(([k, label]) =>
        catCounts[k] ? `<div class="st-tag ${cf === k ? 'active' : ''}" data-scc="${k}">${label} <span>${catCounts[k]}</span></div>` : ''
      ).join('')}
    </div>

    <div class="st-filter-bar">
      <input type="text" id="scQ" value="${esc(q)}" placeholder="搜索动效名称、场景（开场/转场/3D文字/数据增长/产品展示）…">
      <span class="spacer"></span>
      <span class="small muted">命中 ${filtered.length} 张 · 鼠标悬停卡片播放动效，点击查看完整导演意图</span>
    </div>

    <div class="sc-grid" id="scGrid">
      ${shown.map((c, idx) => {
        const styles = c.styles || [];
        const sIdx = S._scStyleIdx[c.name] || 0;
        const curSt = styles[sIdx] || styles[0] || {};
        const mUrl = mediaUrl((curSt.media || {}).url || '');
        const desc = curSt.description || c.summary || '';
        const copyPrompt = `【视频分镜配方：${c.name}】\n分类：${SC_CAT_ZH[c.category] || c.category}\n时长：${c.duration || ''}\n节奏：${c.energy || ''}\n画面描述：${desc}\n适用场景：${c.use || ''}\n导演意图：${c.intention || ''}`;
        return `<article class="sc-card" data-scname="${esc(c.name)}" data-scidx="${idx}">
          <div class="sc-media" data-scdetail="${idx}" data-vsrc="${esc(mUrl)}">
            ${mUrl ? `<video muted loop playsinline preload="none"></video>` : ''}
            <span class="sc-badge-tl">${esc(SC_CAT_ZH[c.category] || c.category)}</span>
            ${c.duration ? `<span class="sc-badge-tr">▶ 悬停预览 · ${esc(c.duration.split('（')[0])}</span>` : '<span class="sc-badge-tr">▶ 悬停预览</span>'}
          </div>
          <div class="sc-body">
            <div>
              <div class="row" style="margin-bottom:5px;gap:6px">
                <b style="font-size:14px;font-family:var(--mono);overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(c.name)}</b>
                ${styles.length > 1 ? `<span class="badge">${styles.length} 式</span>` : ''}
              </div>
              ${styles.length > 1 ? `<div class="sc-styles" style="margin-bottom:6px">${styles.map((st, si) => `<span class="sc-st-pill ${si === sIdx ? 'on' : ''}" data-scst="${esc(c.name)}::${si}">${esc(st.label || ('式 ' + (si + 1)))}</span>`).join('')}</div>` : ''}
              <p class="sc-desc">${esc(desc)}</p>
              ${c.use ? `<div class="small muted" style="margin-top:6px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(c.use)}">🎯 ${esc(c.use)}</div>` : ''}
            </div>
            <div class="row" style="padding-top:9px;border-top:1px solid var(--border);gap:6px;flex-wrap:wrap">
              <button class="btn sm" data-copy="${esc(copyPrompt)}">📋 复制分镜</button>
              <button class="btn sm ghost" data-scdetail="${idx}">📖 导演意图</button>
              <button class="btn sm primary" data-scscript="${idx}">⚡ 写视频脚本</button>
            </div>
          </div>
        </article>`;
      }).join('')}
    </div>
    ${filtered.length > limit ? `<div style="text-align:center;margin-top:18px"><button class="btn primary" id="scMore">加载更多（还有 ${filtered.length - limit} 张）</button></div>` : ''}
  </div>`;

  // 悬停时才按需加载并播放 MP4，彻底避免 24 路视频同时抢占带宽和解码器
  $$('#scGrid .sc-media').forEach(el => {
    const v = el.querySelector('video');
    const src = el.dataset.vsrc;
    if (!v || !src) return;
    el.onmouseenter = () => {
      if (!v.getAttribute('src')) v.setAttribute('src', src);
      v.play().catch(() => {});
    };
    el.onmouseleave = () => { v.pause(); };
  });
  $$('#scCats [data-scc]').forEach(el => el.onclick = () => { S._scCat = el.dataset.scc; S._scLimit = 24; renderShotcraft(); });
  let tm; $('#scQ').oninput = e => { clearTimeout(tm); tm = setTimeout(() => { S._scQ = e.target.value; S._scLimit = 24; renderShotcraft(); }, 220); };
  if ($('#scMore')) $('#scMore').onclick = () => { S._scLimit = limit + 24; renderShotcraft(); };
  $('#scSync').onclick = async () => {
    const b = $('#scSync'); b.disabled = true; b.textContent = '🔄 同步中…';
    try { const r = await api('/api/shotcraft/sync', {method: 'POST'}); S._scData = null; toast(r.msg, 4000); renderShotcraft(); }
    catch (e) { toast(e.message); b.disabled = false; b.textContent = '🔄 同步最新分镜库'; }
  };
  $('#scGrid').onclick = async e => {
    const stBtn = e.target.closest('[data-scst]');
    if (stBtn) {
      const [name, si] = stBtn.dataset.scst.split('::');
      S._scStyleIdx[name] = +si;
      return renderShotcraft();
    }
    const det = e.target.closest('[data-scdetail]');
    if (det) {
      const c = shown[+det.dataset.scdetail]; if (!c) return;
      const sIdx = S._scStyleIdx[c.name] || 0;
      const curSt = (c.styles || [])[sIdx] || (c.styles || [])[0] || {};
      const mUrl = mediaUrl((curSt.media || {}).url || '');
      const copyPrompt = `【视频分镜配方：${c.name}】\n画面描述：${curSt.description || c.summary || ''}\n适用场景：${c.use || ''}\n时长：${c.duration || ''}\n节奏：${c.energy || ''}\n导演意图：${c.intention || ''}`;
      openModal(`
        <div style="display:flex;flex-direction:column;gap:12px">
          <div class="row">
            <h3 style="margin:0;font-family:var(--mono)">${esc(c.name)}</h3>
            <span class="badge">${esc(SC_CAT_ZH[c.category] || c.category)}</span>
          </div>
          ${mUrl ? `<video src="${esc(mUrl)}" autoplay loop muted playsinline controls style="width:100%;border-radius:12px;background:#0b0f17;max-height:360px"></video>` : ''}
          <div class="small muted">⏱ 时长：${esc(c.duration || '-')} &nbsp;|&nbsp; ⚡ 能量节奏：${esc(c.energy || '-')}</div>
          <div style="font-size:13.5px;line-height:1.65"><b>画面描述：</b>${esc(curSt.description || c.summary || '')}</div>
          ${c.use ? `<div style="font-size:13px;line-height:1.6"><b>🎯 适用场景：</b>${esc(c.use)}</div>` : ''}
          ${c.intention ? `<div style="font-size:13px;line-height:1.6;padding:10px 12px;border-radius:10px;background:var(--bg-soft);border:1px solid var(--border)"><b>🎬 导演意图：</b>${esc(c.intention)}</div>` : ''}
          <div class="row" style="justify-content:flex-end;gap:8px">
            <button class="btn" data-copy="${esc(copyPrompt)}">📋 复制完整分镜指令</button>
            <button class="btn primary" onclick="closeModal()">关闭</button>
          </div>
        </div>
      `);
      return;
    }
    const wr = e.target.closest('[data-scscript]');
    if (wr) {
      const c = shown[+wr.dataset.scscript]; if (!c) return;
      wr.disabled = true; wr.textContent = '生成中…';
      try {
        const topic = `套用电影级分镜动效「${c.name}」（${c.summary || ''}，适用：${c.use || ''}，时长：${c.duration || ''}）创作一条高完播产品宣传/知识短视频脚本`;
        const r = await api('/api/publish_pack', {method: 'POST', body: {input: topic}});
        toast('已生成配套短视频分镜脚本！');
        S.art = {mode: 'edit', curId: r.article.id, plat: 'douyin', monthOffset: 0};
        goView('drafts');
      } catch (err) { toast(err.message); wr.disabled = false; wr.textContent = '⚡ 写视频脚本'; }
    }
  };
}

/* ---------------- 🎬 Muse 视频与提示词专栏（页内播放 + 持续抓取更新 + X 链接直收） ---------------- */
async function renderMuse() {
  const grp = S._museGrp || '';
  const cat = S._museCat || '';
  const q = S._museQ || '';
  const sort = S._museSort || 'default';
  const limit = S._museLimit || 36;
  const data = await api('/api/muse?' + new URLSearchParams({group: grp, category: cat, q, sort}));
  const allItems = data.items || [];
  const items = allItems.slice(0, limit);
  const cnt = data.counts || {all: 0, recent: 0, history: 0, synced: 0, starred: 0, with_video: 0};
  const cats = data.categories || [];

  $('#main').innerHTML = `<div class="page">
    <div class="st-banner">
      <div class="st-ban-left">
        <div class="st-ban-title">
          <h1>🎬 Muse 视频与提示词专栏 (${data.total})</h1>
          <p>聚合高赞 Muse 影像灵感 + apimodels 205+ 条真实视频提示词，支持页内直接播放 MP4、13 大题材筛选、AI 换主体改写与持续抓取更新。</p>
        </div>
      </div>
      <div class="row" style="gap:8px;flex-wrap:wrap">
        <button class="btn" id="msImport">＋ 粘贴 X 链接收录</button>
        <button class="btn primary" id="msSync">🔄 抓取最新 Muse 案例</button>
      </div>
    </div>

    <div class="st-tag-row" id="msGrps">
      <div class="st-tag ${!grp ? 'active' : ''}" data-mg="">全部案例 <span>${cnt.all}</span></div>
      <div class="st-tag ${grp === 'video' ? 'active' : ''}" data-mg="video">🎬 带成片视频 <span>${cnt.with_video || 0}</span></div>
      <div class="st-tag ${grp === 'recent' ? 'active' : ''}" data-mg="recent">🔥 近期精选 <span>${cnt.recent}</span></div>
      <div class="st-tag ${grp === 'history' ? 'active' : ''}" data-mg="history">🏛️ 经典归档 <span>${cnt.history}</span></div>
      <div class="st-tag ${grp === 'synced' ? 'active' : ''}" data-mg="synced">✨ 同步词库 <span>${cnt.synced}</span></div>
      <div class="st-tag ${grp === 'starred' ? 'active' : ''}" data-mg="starred">⭐ 已收藏 <span>${cnt.starred}</span></div>
    </div>

    ${cats.length ? `<div class="st-tag-row" id="msCats" style="margin-top:-4px">
      <div class="st-tag ${!cat ? 'active' : ''}" data-mc="">全部题材</div>
      ${cats.map(c => `<div class="st-tag ${cat === c.name ? 'active' : ''}" data-mc="${esc(c.name)}">${esc(c.name)} <span>${c.count}</span></div>`).join('')}
    </div>` : ''}

    <div class="st-filter-bar">
      <input type="text" id="msQ" value="${esc(q)}" placeholder="搜索标题、作者、题材（男友POV/卡点/古风/舞蹈/自拍）或提示词原文…">
      <span class="spacer"></span>
      <div class="st-sorts" id="msSorts">
        <span class="st-sort ${sort === 'default' ? 'active' : ''}" data-ms="default">默认排序</span>
        <span class="st-sort ${sort === 'date' ? 'active' : ''}" data-ms="date">最新发布 ↓</span>
        <span class="st-sort ${sort === 'likes' ? 'active' : ''}" data-ms="likes">点赞最高 ↓</span>
      </div>
    </div>

    <div class="muse-grid" id="msGrid">
      ${items.map((it, idx) => {
        const clip = (it.clips || [])[0] || {};
        const poster = clip.poster || it.poster || '';
        const mp4 = ((clip.formats || [])[0] || {}).url || '';
        const dur = clip.duration ? `${Number(clip.duration).toFixed(1)}s` : '';
        const prompts = it.prompts || [];
        const fullPrompt = prompts.map(pr => pr.text || '').filter(Boolean).join('\n\n') || it.summary || '';
        return `<article class="muse-card" data-mid="${esc(it.id)}" data-midx="${idx}">
          <div class="muse-stage" data-mplay="${esc(mp4)}" data-mposter="${esc(poster)}">
            ${poster ? `<img loading="lazy" src="${esc(img(poster))}" alt="${esc(it.title)}">` : ''}
            <span class="sc-badge-tl">${esc(it.kind || 'Muse 案例')}</span>
            ${dur ? `<span class="sc-badge-tr">${esc(dur)}</span>` : ''}
            ${mp4 ? `<div class="muse-play-btn" title="点击页内播放">▶</div>` : ''}
          </div>
          <div class="muse-body">
            <div>
              <div class="row" style="gap:6px;margin-bottom:5px">
                <b style="font-size:15.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(it.title)}</b>
                <button class="btn sm ghost" data-mstar="${esc(it.id)}" title="收藏">${it.starred ? '★' : '☆'}</button>
              </div>
              <div class="row small muted" style="justify-content:flex-start;gap:10px;margin-bottom:8px;flex-wrap:wrap">
                <span class="mono">${esc(it.author || '')}</span>
                ${it.date ? `<span>${esc(it.date)}</span>` : ''}
                ${it.likes ? `<span>♥ ${fnum(it.likes)}</span>` : ''}
                ${it.bookmarks ? `<span>🔖 ${fnum(it.bookmarks)}</span>` : ''}
              </div>
              ${it.summary ? `<div class="small ink2" style="margin-bottom:8px;line-height:1.5">${esc(it.summary)}</div>` : ''}
              ${fullPrompt ? `<div class="muse-prompt-pre" data-mdet="${idx}" title="点击查看完整提示词与换主体改写">${esc(fullPrompt)}</div>` : ''}
            </div>
            <div class="row" style="padding-top:9px;border-top:1px solid var(--border);gap:6px;flex-wrap:wrap">
              <div class="row" style="gap:5px">
                <button class="btn sm" data-copy="${esc(fullPrompt)}">📋 复制词</button>
                <button class="btn sm ghost" data-mdet="${idx}">✨ 详情/改写</button>
              </div>
              <div class="row" style="gap:5px">
                ${it.url ? `<a class="btn sm ghost" href="${esc(it.url)}" target="_blank" rel="noopener">原帖 ↗</a>` : ''}
                <button class="btn sm primary" data-mwrite="${idx}">⚡ 写爆款</button>
              </div>
            </div>
          </div>
        </article>`;
      }).join('') || '<div class="empty" style="grid-column:1/-1">暂无匹配的 Muse 案例，点右上角「🔄 抓取最新 Muse 案例」拉取</div>'}
    </div>
    ${allItems.length > limit ? `<div style="text-align:center;margin-top:18px"><button class="btn primary" id="msMore">加载更多（还有 ${allItems.length - limit} 条）</button></div>` : ''}
  </div>`;

  $$('#msGrps [data-mg]').forEach(el => el.onclick = () => { S._museGrp = el.dataset.mg; S._museLimit = 36; renderMuse(); });
  $$('#msCats [data-mc]').forEach(el => el.onclick = () => { S._museCat = el.dataset.mc; S._museLimit = 36; renderMuse(); });
  $$('#msSorts [data-ms]').forEach(el => el.onclick = () => { S._museSort = el.dataset.ms; renderMuse(); });
  let tm; $('#msQ').oninput = e => { clearTimeout(tm); tm = setTimeout(() => { S._museQ = e.target.value; S._museLimit = 36; renderMuse(); }, 220); };
  if ($('#msMore')) $('#msMore').onclick = () => { S._museLimit = limit + 36; renderMuse(); };
  $('#msSync').onclick = async () => {
    const b = $('#msSync'); b.disabled = true; b.textContent = '🔄 抓取中…';
    try { const r = await api('/api/muse/sync', {method: 'POST'}); toast(r.msg, 4500); renderMuse(); }
    catch (e) { toast(e.message); b.disabled = false; b.textContent = '🔄 抓取最新 Muse 案例'; }
  };
  $('#msImport').onclick = () => {
    openModal(`
      <h3 style="margin:0 0 10px">🎬 粘贴 X 推文链接收录进 Muse 专栏</h3>
      <p class="small muted" style="margin:0 0 12px">自动提取视频 MP4 直链、封面图、点赞数与提示词原文并永久保存。</p>
      <div style="display:flex;flex-direction:column;gap:10px">
        <input type="text" id="msUrlIn" placeholder="https://x.com/用户名/status/1234567890">
        <div class="row" style="justify-content:flex-end;gap:8px">
          <button class="btn" onclick="closeModal()">取消</button>
          <button class="btn primary" id="msUrlGo">解析并收录</button>
        </div>
      </div>
    `);
    $('#msUrlGo').onclick = async () => {
      const u = $('#msUrlIn').value.trim(); if (!u) return toast('请粘贴链接');
      const b = $('#msUrlGo'); b.disabled = true; b.textContent = '解析中…';
      try {
        await api('/api/muse/import', {method: 'POST', body: {url: u}});
        closeModal(); toast('已成功收录进 Muse 专栏！'); renderMuse();
      } catch (e) { toast(e.message); b.disabled = false; b.textContent = '解析并收录'; }
    };
  };
  $('#msGrid').onclick = async e => {
    const playEl = e.target.closest('[data-mplay]');
    if (playEl && playEl.dataset.mplay && !playEl.querySelector('video')) {
      const mp4 = playEl.dataset.mplay;
      const poster = playEl.dataset.mposter;
      playEl.innerHTML = `<video src="${esc(mp4)}" ${poster ? `poster="${esc(img(poster))}"` : ''} controls autoplay loop playsinline></video>`;
      return;
    }
    const stBtn = e.target.closest('[data-mstar]');
    if (stBtn) { await api(`/api/muse/${encodeURIComponent(stBtn.dataset.mstar)}/star`, {method: 'POST'}); return renderMuse(); }
    const detBtn = e.target.closest('[data-mdet]');
    if (detBtn) {
      const it = items[+detBtn.dataset.mdet]; if (!it) return;
      const clip = (it.clips || [])[0] || {};
      const mp4 = ((clip.formats || [])[0] || {}).url || '';
      const fullPrompt = (it.prompts || []).map(pr => pr.text || '').filter(Boolean).join('\n\n') || it.summary || '';
      openModal(`
        <div style="display:flex;flex-direction:column;gap:12px">
          <div class="row">
            <h3 style="margin:0">${esc(it.title)}</h3>
            <span class="badge">${esc(it.author || '')} · ♥ ${fnum(it.likes || 0)}</span>
          </div>
          ${mp4 ? `<video src="${esc(mp4)}" controls autoplay loop playsinline style="width:100%;max-height:360px;border-radius:12px;background:#000"></video>` : ''}
          ${(it.notes || []).length ? `<div class="small muted">💡 ${(it.notes || []).map(esc).join(' · ')}</div>` : ''}
          <div>
            <div class="row" style="margin-bottom:6px"><b class="small">完整提示词原文</b><button class="btn sm" data-copy="${esc(fullPrompt)}">📋 复制全文</button></div>
            <div class="yoo-prompt-box" style="max-height:220px">${esc(fullPrompt)}</div>
          </div>
          <div class="pr-remix-box" style="margin-top:0">
            <div class="row" style="gap:6px">
              <input type="text" id="msRemixIn" placeholder="输入换主体/改场景要求（如：把人物换成宇航员在火星漫步）…" style="flex:1">
              <button class="btn sm primary" id="msRemixGo">✨ AI 换主体改写</button>
            </div>
            <div id="msRemixOut"></div>
          </div>
        </div>
      `);
      $('#msRemixGo').onclick = async () => {
        const inst = $('#msRemixIn').value.trim(); if (!inst) return toast('请输入改写要求');
        const b = $('#msRemixGo'); b.disabled = true; b.textContent = '改写中…';
        try {
          const r = await api('/api/prompts/remix', {method: 'POST', body: {prompt: fullPrompt, instruction: inst}});
          $('#msRemixOut').innerHTML = `<div style="margin-top:6px"><div class="row" style="margin-bottom:5px"><b class="small" style="color:var(--accent-ink)">✨ 改写后提示词</b><button class="btn sm" data-copy="${esc(r.output)}">📋 复制新词</button></div><div class="yoo-prompt-box" style="max-height:160px">${esc(r.output)}</div></div>`;
        } catch (err) { toast(err.message); }
        b.disabled = false; b.textContent = '✨ AI 换主体改写';
      };
      return;
    }
    const wrBtn = e.target.closest('[data-mwrite]');
    if (wrBtn) {
      const it = items[+wrBtn.dataset.mwrite]; if (!it) return;
      wrBtn.disabled = true; wrBtn.textContent = '生成中…';
      try {
        const fullPrompt = (it.prompts || []).map(pr => pr.text || '').filter(Boolean).join('\n') || it.summary || '';
        const topic = `拆解爆火 Muse 视频案例「${it.title}」（作者 ${it.author}，点赞 ${it.likes}，看点：${it.summary}；附提示词要点：${fullPrompt.slice(0, 600)}）`;
        const r = await api('/api/publish_pack', {method: 'POST', body: {topic}});
        toast('已生成 Muse 爆款拆解发布包并进入 8 步流水线！');
        S.art = {mode: 'edit', curId: r.article.id, plat: 'xhs', monthOffset: 0};
        goView('drafts');
      } catch (err) { toast(err.message); wrBtn.disabled = false; wrBtn.textContent = '⚡ 写爆款'; }
    }
  };
}

/* ---------------- 🔥 Popost 爆款复刻工坊（14 社媒链接复刻 + 199 套中文模板） ---------------- */
const POPOST_PLATS = ['Instagram', 'TikTok', 'YouTube', 'X', 'Threads', 'LinkedIn', 'Reddit', 'Lemon8', '小红书', '抖音', '微信', '微博', 'B站', '快手'];
const POPOST_PM = {
  tiktok: {l: '🎵 TikTok', bg: '#111827'},
  instagram: {l: '📸 Instagram', bg: '#db2777'},
  xiaohongshu: {l: '📕 小红书', bg: '#ef4444'},
};
async function renderPopost() {
  const pf = S._ppPlat || '';
  const q = S._ppQ || '';
  const limit = S._ppLimit || 36;
  const selTpl = S._ppSelTpl || '';
  const data = await api('/api/popost/templates?' + new URLSearchParams({platform: pf, q}));
  const allItems = data.items || [];
  const shown = allItems.slice(0, limit);
  const plats = data.platforms || [];

  $('#main').innerHTML = `<div class="page">
    <div class="st-banner">
      <div class="st-ban-left">
        <div class="st-ban-title">
          <h1>🔥 Popost 爆款复刻工坊 (${data.total} 套模板)</h1>
          <p>粘贴全球 14 平台爆款视频/图文链接一键复刻，已本地安装 <code>popost v4.6.28</code> CLI + Agent Skill 与全部中文模板蓝图。</p>
        </div>
      </div>
      <div class="row" style="gap:8px;flex-wrap:wrap">
        <span class="badge ok">${data.installed ? '✓ Popost CLI + Skill 已就绪' : '需安装 popost'}</span>
        <a class="btn ghost" href="https://popost.ai" target="_blank" rel="noopener">Popost 网页版 ↗</a>
        <a class="btn ghost" href="https://github.com/PopostAI/popost" target="_blank" rel="noopener">GitHub ↗</a>
      </div>
    </div>

    <!-- 14 平台粘贴链接复刻工作台 -->
    <div class="panel" style="margin-bottom:16px">
      <div class="row" style="margin-bottom:10px;flex-wrap:wrap;gap:6px">
        <b style="font-size:15px">⚡ 粘贴爆款链接 → 替换主题一键复刻</b>
        <div class="row" style="gap:5px;flex-wrap:wrap">
          ${POPOST_PLATS.map(p => `<span class="acc-cat-chip" style="font-size:11px;padding:1px 7px">${p}</span>`).join('')}
        </div>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr auto;gap:8px;align-items:center" class="pp-form">
        <input type="text" id="ppUrl" value="${esc(S._ppUrl || '')}" placeholder="粘贴任意社媒爆款视频/图文链接（INS / TikTok / 小红书 / 抖音 / X / B站…）">
        <input type="text" id="ppTopic" value="${esc(S._ppTopic || '')}" placeholder="要替换成的新主题/产品卖点（选填，如：我的独立 AI 工具）">
        <button class="btn primary" id="ppGo">⚡ 一键复刻出稿</button>
      </div>
      ${selTpl ? `<div class="row small" style="margin-top:8px;justify-content:flex-start;gap:8px">
        <span class="badge ok">已挂载模板：${esc(selTpl)}</span>
        <button class="btn sm ghost" id="ppClrTpl">取消挂载</button>
      </div>` : ''}
    </div>

    <!-- 199 套内置中文爆款模板库 -->
    <div class="st-tag-row" id="ppPlats">
      <div class="st-tag ${!pf ? 'active' : ''}" data-pp="">全部模板 <span>${data.total}</span></div>
      ${plats.map(p => {
        const pm = POPOST_PM[p.id] || {l: p.id};
        return `<div class="st-tag ${pf === p.id ? 'active' : ''}" data-pp="${esc(p.id)}">${pm.l} <span>${p.count}</span></div>`;
      }).join('')}
    </div>

    <div class="st-filter-bar">
      <input type="text" id="ppQ" value="${esc(q)}" placeholder="搜索模板名、场景（观点解读 / 对比评测 / 教程清单 / 产品种草 / 穿搭…）">
      <span class="spacer"></span>
      <span class="small muted">命中 ${allItems.length} 套模板 · 点击「套用复刻」自动挂入上方工作台</span>
    </div>

    <div class="tt-grid" id="ppGrid">
      ${shown.map(t => {
        const pm = POPOST_PM[t.platform] || {l: t.platform, bg: '#4f46e5'};
        const isSel = selTpl === t.id;
        return `<article class="tt-card spot ${isSel ? 'picked' : ''}" data-ppid="${esc(t.id)}">
          <div>
            <div class="row" style="margin-bottom:8px;gap:6px">
              <span class="tt-plat" style="background:${pm.bg}">${pm.l}</span>
              <span class="small muted mono" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:160px">${esc(t.id)}</span>
            </div>
            <b style="font-size:15px;display:block;margin-bottom:6px">${esc(t.name)}</b>
            ${t.summary ? `<p class="tt-desc" style="margin-bottom:8px;color:var(--ink2)">${esc(t.summary)}</p>` : ''}
            ${t.use_when ? `<div class="small muted" style="margin-bottom:8px">🎯 适用：${esc(t.use_when)}</div>` : ''}
            ${(t.goals || []).length ? `<div class="row" style="justify-content:flex-start;gap:5px;flex-wrap:wrap">${t.goals.map(g => `<span class="acc-cat-chip" style="font-size:11px;padding:1px 7px">#${esc(g)}</span>`).join('')}</div>` : ''}
          </div>
          <div class="row" style="padding-top:10px;border-top:1px solid var(--border);gap:6px">
            <button class="btn sm ghost" data-ppview="${esc(t.id)}">📖 看蓝图</button>
            <button class="btn sm ${isSel ? '' : 'primary'}" data-ppuse="${esc(t.id)}">${isSel ? '✓ 已挂载' : '⚡ 套用此模板'}</button>
          </div>
        </article>`;
      }).join('') || '<div class="empty" style="grid-column:1/-1">没有匹配的模板</div>'}
    </div>
    ${allItems.length > limit ? `<div style="text-align:center;margin-top:18px"><button class="btn primary" id="ppMore">加载更多（还有 ${allItems.length - limit} 套）</button></div>` : ''}
  </div>`;

  $$('#ppPlats [data-pp]').forEach(el => el.onclick = () => { S._ppPlat = el.dataset.pp; S._ppLimit = 36; renderPopost(); });
  let tm; $('#ppQ').oninput = e => { clearTimeout(tm); tm = setTimeout(() => { S._ppQ = e.target.value; S._ppLimit = 36; renderPopost(); }, 220); };
  if ($('#ppMore')) $('#ppMore').onclick = () => { S._ppLimit = limit + 36; renderPopost(); };
  if ($('#ppClrTpl')) $('#ppClrTpl').onclick = () => { S._ppSelTpl = ''; renderPopost(); };
  $('#ppGo').onclick = async () => {
    const url = $('#ppUrl').value.trim();
    const topic = $('#ppTopic').value.trim();
    S._ppUrl = url; S._ppTopic = topic;
    if (!url && !topic && !S._ppSelTpl) return toast('请先粘贴爆款链接、输入新主题或选择一个模板');
    const b = $('#ppGo'); b.disabled = true; b.textContent = '复刻生成中…';
    try {
      const r = await api('/api/popost/remake', {method: 'POST', body: {url, topic, template_id: S._ppSelTpl || ''}});
      toast('已生成 Popost 爆款复刻发布包，进入 8 步流水线！');
      S.art = {mode: 'edit', curId: r.article.id, plat: 'xhs', monthOffset: 0};
      goView('drafts');
    } catch (e) { toast(e.message); b.disabled = false; b.textContent = '⚡ 一键复刻出稿'; }
  };
  $('#ppGrid').onclick = async e => {
    const vw = e.target.closest('[data-ppview]');
    if (vw) {
      const tid = vw.dataset.ppview;
      openModal(`<div class="small muted">正在加载模板蓝图 ${esc(tid)}…</div>`);
      const d = await api(`/api/popost/templates/${encodeURIComponent(tid)}`);
      openModal(`
        <div class="row" style="margin-bottom:10px"><h3 style="margin:0">${esc(tid)}</h3><button class="btn sm" data-copy="${esc(d.content)}">📋 复制蓝图</button></div>
        <div class="yoo-prompt-box" style="max-height:420px">${esc(d.content)}</div>
        <div class="row" style="justify-content:flex-end;gap:8px;margin-top:12px">
          <button class="btn primary" id="ppModUse">⚡ 挂载此模板去复刻</button>
          <button class="btn" onclick="closeModal()">关闭</button>
        </div>
      `);
      $('#ppModUse').onclick = () => { S._ppSelTpl = tid; closeModal(); renderPopost(); window.scrollTo({top: 0, behavior: 'smooth'}); };
      return;
    }
    const use = e.target.closest('[data-ppuse]');
    if (use) {
      S._ppSelTpl = use.dataset.ppuse;
      toast(`已挂载模板 ${S._ppSelTpl}，上方输入主题或链接即可一键复刻！`);
      renderPopost();
      window.scrollTo({top: 0, behavior: 'smooth'});
    }
  };
}

if ($('#topEnginePill')) $('#topEnginePill').onclick = () => goView('settings');

/* ---------------- Router & Flagship Interactions ---------------- */
async function render() {
  $('#main').classList.remove('fullbleed');
  document.body.dataset.view = S.view;
  loadMeta().catch(() => {});
  $('#main').onclick = null;
  const v = S.view;
  try {
    if (v === 'super') return await renderSuperTopics();
    if (v === 'muse') return await renderMuse();
    if (v === 'popost') return await renderPopost();
    if (v === 'skills') return await renderSkills();
    if (v === 'traffictags') return await renderTrafficTags();
    if (v === 'tgbox') return await renderTgbox();
    if (v === 'shotcraft') return await renderShotcraft();
    if (v === 'wechatdash') return await renderWechatDash();
    if (v === 'bookmarks') return await renderBookmarks();
    if (v === 'starred') return await renderMyTopics();
    if (v === 'deconstruct') return await renderDeconstruct();
    if (v === 'today') return await renderToday();
    if (v === 'deals') return await renderDeals();
    if (v === 'inspiration') return await renderInspiration();
    if (v === 'burst') return await renderBurst();
    if (v === 'competitors') return await renderCompetitors();
    if (v === 'imgstudio') return await renderImgStudio();
    if (v === 'templates') return await renderTemplates();
    if (v === 'prompts') return await renderPrompts();
    if (v === 'assets') return await renderAssets();
    if (v === 'history') return await renderHistory();
    if (v === 'cards') return await renderCards();
    if (v === 'notify') return await renderNotify();
    if (v === 'analytics') return await renderAnalytics();
    if (v === 'warroom') return await renderWarroom();
    if (v === 'remix') return await renderRemix();
    if (v === 'humanize') return await renderHumanize();
    if (v === 'wechat') return await renderWechat();
    if (v === 'feed' || v === 'hunt') return await renderFeed(v);
    if (v === 'visual') return await renderVisual();
    if (v === 'products') return await renderProducts();
    if (v === 'review') return await renderReview();
    if (v === 'drafts') return await renderDrafts();
    if (v === 'accounts') return await renderAccounts();
    if (v === 'settings') return await renderSettings();
  } catch (e) {
    $('#main').innerHTML = `<div class="empty">加载失败：${esc(e.message)}</div>`;
  }
}

/* Spotlight Hover（仅 holo 深空主题启用并节流，彻底消除浅色/日常主题鼠标移动同步回流） */
let _spotRaf = 0;
document.addEventListener('pointermove', e => {
  if (document.documentElement.getAttribute('data-theme') !== 'holo' || _spotRaf) return;
  const el = e.target.closest('.spot');
  if (!el) return;
  const cx = e.clientX, cy = e.clientY;
  _spotRaf = requestAnimationFrame(() => {
    _spotRaf = 0;
    const r = el.getBoundingClientRect();
    el.style.setProperty('--mx', (cx - r.left) + 'px');
    el.style.setProperty('--my', (cy - r.top) + 'px');
  });
}, {passive: true});

/* Mobile bottom dock "更多" button opens sidebar drawer */
if ($('#mMore')) {
  $('#mMore').onclick = () => { $('#side').classList.toggle('open'); $('#mMask').classList.toggle('hidden'); };
}

/* 全局 ⌘K 超级命令面板（支持跨模块、模板、提示词、创作记录、羊毛检索） */
const CMDK_VIEWS = [
  {grp: '核心空间', label: '⭐ 个人收藏 (Muse 案例 / 算法可视化 / 外链导航)', kw: 'bookmarks shoucang 个人收藏 muse algorithm b2tf neverupload awwwards', run: () => goView('bookmarks')},
  {grp: '核心空间', label: '🏷️ 自媒体流量标签与官方活动 (小红书/抖音/豆包扶持)', kw: 'traffictags biaoqian 流量标签 活动 扶持 小红书 抖音', run: () => goView('traffictags')},
  {grp: '核心空间', label: '💬 微信数据分析大屏 (离线聊天记录可视化)', kw: 'wechatdash weixin 微信数据分析大屏 词云', run: () => goView('wechatdash')},
  {grp: '核心空间', label: '✈️ TG 频道与机器人专栏 (TGbox 电报导航)', kw: 'tgbox telegram tg 频道 群组 机器人 电报', run: () => goView('tgbox')},
  {grp: '创作与生图', label: '🎬 视频分镜动效专栏 (Video ShotCraft 124卡/150动效)', kw: 'shotcraft video fenjing 视频 分镜 动效 remotion', run: () => goView('shotcraft')},
  {grp: '核心空间', label: '⊞ 超爆选题 (3200+ 全渠道图文选题库)', kw: 'super chaobao 超爆选题 爆款', run: () => goView('super')},
  {grp: '核心空间', label: '🎬 Muse 视频与提示词专栏 (可播放 MP4 + 持续抓取)', kw: 'muse shipin 视频 提示词 影像 灵感', run: () => goView('muse')},
  {grp: '核心空间', label: '✨ 超棒视频与爆款拆解', kw: 'deconstruct chaijie 视频拆解 爆款拆解', run: () => goView('deconstruct')},
  {grp: '核心空间', label: '🔥 Popost 爆款复刻工坊 (14 社媒链接复刻 + 199 模板)', kw: 'popost fuke 爆款复刻 tiktok instagram xiaohongshu 模板', run: () => goView('popost')},
  {grp: '核心空间', label: '🔖 我的选题篮', kw: 'starred mytopics 我的选题 收藏', run: () => goView('starred')},
  {grp: '核心空间', label: '数据总览工作台', kw: 'today home 首页 工作台 总览', run: () => goView('today')},
  {grp: '核心空间', label: '羊毛雷达', kw: 'deals yangmao free 羊毛', run: () => goView('deals')},
  {grp: '核心空间', label: '💡 灵感裂变中心 & 闪念本', kw: 'inspiration linggan 灵感 闪念 选题', run: () => goView('inspiration')},
  {grp: '核心空间', label: '对标账号与选题库 (913+905)', kw: 'competitors duibiao 博主 竞品 公众号', run: () => goView('competitors')},
  {grp: '核心空间', label: '低粉爆文', kw: 'burst baowen xhs douyin', run: () => goView('burst')},
  {grp: '核心空间', label: '全球作战台', kw: 'warroom globe radar 地球', run: () => goView('warroom')},
  {grp: '创作与生图', label: '🎨 AI 视觉生图台 (万相/CogView/号池)', kw: 'imgstudio image 生图 封面 配图 chatgpt2api', run: () => goView('imgstudio')},
  {grp: '创作与生图', label: '文章与发布日历', kw: 'drafts article 文章 日历', run: () => goView('drafts')},
  {grp: '创作与生图', label: '公众号排版', kw: 'wechat gongzhonghao 公众号', run: () => goView('wechat')},
  {grp: '创作与生图', label: '小红书多图卡片生成', kw: 'cards duotu 封面 小红书', run: () => goView('cards')},
  {grp: '创作与生图', label: '去 AI 味润色', kw: 'humanize quai 去ai味', run: () => goView('humanize')},
  {grp: '创作与生图', label: '爆款贴图复刻', kw: 'remix tietu', run: () => goView('remix')},
  {grp: '资产与系统', label: 'Aa 模板中心', kw: 'templates moban 模板', run: () => goView('templates')},
  {grp: '资产与系统', label: '❝ 提示词库', kw: 'prompts tishici 提示词', run: () => goView('prompts')},
  {grp: '资产与系统', label: '📁 素材库', kw: 'assets media sucai 素材 图片', run: () => goView('assets')},
  {grp: '资产与系统', label: '🕒 创作记录', kw: 'history jilu 创作记录 历史', run: () => goView('history')},
  {grp: '资产与系统', label: '✨ 模型与后端号池管理 (ChatGPT2API / 万相 / 硅基)', kw: 'settings backend pool 号池 模型 设置 chatgpt2api', run: () => goView('settings')},
  {grp: '资产与系统', label: '📊 数据分析与复盘看板', kw: 'analytics fupan 数据 复盘', run: () => goView('analytics')},
  {grp: '资产与系统', label: '🔔 早报与微信/飞书群推送', kw: 'notify push 推送 早报 微信 飞书', run: () => goView('notify')},
  {grp: '快捷指令', label: '切换深色全息 / 浅色纸感主题', kw: 'theme dark light 主题', run: () => $('#btnTheme').click()},
  {grp: '快捷指令', label: '手机扫码访问 / 开启 5G 公网分享链接', kw: 'mobile qr share 手机 分享', run: () => $('#btnMobile').click()},
];

let _cmdkItems = [], _cmdkIdx = 0;
async function openCmdk() {
  const box = $('#cmdk'); if (!box) return;
  box.classList.remove('hidden');
  $('#cmdkIn').value = '';
  renderCmdk('');
  setTimeout(() => $('#cmdkIn').focus(), 20);
  if (!S._promptsCache) api('/api/prompts').then(r => { S._promptsCache = r.items || []; }).catch(() => {});
  if (!S._tplCache) api('/api/templates').then(r => { S._tplCache = r.templates || []; }).catch(() => {});
  if (!S._histCache) api('/api/history').then(r => { S._histCache = r.items || []; }).catch(() => {});
}
function closeCmdk() { $('#cmdk')?.classList.add('hidden'); }
function renderCmdk(q) {
  const ql = (q || '').trim().toLowerCase();
  const list = [];
  if (/^https?:\/\//i.test(q.trim())) {
    const u = q.trim();
    list.push({grp: '直达导入', label: `导入链接并生成四轨爆款：${u.slice(0, 48)}`, tag: '↵ 导入', run: async () => {
      toast('正在导入链接…');
      try { const it = await api('/api/import', {method: 'POST', body: {url: u}}); openRewrite(it.id); }
      catch (e) { toast('导入失败：' + e.message); }
    }});
  }
  for (const it of CMDK_VIEWS) {
    if (!ql || it.label.toLowerCase().includes(ql) || it.kw.includes(ql)) {
      list.push({...it, tag: it.grp === '快捷指令' ? '执行' : '跳转'});
    }
  }
  if (ql) {
    for (const t of (S._tplCache || [])) {
      if ((t.title + t.cat).toLowerCase().includes(ql)) list.push({grp: 'Aa 模板中心', label: t.title, tag: t.cat, run: () => goView('templates')});
    }
    for (const p of (S._promptsCache || [])) {
      if ((p.title + p.content).toLowerCase().includes(ql)) list.push({grp: '❝ 提示词库', label: p.title, tag: p.kind === 'image' ? '生图词' : '写作词', run: () => goView('prompts')});
    }
    for (const h of (S._histCache || [])) {
      if ((h.title + h.summary).toLowerCase().includes(ql)) list.push({grp: '🕒 创作记录', label: h.title.slice(0, 52), tag: h.type_label, run: () => goView('history')});
    }
    for (const d of (S._dealsCache || [])) {
      const t = d.title_zh || d.title;
      if (t.toLowerCase().includes(ql) || (d.title || '').toLowerCase().includes(ql)) {
        list.push({grp: '羊毛空间', label: t.slice(0, 56), tag: `综合 ${Number(d.rank_score).toFixed(1)}`, run: () => window.open(d.url, '_blank')});
      }
    }
  }
  _cmdkItems = list.slice(0, 16);
  _cmdkIdx = 0;
  let lastGrp = '';
  $('#cmdkList').innerHTML = _cmdkItems.map((it, i) => {
    const hdr = it.grp !== lastGrp ? `<div class="cmdk-grp">${esc(it.grp)}</div>` : '';
    lastGrp = it.grp;
    return `${hdr}<div class="cmdk-item ${i === 0 ? 'on' : ''}" data-ci="${i}"><b>${esc(it.label)}</b><span class="ck-tag">${esc(it.tag || '')}</span></div>`;
  }).join('') || '<div class="empty" style="padding:24px">无匹配结果，也可以直接粘贴任意网页/推文链接导入</div>';
}
if ($('#btnCmdk')) $('#btnCmdk').onclick = openCmdk;
if ($('#cmdk')) {
  $('#cmdk').onclick = e => {
    if (e.target.id === 'cmdk') return closeCmdk();
    const row = e.target.closest('[data-ci]');
    if (row) { const fn = _cmdkItems[+row.dataset.ci]?.run; closeCmdk(); fn && fn(); }
  };
  $('#cmdkIn').oninput = e => renderCmdk(e.target.value);
  $('#cmdkIn').onkeydown = e => {
    if (e.key === 'Escape') { closeCmdk(); return; }
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      if (!_cmdkItems.length) return;
      _cmdkIdx = (_cmdkIdx + (e.key === 'ArrowDown' ? 1 : -1) + _cmdkItems.length) % _cmdkItems.length;
      $$('#cmdkList .cmdk-item').forEach((el, i) => { el.classList.toggle('on', i === _cmdkIdx); if (i === _cmdkIdx) el.scrollIntoView({block: 'nearest'}); });
    } else if (e.key === 'Enter' && _cmdkItems[_cmdkIdx]) {
      e.preventDefault();
      const fn = _cmdkItems[_cmdkIdx].run;
      closeCmdk(); fn && fn();
    }
  };
}

/* 全局快捷键：⌘K 打开命令面板；羊毛空间 J/K 切帖、O 打开原帖、E 标为已读 */
document.addEventListener('keydown', async e => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault();
    $('#cmdk')?.classList.contains('hidden') ? openCmdk() : closeCmdk();
    return;
  }
  if ((e.metaKey || e.ctrlKey) && ['1', '2', '3', '4', '5'].includes(e.key)) {
    e.preventDefault();
    goView({1: 'today', 2: 'deals', 3: 'competitors', 4: 'drafts', 5: 'warroom'}[e.key]);
    return;
  }
  if (e.key === 'Escape' && !$('#cmdk')?.classList.contains('hidden')) { closeCmdk(); return; }
  const tag = (document.activeElement?.tagName || '').toLowerCase();
  if (tag === 'input' || tag === 'textarea' || tag === 'select' || !$('#cmdk')?.classList.contains('hidden')) return;
  if (S.view === 'deals') {
    const cards = $$('#dealList .deal-card');
    if (!cards.length) return;
    const k = e.key.toLowerCase();
    if (k === 'j' || k === 'k') {
      e.preventDefault();
      S._dealIdx = k === 'j' ? Math.min(cards.length - 1, (S._dealIdx ?? -1) + 1) : Math.max(0, (S._dealIdx ?? 1) - 1);
      cards.forEach((c, i) => c.classList.toggle('kb-active', i === S._dealIdx));
      cards[S._dealIdx]?.scrollIntoView({behavior: 'smooth', block: 'center'});
    } else if (k === 'o' && S._dealIdx >= 0 && cards[S._dealIdx]) {
      window.open(cards[S._dealIdx].dataset.durl, '_blank');
    } else if (k === 'e' && S._dealIdx >= 0 && cards[S._dealIdx]) {
      const btn = cards[S._dealIdx].querySelector('[data-dread]');
      if (btn) btn.click();
    }
  }
});

render();
setInterval(loadMeta, 30000);
// 羊毛空间停留时自动同步最新数据（后端每小时自动抓源，前端每 3 分钟静默刷新一次）
setInterval(() => {
  if (S.view === 'deals' && !document.hidden && document.activeElement?.id !== 'dQ') {
    renderDeals();
  }
}, 180000);
