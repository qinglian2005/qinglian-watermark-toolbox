/* =========================================================
   PDF 资料库演示站 · 交互逻辑
   - 纯前端：账号、PDF、下载记录、反馈均保存在 localStorage
   - 规则：每个账号每周最多下载 2 个“不同”的 PDF
   ========================================================= */
(function () {
  'use strict';

  const WEEK_LIMIT = 2;

  const KEYS = {
    users: 'pdfhub_users',
    pdfs: 'pdfhub_pdfs',
    records: 'pdfhub_records',
    feedbacks: 'pdfhub_feedbacks',
    session: 'pdfhub_session',
    seeded: 'pdfhub_seeded_v1'
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  /* ---------------- 存储层 ---------------- */
  function load(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      if (!raw) return fallback;
      return JSON.parse(raw);
    } catch (err) {
      console.warn('读取本地数据失败：', key, err);
      return fallback;
    }
  }

  function save(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
      return true;
    } catch (err) {
      console.error('保存失败：', key, err);
      toast('浏览器本地存储空间不足，请删除部分 PDF 或重置演示数据。', 'error', 4200);
      return false;
    }
  }

  const getUsers = () => load(KEYS.users, []);
  const getPdfs = () => load(KEYS.pdfs, []);
  const getRecords = () => load(KEYS.records, []);
  const getFeedbacks = () => load(KEYS.feedbacks, []);

  /* ---------------- 工具函数 ---------------- */
  function uid(prefix) {
    return prefix + '_' + Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
  }

  /* 演示用简易散列，仅避免明文存储，不能用于真实生产环境 */
  function hashPwd(pwd) {
    let h = 5381;
    for (let i = 0; i < pwd.length; i++) {
      h = ((h << 5) + h + pwd.charCodeAt(i)) | 0;
    }
    return 'h' + Math.abs(h).toString(36) + '_' + pwd.length;
  }

  function escapeHtml(str) {
    return String(str == null ? '' : str).replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
  }

  function formatSize(bytes) {
    if (!bytes || bytes < 1024) return Math.max(1, Math.round(bytes || 0)) + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  }

  function pad2(n) { return String(n).padStart(2, '0'); }

  function dateKey(d) {
    return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate());
  }

  /** 以周一为一周起点，返回本周周一日期（作为“周”的唯一标识） */
  function weekStart(date = new Date()) {
    const d = new Date(date.getFullYear(), date.getMonth(), date.getDate());
    const offset = (d.getDay() + 6) % 7; // 周一=0，周日=6
    d.setDate(d.getDate() - offset);
    return d;
  }

  function currentWeekKey() { return dateKey(weekStart()); }

  function weekRangeText() {
    const start = weekStart();
    const end = new Date(start);
    end.setDate(end.getDate() + 6);
    return dateKey(start) + ' 至 ' + dateKey(end);
  }

  function fmtDateTime(iso) {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return '--';
    return d.toLocaleString('zh-CN', {
      month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit'
    });
  }

  function fmtDate(iso) {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return '--';
    return d.toLocaleDateString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' });
  }

  /* ---------------- 演示用 PDF 生成器 ---------------- */
  /** 生成一份结构合法的单页 PDF，返回 base64 字符串 */
  function buildPdf(title, lines) {
    const esc = (s) => String(s).replace(/\\/g, '\\\\').replace(/\(/g, '\\(').replace(/\)/g, '\\)');
    let content = 'BT /F1 20 Tf 72 780 Td (' + esc(title) + ') Tj ET\n';
    content += 'BT /F1 11 Tf 72 756 Td (PDF Library Demo Document) Tj ET\n';
    lines.forEach((line, i) => {
      content += 'BT /F1 12 Tf 72 ' + (716 - i * 26) + ' Td (' + esc(line) + ') Tj ET\n';
    });
    content += 'BT /F1 10 Tf 72 70 Td (Generated for demo purposes only.) Tj ET\n';

    const objects = [
      '<< /Type /Catalog /Pages 2 0 R >>',
      '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
      '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>',
      '<< /Length ' + content.length + ' >>\nstream\n' + content + 'endstream',
      '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>'
    ];

    let out = '%PDF-1.4\n';
    const offsets = [];
    objects.forEach((body, idx) => {
      offsets.push(out.length);
      out += (idx + 1) + ' 0 obj\n' + body + '\nendobj\n';
    });

    const xrefPos = out.length;
    out += 'xref\n0 ' + (objects.length + 1) + '\n';
    out += '0000000000 65535 f \n';
    offsets.forEach((off) => {
      out += String(off).padStart(10, '0') + ' 00000 n \n';
    });
    out += 'trailer\n<< /Size ' + (objects.length + 1) + ' /Root 1 0 R >>\n';
    out += 'startxref\n' + xrefPos + '\n%%EOF';

    return btoa(out);
  }

  const SAMPLE_DOCS = [
    {
      title: 'Library Handbook 2026',
      category: '使用指南',
      desc: '资料库使用手册：借阅流程、下载额度说明与常见问题，新成员先看这份。',
      lines: [
        '1. Sign in with your account before downloading any document.',
        '2. Each account can download at most two different PDFs per week.',
        '3. Re-downloading the same file in the same week is always free.',
        '4. Quota resets every Monday at 00:00 local time.',
        '5. Contact the administrator if a file fails to open.'
      ]
    },
    {
      title: 'Data Structures Course Notes',
      category: '课程资料',
      desc: '数据结构课程第 4 章讲义：树、堆与优先队列，含课堂例题整理。',
      lines: [
        'Chapter 4 - Trees, Heaps and Priority Queues',
        '',
        'A binary tree has at most two children per node.',
        'A heap keeps the smallest (or largest) element at the root.',
        'Priority queues are commonly implemented with binary heaps.',
        'Time complexity: push O(log n), pop O(log n), top O(1).'
      ]
    },
    {
      title: 'Product Launch Brief',
      category: '产品手册',
      desc: '新产品发布内部简报：核心卖点、目标人群与上线节奏。',
      lines: [
        'Product Launch Brief - Internal Use Only',
        '',
        'Positioning: a lightweight document hub for small teams.',
        'Key features: upload, search, download quota and feedback.',
        'Launch window: Q1 next year, staged rollout by region.',
        'Owner: Product Marketing Team.'
      ]
    },
    {
      title: 'Campus Safety Report',
      category: '报告',
      desc: '校园安全季度报告：消防演练、用电安全与应急联络方式。',
      lines: [
        'Campus Safety Report - Q4',
        '',
        'Fire drills are scheduled twice per semester.',
        'Electrical appliances must be unplugged after use.',
        'Emergency line: 6000 (internal) / 119 (public).',
        'Report any hazard through the feedback form.'
      ]
    }
  ];

  /* ---------------- 初始化演示数据 ---------------- */
  function seedData() {
    if (localStorage.getItem(KEYS.seeded)) return;

    const now = new Date().toISOString();

    const users = [
      { id: 'u_admin', username: 'admin', usernameLower: 'admin', password: hashPwd('admin123'), role: 'admin', createdAt: now },
      { id: 'u_demo', username: 'user', usernameLower: 'user', password: hashPwd('user123'), role: 'user', createdAt: now }
    ];

    const pdfs = SAMPLE_DOCS.map((doc, i) => {
      const data = buildPdf(doc.title, doc.lines);
      return {
        id: 'pdf_seed_' + (i + 1),
        title: doc.title,
        category: doc.category,
        desc: doc.desc,
        data,
        size: Math.round(data.length * 0.75),
        downloads: [3, 5, 2, 1][i] || 0,
        uploader: 'admin',
        createdAt: new Date(Date.now() - (i + 1) * 36e5 * 26).toISOString()
      };
    });

    const feedbacks = [
      {
        id: 'fb_seed_1',
        userId: 'u_demo',
        username: 'user',
        pdfId: 'pdf_seed_1',
        pdfTitle: 'Library Handbook 2026',
        rating: 5,
        content: '手册写得很清楚，额度规则一眼就能看懂。',
        status: 'pending',
        createdAt: new Date(Date.now() - 5 * 36e5).toISOString()
      }
    ];

    save(KEYS.users, users);
    save(KEYS.pdfs, pdfs);
    save(KEYS.records, []);
    save(KEYS.feedbacks, feedbacks);
    localStorage.setItem(KEYS.seeded, '1');
  }

  /* ---------------- 会话 ---------------- */
  function getSession() { return load(KEYS.session, null); }

  function currentUser() {
    const s = getSession();
    if (!s || !s.userId) return null;
    return getUsers().find((u) => u.id === s.userId) || null;
  }

  function isAdmin() {
    const u = currentUser();
    return !!u && u.role === 'admin';
  }

  function setSession(userId) { save(KEYS.session, { userId, at: new Date().toISOString() }); }
  function clearSession() { localStorage.removeItem(KEYS.session); }

  /* ---------------- 本周下载统计 ---------------- */
  function userWeekRecords(userId) {
    const key = currentWeekKey();
    return getRecords().filter((r) => r.userId === userId && r.weekKey === key);
  }

  function weekUsage(userId) {
    const recs = userWeekRecords(userId);
    const distinct = new Set(recs.map((r) => r.pdfId));
    return { records: recs, distinct, used: distinct.size, remaining: Math.max(0, WEEK_LIMIT - distinct.size) };
  }

  /* ---------------- 视图切换 ---------------- */
  function switchView(view) {
    if (view === 'admin') {
      const user = currentUser();
      if (!user) {
        toast('请先登录管理员账号（admin / admin123）', 'warn');
        openAuth('login');
        view = 'library';
      } else if (user.role !== 'admin') {
        toast('当前账号没有管理员权限，请使用 admin 账号登录。', 'warn');
        view = 'library';
      }
    }
    $$('.view').forEach((el) => el.classList.toggle('is-active', el.id === 'view-' + view));
    $$('.nav-tab').forEach((btn) => btn.classList.toggle('is-active', btn.dataset.view === view));
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  /* ---------------- 渲染：顶栏 ---------------- */
  function renderAuthArea() {
    const area = $('#authArea');
    const user = currentUser();

    if (!user) {
      area.innerHTML = '<button class="btn btn-primary" id="loginEntryBtn" type="button">登录 / 注册</button>';
      $('#loginEntryBtn').addEventListener('click', () => openAuth('login'));
      return;
    }

    const initial = (user.username || '?').trim().charAt(0).toUpperCase();
    const roleText = user.role === 'admin' ? '管理员' : '成员';
    area.innerHTML =
      '<div class="user-chip">' +
        '<span class="avatar">' + escapeHtml(initial) + '</span>' +
        '<span class="user-name">' + escapeHtml(user.username) + '</span>' +
        '<span class="role-badge' + (user.role === 'admin' ? ' is-admin' : '') + '">' + roleText + '</span>' +
      '</div>' +
      '<button class="icon-btn" id="logoutBtn" type="button" title="退出登录" aria-label="退出登录">' +
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
          '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5"/><path d="M21 12H9"/>' +
        '</svg>' +
      '</button>';

    $('#logoutBtn').addEventListener('click', () => {
      clearSession();
      toast('已退出登录', 'success');
      renderAll();
      switchView('library');
    });
  }

  /* ---------------- 渲染：资料库 ---------------- */
  function renderStats() {
    const pdfs = getPdfs();
    const user = currentUser();
    $('#statPdfCount').textContent = pdfs.length;
    $('#statDownloadCount').textContent = pdfs.reduce((n, p) => n + (p.downloads || 0), 0);

    const statQuota = $('#statQuota');
    statQuota.classList.remove('is-warn', 'is-danger');
    if (!user) {
      statQuota.textContent = '--';
    } else {
      const usage = weekUsage(user.id);
      statQuota.textContent = usage.remaining + ' / ' + WEEK_LIMIT;
      if (usage.remaining === 0) statQuota.classList.add('is-danger');
      else if (usage.remaining === 1) statQuota.classList.add('is-warn');
    }

    const heroBtn = $('#heroAuthBtn');
    heroBtn.textContent = user ? '提交反馈' : '登录 / 注册';
  }

  function renderCategoryOptions() {
    const pdfs = getPdfs();
    const cats = Array.from(new Set(pdfs.map((p) => p.category).filter(Boolean)));
    const filter = $('#categoryFilter');
    const current = filter.value;
    filter.innerHTML = '<option value="">全部分类</option>' +
      cats.map((c) => '<option value="' + escapeHtml(c) + '">' + escapeHtml(c) + '</option>').join('');
    if (current && cats.includes(current)) filter.value = current;
  }

  function renderLibrary() {
    const pdfs = getPdfs();
    const user = currentUser();
    const keyword = ($('#searchInput').value || '').trim().toLowerCase();
    const category = $('#categoryFilter').value;

    const filtered = pdfs
      .filter((p) => {
        if (category && p.category !== category) return false;
        if (!keyword) return true;
        return [p.title, p.desc, p.category].join(' ').toLowerCase().includes(keyword);
      })
      .sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt));

    $('#librarySummary').textContent = '共 ' + filtered.length + ' 份资料' +
      (filtered.length !== pdfs.length ? '（已从 ' + pdfs.length + ' 份中筛选）' : '');

    const hint = $('#libraryHint');
    if (!user) {
      hint.hidden = false;
      hint.innerHTML = '<span>登录后即可下载资料，每个账号每周可下载 2 个不同的 PDF。</span>' +
        '<button class="btn btn-soft" id="hintLoginBtn" type="button">立即登录</button>';
      $('#hintLoginBtn').addEventListener('click', () => openAuth('login'));
    } else {
      const usage = weekUsage(user.id);
      if (usage.remaining === 0) {
        hint.hidden = false;
        hint.innerHTML = '<span>本周的 2 个下载额度已用完（' + weekRangeText() + '）。同一份文件仍可重复下载，新额度将在下周一 00:00 恢复。</span>';
      } else {
        hint.hidden = true;
      }
    }

    const grid = $('#pdfGrid');
    if (!filtered.length) {
      grid.innerHTML = '<div class="empty" style="grid-column:1/-1">没有找到匹配的资料，换个关键词或分类试试。</div>';
      return;
    }

    const usage = user ? weekUsage(user.id) : null;

    grid.innerHTML = filtered.map((p, idx) => {
      const downloaded = usage ? usage.distinct.has(p.id) : false;
      let btnClass = 'btn btn-download';
      let btnText = '下载 PDF';
      let action = 'download';
      if (!user) {
        btnText = '登录后下载';
        action = 'login';
      } else if (downloaded) {
        btnClass += ' is-used';
        btnText = '已下载 · 重新下载';
      } else if (usage.remaining === 0) {
        btnClass += ' is-locked';
        btnText = '本周额度已用完';
        action = 'quota';
      }

      return (
        '<article class="pdf-card">' +
          '<div class="pdf-cover cover-' + (idx % 4) + '">' +
            '<span class="cover-label">' + escapeHtml(p.category || 'PDF') + '</span>' +
            '<span class="cover-glyph">PDF</span>' +
          '</div>' +
          '<div class="pdf-body">' +
            '<h3 class="pdf-title">' + escapeHtml(p.title) + '</h3>' +
            '<p class="pdf-desc">' + escapeHtml(p.desc || '暂无简介') + '</p>' +
            '<div class="pdf-meta">' +
              (downloaded ? '<span class="tag tag-success">本周已下载</span>' : '<span class="tag">' + escapeHtml(p.category || '未分类') + '</span>') +
              '<span>' + formatSize(p.size) + '</span>' +
              '<span>·</span>' +
              '<span>' + (p.downloads || 0) + ' 次下载</span>' +
            '</div>' +
          '</div>' +
          '<div class="pdf-foot">' +
            '<button class="' + btnClass + '" type="button" data-action="' + action + '" data-pdf="' + p.id + '">' + btnText + '</button>' +
          '</div>' +
        '</article>'
      );
    }).join('');

    if (!grid.dataset.bound) {
      grid.dataset.bound = '1';
      grid.addEventListener('click', onGridClick);
    }
  }

  function onGridClick(e) {
    const btn = e.target.closest('[data-action]');
    if (!btn) return;
    const action = btn.dataset.action;
    const pdfId = btn.dataset.pdf;

    if (action === 'login') {
      toast('请先登录后再下载资料', 'warn');
      openAuth('login');
      return;
    }
    if (action === 'quota') {
      toast('本周额度已用完，周一 00:00 恢复。同一份文件可重复下载。', 'warn', 3600);
      return;
    }
    handleDownload(pdfId);
  }

  /* ---------------- 下载与额度 ---------------- */
  function handleDownload(pdfId) {
    const user = currentUser();
    if (!user) { openAuth('login'); return; }

    const pdf = getPdfs().find((p) => p.id === pdfId);
    if (!pdf) { toast('资料不存在或已被删除', 'error'); return; }

    const usage = weekUsage(user.id);
    const already = usage.distinct.has(pdfId);

    if (!already && usage.remaining <= 0) {
      toast('本周已下载 2 个不同的 PDF，额度已用完。同一份文件仍可重复下载。', 'error', 4200);
      return;
    }

    if (!already) {
      const records = getRecords();
      records.push({
        id: uid('rec'),
        userId: user.id,
        username: user.username,
        pdfId: pdf.id,
        pdfTitle: pdf.title,
        weekKey: currentWeekKey(),
        at: new Date().toISOString()
      });
      save(KEYS.records, records);
    }

    const pdfs = getPdfs();
    const target = pdfs.find((p) => p.id === pdfId);
    if (target) {
      target.downloads = (target.downloads || 0) + 1;
      save(KEYS.pdfs, pdfs);
    }

    triggerDownload(pdf);

    const after = weekUsage(user.id);
    toast(
      already
        ? '开始下载（同一文件本周重复下载，不占用额度）'
        : '开始下载，本周剩余 ' + after.remaining + ' 个额度',
      'success'
    );

    renderStats();
    renderLibrary();
    renderMyDownloads();
    renderAdmin();
  }

  function base64ToBytes(b64) {
    const raw = atob(b64);
    const bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    return bytes;
  }

  function triggerDownload(pdf) {
    try {
      const blob = new Blob([base64ToBytes(pdf.data)], { type: 'application/pdf' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      const safeName = String(pdf.title || 'document').replace(/[\\/:*?"<>|]/g, '_');
      a.href = url;
      a.download = safeName + '.pdf';
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 3000);
    } catch (err) {
      console.error(err);
      toast('文件生成失败，可能已损坏，请联系管理员重新发布。', 'error');
    }
  }

  /* ---------------- 渲染：我的下载 ---------------- */
  function renderMyDownloads() {
    const user = currentUser();
    $('#weekRangeText').textContent = '本周统计周期：' + weekRangeText();

    const table = $('#downloadTable');
    const slots = $('#quotaSlots');
    const quotaNum = $('#quotaUsedNum');

    if (!user) {
      $('#quotaTip').textContent = '登录后查看本周额度与下载记录。';
      quotaNum.textContent = '0';
      slots.innerHTML = '<div class="slot"><span class="slot-icon">?</span><span>登录后显示额度</span></div>';
      $('#weekRecordCount').textContent = '0 条';
      table.innerHTML = '<tr class="empty-row"><td colspan="4">请先登录，登录后可查看本周下载记录。</td></tr>';
      return;
    }

    const usage = weekUsage(user.id);
    quotaNum.textContent = usage.used;

    const tips = usage.remaining === 0
      ? '本周额度已用完，下周一 00:00 恢复。已下载的文件仍可重复下载。'
      : '本周还可下载 ' + usage.remaining + ' 个不同的 PDF。';
    $('#quotaTip').textContent = tips;

    const recordsByPdf = usage.records.reduce((map, r) => {
      if (!map[r.pdfId]) map[r.pdfId] = r;
      return map;
    }, {});

    const filledSlots = Object.keys(recordsByPdf).map((pdfId) => {
      const r = recordsByPdf[pdfId];
      return '<div class="slot is-filled"><span class="slot-icon">✓</span><span>' +
        escapeHtml(r.pdfTitle) + '</span></div>';
    });

    const emptyCount = WEEK_LIMIT - filledSlots.length;
    for (let i = 0; i < emptyCount; i++) {
      filledSlots.push('<div class="slot"><span class="slot-icon">+</span><span>可用额度 ' + (i + 1) + '</span></div>');
    }
    slots.innerHTML = filledSlots.join('');

    $('#weekRecordCount').textContent = usage.records.length + ' 条';

    if (!usage.records.length) {
      table.innerHTML = '<tr class="empty-row"><td colspan="4">本周还没有下载记录，去资料库挑一份吧。</td></tr>';
      return;
    }

    const pdfs = getPdfs();
    table.innerHTML = usage.records
      .slice()
      .sort((a, b) => new Date(b.at) - new Date(a.at))
      .map((r) => {
        const pdf = pdfs.find((p) => p.id === r.pdfId);
        return '<tr>' +
          '<td><div class="cell-title">' + escapeHtml(r.pdfTitle) + '</div><div class="cell-sub">' + formatSize(pdf ? pdf.size : 0) + '</div></td>' +
          '<td>' + escapeHtml(pdf ? pdf.category : '已删除') + '</td>' +
          '<td>' + fmtDateTime(r.at) + '</td>' +
          '<td class="ta-right">' +
            (pdf
              ? '<button class="btn btn-soft" type="button" data-redownload="' + pdf.id + '">重新下载</button>'
              : '<span class="tag tag-danger">文件已删除</span>') +
          '</td>' +
        '</tr>';
      })
      .join('');

    if (!table.dataset.bound) {
      table.dataset.bound = '1';
      table.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-redownload]');
        if (btn) handleDownload(btn.dataset.redownload);
      });
    }
  }

  /* ---------------- 渲染：意见反馈 ---------------- */
  const RATING_TEXT = ['请评分', '很不满意', '不太满意', '一般', '比较满意', '非常满意'];

  function renderFeedbackOptions() {
    const select = $('#fbPdfSelect');
    const current = select.value;
    const pdfs = getPdfs();
    select.innerHTML = '<option value="">站点整体建议</option>' +
      pdfs.map((p) => '<option value="' + p.id + '">' + escapeHtml(p.title) + '</option>').join('');
    if (current && pdfs.some((p) => p.id === current)) select.value = current;
  }

  function renderMyFeedback() {
    const user = currentUser();
    const list = $('#fbList');
    const hint = $('#fbLoginHint');

    hint.textContent = user ? (user.role === 'admin' ? '管理员' : '已登录') : '需登录';
    hint.className = user ? 'tag tag-success' : 'tag tag-soft';

    if (!user) {
      list.innerHTML = '<div class="empty">登录后可以查看自己提交的反馈。</div>';
      $('#fbMineCount').textContent = '0 条';
      return;
    }

    const mine = getFeedbacks().filter((f) => f.userId === user.id).sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt));
    $('#fbMineCount').textContent = mine.length + ' 条';

    if (!mine.length) {
      list.innerHTML = '<div class="empty">还没有提交过反馈，左侧表单随时可用。</div>';
      return;
    }

    list.innerHTML = mine.map((f) => {
      const stars = '★'.repeat(f.rating) + '☆'.repeat(5 - f.rating);
      const statusTag = f.status === 'done'
        ? '<span class="tag tag-success">已处理</span>'
        : '<span class="tag tag-warn">待处理</span>';
      return '<div class="fb-item">' +
        '<div class="fb-item-head">' +
          '<span class="fb-user">' + escapeHtml(f.username) + '</span>' +
          '<span class="fb-stars">' + stars + '</span>' +
          (f.pdfTitle ? '<span class="fb-target">' + escapeHtml(f.pdfTitle) + '</span>' : '<span class="fb-target">站点建议</span>') +
          '<span class="fb-time">' + fmtDateTime(f.createdAt) + '</span>' +
        '</div>' +
        '<p class="fb-text">' + escapeHtml(f.content) + '</p>' +
        '<div class="fb-status">' + statusTag + '</div>' +
      '</div>';
    }).join('');
  }

  function setRating(value) {
    const stars = $('#fbStars');
    stars.dataset.value = String(value);
    $$('.star', stars).forEach((s) => s.classList.toggle('is-on', Number(s.dataset.star) <= value));
    $('#fbRatingText').textContent = RATING_TEXT[value] || '请评分';
  }

  function bindStars() {
    const stars = $('#fbStars');
    $$('.star', stars).forEach((btn) => {
      btn.addEventListener('click', () => setRating(Number(btn.dataset.star)));
      btn.addEventListener('mouseenter', () => {
        const v = Number(btn.dataset.star);
        $$('.star', stars).forEach((s) => s.classList.toggle('is-on', Number(s.dataset.star) <= v));
        $('#fbRatingText').textContent = RATING_TEXT[v];
      });
    });
    stars.addEventListener('mouseleave', () => setRating(Number(stars.dataset.value)));
  }

  function submitFeedback(e) {
    e.preventDefault();
    const user = currentUser();
    if (!user) {
      toast('请先登录后再提交反馈', 'warn');
      openAuth('login');
      return;
    }

    const rating = Number($('#fbStars').dataset.value || 0);
    const content = $('#fbContent').value.trim();

    if (!rating) { toast('请先选择满意度评分', 'warn'); return; }
    if (content.length < 5) { toast('反馈内容至少写 5 个字，方便我们定位问题', 'warn'); return; }

    const pdfId = $('#fbPdfSelect').value;
    const pdf = getPdfs().find((p) => p.id === pdfId);

    const list = getFeedbacks();
    list.push({
      id: uid('fb'),
      userId: user.id,
      username: user.username,
      pdfId: pdfId || '',
      pdfTitle: pdf ? pdf.title : '',
      rating,
      content,
      status: 'pending',
      createdAt: new Date().toISOString()
    });
    save(KEYS.feedbacks, list);

    $('#fbContent').value = '';
    $('#fbCount').textContent = '0';
    $('#fbPdfSelect').value = '';
    setRating(0);
    toast('反馈已提交，感谢你的建议', 'success');
    renderMyFeedback();
    renderAdmin();
  }

  /* ---------------- 渲染：管理后台 ---------------- */
  function renderAdmin() {
    const admin = isAdmin();

    const pdfTable = $('#adminPdfTable');
    const fbListEl = $('#adminFeedbackList');
    const userTable = $('#adminUserTable');

    if (!admin) {
      pdfTable.innerHTML = '<tr class="empty-row"><td colspan="5">请使用管理员账号登录。</td></tr>';
      fbListEl.innerHTML = '<div class="empty">请使用管理员账号登录。</div>';
      userTable.innerHTML = '<tr class="empty-row"><td colspan="5">请使用管理员账号登录。</td></tr>';
      $('#adminPdfCount').textContent = '0 份';
      $('#adminFbCount').textContent = '0 条';
      $('#adminUserCount').textContent = '0 人';
      return;
    }

    const pdfs = getPdfs().slice().sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt));
    const feedbacks = getFeedbacks().slice().sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt));
    const users = getUsers();

    $('#adminPdfCount').textContent = pdfs.length + ' 份';
    $('#adminFbCount').textContent = feedbacks.length + ' 条';
    $('#adminUserCount').textContent = users.length + ' 人';

    pdfTable.innerHTML = pdfs.length
      ? pdfs.map((p) => '<tr>' +
          '<td><div class="cell-title">' + escapeHtml(p.title) + '</div><div class="cell-sub">' + fmtDate(p.createdAt) + ' · ' + escapeHtml(p.uploader || 'admin') + '</div></td>' +
          '<td>' + escapeHtml(p.category || '未分类') + '</td>' +
          '<td>' + formatSize(p.size) + '</td>' +
          '<td>' + (p.downloads || 0) + '</td>' +
          '<td class="ta-right"><button class="btn btn-danger-ghost" type="button" data-delete="' + p.id + '">删除</button></td>' +
        '</tr>').join('')
      : '<tr class="empty-row"><td colspan="5">还没有资料。</td></tr>';

    fbListEl.innerHTML = feedbacks.length
      ? feedbacks.map((f) => {
          const stars = '★'.repeat(f.rating) + '☆'.repeat(5 - f.rating);
          return '<div class="fb-item">' +
            '<div class="fb-item-head">' +
              '<span class="fb-user">' + escapeHtml(f.username) + '</span>' +
              '<span class="fb-stars">' + stars + '</span>' +
              '<span class="fb-target">' + escapeHtml(f.pdfTitle || '站点建议') + '</span>' +
              '<span class="fb-time">' + fmtDateTime(f.createdAt) + '</span>' +
            '</div>' +
            '<p class="fb-text">' + escapeHtml(f.content) + '</p>' +
            '<div class="fb-status">' +
              (f.status === 'done' ? '<span class="tag tag-success">已处理</span>' : '<span class="tag tag-warn">待处理</span>') +
              '<button class="btn btn-ghost" type="button" data-fb="' + f.id + '">' + (f.status === 'done' ? '标记为待处理' : '标记已处理') + '</button>' +
            '</div>' +
          '</div>';
        }).join('')
      : '<div class="empty">还没有收到反馈。</div>';

    const me = currentUser();
    userTable.innerHTML = users.length
      ? users.map((u) => {
          const used = new Set(userWeekRecords(u.id).map((r) => r.pdfId)).size;
          const isSelf = me && u.id === me.id;
          return '<tr>' +
            '<td><div class="cell-title">' + escapeHtml(u.username) + (isSelf ? ' <span class="tag tag-soft">当前账号</span>' : '') + '</div><div class="cell-sub">' + escapeHtml(u.id) + '</div></td>' +
            '<td>' + (u.role === 'admin' ? '<span class="tag tag-warn">管理员</span>' : '<span class="tag">成员</span>') + '</td>' +
            '<td>' + fmtDate(u.createdAt) + '</td>' +
            '<td>' + used + ' / ' + WEEK_LIMIT + '</td>' +
            '<td class="ta-right">' +
              (isSelf
                ? '<span class="cell-sub">不可删除</span>'
                : '<button class="btn btn-danger-ghost" type="button" data-del-user="' + u.id + '">删除</button>') +
            '</td>' +
          '</tr>';
        }).join('')
      : '<tr class="empty-row"><td colspan="5">还没有注册用户。</td></tr>';

    if (!userTable.dataset.bound) {
      userTable.dataset.bound = '1';
      userTable.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-del-user]');
        if (btn) deleteUser(btn.dataset.delUser);
      });
    }

    if (!pdfTable.dataset.bound) {
      pdfTable.dataset.bound = '1';
      pdfTable.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-delete]');
        if (btn) deletePdf(btn.dataset.delete);
      });
    }

    if (!fbListEl.dataset.bound) {
      fbListEl.dataset.bound = '1';
      fbListEl.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-fb]');
        if (btn) toggleFeedbackStatus(btn.dataset.fb);
      });
    }
  }

  function deletePdf(pdfId) {
    if (!isAdmin()) return;
    const pdf = getPdfs().find((p) => p.id === pdfId);
    if (!pdf) return;
    if (!window.confirm('确定删除《' + pdf.title + '》吗？删除后用户将无法下载该文件。')) return;

    save(KEYS.pdfs, getPdfs().filter((p) => p.id !== pdfId));
    toast('已删除：' + pdf.title, 'success');
    renderAll();
  }

  function toggleFeedbackStatus(fbId) {
    if (!isAdmin()) return;
    const list = getFeedbacks();
    const fb = list.find((f) => f.id === fbId);
    if (!fb) return;
    fb.status = fb.status === 'done' ? 'pending' : 'done';
    save(KEYS.feedbacks, list);
    toast(fb.status === 'done' ? '已标记为处理完成' : '已改回待处理', 'success');
    renderMyFeedback();
    renderAdmin();
  }

  /* ---------------- 用户管理 ---------------- */
  function submitAddUser(e) {
    e.preventDefault();
    if (!isAdmin()) { toast('只有管理员可以添加用户', 'error'); return; }

    const username = $('#addUserName').value.trim();
    const pwd = $('#addUserPwd').value;
    const role = $('#addUserRole').value === 'admin' ? 'admin' : 'user';
    const err = $('#addUserError');
    err.hidden = true;

    if (!/^[\w\u4e00-\u9fa5]{3,16}$/.test(username)) {
      showError(err, '用户名需为 3-16 位字母、数字、下划线或中文');
      return;
    }
    if (pwd.length < 6) {
      showError(err, '密码至少 6 位');
      return;
    }

    const users = getUsers();
    if (users.some((u) => u.usernameLower === username.toLowerCase())) {
      showError(err, '该用户名已存在，换一个试试');
      return;
    }

    users.push({
      id: uid('u'),
      username,
      usernameLower: username.toLowerCase(),
      password: hashPwd(pwd),
      role,
      createdAt: new Date().toISOString()
    });
    if (!save(KEYS.users, users)) return;

    $('#adminUserForm').reset();
    toast('已添加用户：' + username + '（' + (role === 'admin' ? '管理员' : '普通成员') + '）', 'success');
    renderAll();
  }

  function deleteUser(userId) {
    if (!isAdmin()) return;

    const users = getUsers();
    const target = users.find((u) => u.id === userId);
    if (!target) return;

    const me = currentUser();
    if (me && me.id === target.id) {
      toast('不能删除当前登录的账号', 'warn');
      return;
    }
    if (target.role === 'admin' && users.filter((u) => u.role === 'admin').length <= 1) {
      toast('系统至少需要保留一名管理员，无法删除', 'warn');
      return;
    }

    if (!window.confirm('确定删除用户「' + target.username + '」吗？其下载记录和反馈会一并删除。')) return;

    if (!save(KEYS.users, users.filter((u) => u.id !== userId))) return;
    save(KEYS.records, getRecords().filter((r) => r.userId !== userId));
    save(KEYS.feedbacks, getFeedbacks().filter((f) => f.userId !== userId));

    toast('已删除用户：' + target.username, 'success');
    renderAll();
  }

  /* ---------------- 登录 / 注册 ---------------- */
  function openAuth(tab) {
    const modal = $('#authModal');
    modal.hidden = false;
    switchAuthTab(tab || 'login');
    setTimeout(() => {
      const input = tab === 'register' ? $('#regUser') : $('#loginUser');
      if (input) input.focus();
    }, 60);
  }

  function closeAuth() {
    $('#authModal').hidden = true;
    $('#loginError').hidden = true;
    $('#registerError').hidden = true;
  }

  function switchAuthTab(tab) {
    $('#loginForm').hidden = tab !== 'login';
    $('#registerForm').hidden = tab !== 'register';
    $('#authTitle').textContent = tab === 'register' ? '创建账号' : '欢迎回来';
    $$('#authTabs .segmented-btn').forEach((b) => b.classList.toggle('is-active', b.dataset.authTab === tab));
    $('#loginError').hidden = true;
    $('#registerError').hidden = true;
  }

  function submitLogin(e) {
    e.preventDefault();
    const username = $('#loginUser').value.trim();
    const pwd = $('#loginPwd').value;
    const err = $('#loginError');
    err.hidden = true;

    if (!username || !pwd) { showError(err, '请输入用户名和密码'); return; }

    const user = getUsers().find((u) => u.usernameLower === username.toLowerCase());
    if (!user || user.password !== hashPwd(pwd)) {
      showError(err, '用户名或密码不正确');
      return;
    }

    setSession(user.id);
    closeAuth();
    renderAll();
    toast('欢迎回来，' + user.username, 'success');
    if (user.role === 'admin') switchView('admin');
  }

  function submitRegister(e) {
    e.preventDefault();
    const username = $('#regUser').value.trim();
    const pwd = $('#regPwd').value;
    const pwd2 = $('#regPwd2').value;
    const err = $('#registerError');
    err.hidden = true;

    if (!/^[\w\u4e00-\u9fa5]{3,16}$/.test(username)) {
      showError(err, '用户名需为 3-16 位字母、数字、下划线或中文');
      return;
    }
    if (pwd.length < 6) { showError(err, '密码至少 6 位'); return; }
    if (pwd !== pwd2) { showError(err, '两次输入的密码不一致'); return; }

    const users = getUsers();
    if (users.some((u) => u.usernameLower === username.toLowerCase())) {
      showError(err, '该用户名已被注册，换一个试试');
      return;
    }

    const user = {
      id: uid('u'),
      username,
      usernameLower: username.toLowerCase(),
      password: hashPwd(pwd),
      role: 'user',
      createdAt: new Date().toISOString()
    };
    users.push(user);
    if (!save(KEYS.users, users)) return;

    setSession(user.id);
    closeAuth();
    renderAll();
    toast('注册成功，已自动登录', 'success');
  }

  function showError(el, msg) {
    el.textContent = msg;
    el.hidden = false;
  }

  /* ---------------- Toast ---------------- */
  function toast(message, type, duration) {
    const wrap = $('#toastWrap');
    const el = document.createElement('div');
    el.className = 'toast' + (type ? ' is-' + type : '');
    el.innerHTML = '<span class="dot"></span><span>' + escapeHtml(message) + '</span>';
    wrap.appendChild(el);

    const ms = duration || 2600;
    setTimeout(() => {
      el.classList.add('is-out');
      setTimeout(() => el.remove(), 260);
    }, ms);
  }

  /* ---------------- 全量渲染 ---------------- */
  function renderAll() {
    renderAuthArea();
    renderStats();
    renderCategoryOptions();
    renderLibrary();
    renderMyDownloads();
    renderFeedbackOptions();
    renderMyFeedback();
    renderAdmin();

    $('#heroAuthBtn').textContent = currentUser() ? '提交反馈' : '登录 / 注册';
  }

  /* ---------------- 事件绑定 ---------------- */
  function bindEvents() {
    $$('.nav-tab').forEach((btn) => {
      btn.addEventListener('click', () => switchView(btn.dataset.view));
    });

    $('.brand').addEventListener('click', (e) => {
      e.preventDefault();
      switchView('library');
    });

    $('#heroBrowseBtn').addEventListener('click', () => {
      switchView('library');
      $('#pdfGrid').scrollIntoView({ behavior: 'smooth', block: 'start' });
    });

    $('#heroAuthBtn').addEventListener('click', () => {
      if (currentUser()) switchView('feedback');
      else openAuth('login');
    });

    $('#goLibraryBtn').addEventListener('click', () => switchView('library'));

    $('#searchInput').addEventListener('input', renderLibrary);
    $('#categoryFilter').addEventListener('change', renderLibrary);

    bindStars();
    $('#feedbackForm').addEventListener('submit', submitFeedback);

    $('#fbContent').addEventListener('input', () => {
      $('#fbCount').textContent = String($('#fbContent').value.length);
    });

    $('#adminUserForm').addEventListener('submit', submitAddUser);

    $('#btnResetDemo').addEventListener('click', () => {
      if (!isAdmin()) { toast('仅管理员可重置数据', 'error'); return; }
      if (!window.confirm('重置会清空所有账号、PDF、下载记录和反馈，恢复初始演示数据。确定继续吗？')) return;
      Object.values(KEYS).forEach((k) => localStorage.removeItem(k));
      seedData();
      clearSession();
      renderAll();
      switchView('library');
      toast('演示数据已重置，请用 admin / admin123 或 user / user123 登录', 'success', 3600);
    });

    // 弹窗
    $$('[data-close-modal]').forEach((el) => el.addEventListener('click', closeAuth));
    $$('[data-auth-tab]').forEach((el) => {
      el.addEventListener('click', () => switchAuthTab(el.dataset.authTab));
    });
    $('#loginForm').addEventListener('submit', submitLogin);
    $('#registerForm').addEventListener('submit', submitRegister);

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !$('#authModal').hidden) closeAuth();
    });

    // 点击遮罩关闭（点击卡片内部不关闭）
    $('#authModal .modal-backdrop').addEventListener('click', closeAuth);
  }

  /* ---------------- 启动 ---------------- */
  function init() {
    seedData();
    bindEvents();
    renderAll();
    switchView('library');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
