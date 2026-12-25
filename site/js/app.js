/* 万卷书库 前端：纯静态、hash 路由、零依赖 */
(function () {
  'use strict';

  var DATA = './data/';
  var PAGE_SIZE = 25;
  var AI_LABEL = { yes: 'AI 标注', suspected: '疑似 AI', no: '判非 AI', unknown: 'AI 未判定' };
  var AI_CLASS = { yes: 'ai-yes', suspected: 'ai-suspected', no: 'ai-no', unknown: 'ai-unknown' };
  var AI_DESC = {
    yes: '来源方明确标注（平台标签 / 作者自述 / 页面文本含 AI 字样）',
    suspected: '模型对简介抽样打分 ≥ 0.75，属间接证据',
    no: '模型对简介抽样打分 ≤ 0.25，不代表全书一定非 AI',
    unknown: '来源站未标注，且未经过模型打分'
  };
  var WORD_RANGES = [
    ['', '全部字数'], ['0-30', '30万以下'], ['30-50', '30–50万'], ['50-100', '50–100万'],
    ['100-200', '100–200万'], ['200-', '200万以上']
  ];

  var state = { meta: null, cat: {}, all: null, search: null, rank: null, detail: {} };
  var $ = function (sel, el) { return (el || document).querySelector(sel); };

  // ---------- 工具 ----------
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function escRe(s) { return String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
  function fmtWords(w) {
    if (!w && w !== 0) return '—';
    if (w >= 10000) return (w / 10000).toFixed(1).replace(/\.0$/, '') + '万字';
    return w + '字';
  }
  function fmtDate(d) { return d ? String(d).slice(0, 10) : '—'; }
  function tagSt(st) {
    var cls = st === '完结' ? 'st-done' : (st === '连载' ? 'st-ing' : '');
    return '<span class="tag ' + cls + '">' + esc(st || '未知') + '</span>';
  }
  function tagAi(ai) {
    return '<span class="tag ' + (AI_CLASS[ai] || 'ai-unknown') + '">' + esc(AI_LABEL[ai] || AI_LABEL.unknown) + '</span>';
  }
  function crc32(str) {
    var c, crc = 0xFFFFFFFF;
    for (var i = 0; i < str.length; i++) {
      c = (crc ^ str.charCodeAt(i)) & 0xFF;
      for (var k = 0; k < 8; k++) c = c & 1 ? (c >>> 1) ^ 0xEDB88320 : c >>> 1;
      crc = (crc >>> 8) ^ c;
    }
    return (crc ^ 0xFFFFFFFF) >>> 0;
  }

  // ---------- 数据加载 ----------
  function fetchJSON(path) {
    return fetch(DATA + path, { cache: 'no-cache' }).then(function (r) {
      if (!r.ok) throw new Error(path + ' HTTP ' + r.status);
      return r.json();
    });
  }
  function getMeta() {
    if (!state.meta) state.meta = fetchJSON('meta.json');
    return state.meta;
  }
  function getCat(key) {
    if (!state.cat[key]) state.cat[key] = fetchJSON('c/' + key + '.json');
    return state.cat[key];
  }
  function getAll() {
    if (!state.all) {
      state.all = getMeta().then(function (meta) {
        return Promise.all(meta.categories.map(function (c) { return getCat(c.key); })).then(function (parts) {
          var out = [];
          parts.forEach(function (p) { out = out.concat(p); });
          return out;
        });
      });
    }
    return state.all;
  }
  function getSearch() {
    if (!state.search) {
      state.search = getMeta().then(function (meta) {
        var n = meta.shards.search, reqs = [];
        for (var i = 0; i < n; i++) reqs.push(fetchJSON('s/' + i + '.json'));
        return Promise.all(reqs).then(function (parts) {
          var out = [];
          parts.forEach(function (p) { out = out.concat(p); });
          return out;
        });
      });
    }
    return state.search;
  }
  function getRank() {
    if (!state.rank) state.rank = fetchJSON('r/rank.json');
    return state.rank;
  }
  function getBook(id) {
    return getMeta().then(function (meta) {
      var b = crc32(id) % meta.shards.detail;
      if (!state.detail[b]) state.detail[b] = fetchJSON('d/' + b + '.json');
      return state.detail[b].then(function (bucket) { return bucket[id] || null; });
    });
  }

  // ---------- 路由 ----------
  function parseHash() {
    var h = location.hash.replace(/^#\/?/, '');
    var qi = h.indexOf('?'), qstr = '';
    if (qi >= 0) { qstr = h.slice(qi + 1); h = h.slice(0, qi); }
    var parts = h.split('/').filter(Boolean).map(function (x) { try { return decodeURIComponent(x); } catch (e) { return x; } });
    return { parts: parts, q: new URLSearchParams(qstr) };
  }
  function setQuery(path, params) {
    var usp = new URLSearchParams();
    Object.keys(params).forEach(function (k) { if (params[k] !== '' && params[k] != null) usp.set(k, params[k]); });
    var s = usp.toString();
    location.hash = '#/' + path + (s ? '?' + s : '');
  }
  function crumb(items) {
    $('#crumb').innerHTML = items.map(function (it, i) {
      var sep = i ? '<span class="sep">&gt;</span>' : '';
      return sep + (it.href ? '<a href="' + it.href + '">' + esc(it.text) + '</a>' : '<span>' + esc(it.text) + '</span>');
    }).join('');
  }

  // ---------- 左侧栏 ----------
  function renderLeft(meta, active) {
    var groups = { '男生': [], '女生': [], '综合': [] };
    meta.categories.forEach(function (c) { (groups[c.channel] || groups['综合']).push(c); });
    function linkHtml(c) {
      var on = active.cat === c.key ? ' class="on"' : '';
      return '<a href="#/c/' + esc(c.key) + '"' + on + '><span>' + esc(c.name) + '</span><em>' + c.count + '</em></a>';
    }
    var html = '<div class="box"><div class="boxtitle"><span>作品分类</span></div><div class="boxbody">';
    html += '<div class="side-cats" style="margin-bottom:4px"><a href="#/c/all" class="' + (active.cat === 'all' ? 'on' : '') + '" style="width:100%"><span><b>全部作品</b></span><em>' + meta.total + '</em></a></div>';
    ['男生', '女生', '综合'].forEach(function (ch) {
      if (!groups[ch].length) return;
      html += '<div class="side-sub"><h4>' + ch + '频道</h4><div class="side-cats">' + groups[ch].map(linkHtml).join('') + '</div></div>';
    });
    html += '</div></div>';

    html += '<div class="box"><div class="boxtitle"><span>来源站点</span></div><div class="boxbody"><div class="side-sites">';
    html += '<a href="#/c/all"><span>全部来源</span><em>' + meta.total + '</em></a>';
    meta.sites.forEach(function (s) {
      html += '<a href="#/c/all?site=' + esc(s.key) + '"><span>' + esc(s.name) + '</span><em>' + s.count + '</em></a>';
    });
    html += '</div></div></div>';
    $('#col-left').innerHTML = html;
  }

  // ---------- 右侧栏 ----------
  function renderRight(meta) {
    var html = '';
    html += '<div class="box"><div class="boxtitle"><span>排行榜</span><a class="more" href="#/rank">全部</a></div><div class="boxbody">';
    html += '<div class="rank-tabs" id="rank-tabs">' +
      '<button data-rk="latest" class="on">更新</button><button data-rk="words">字数</button>' +
      '<button data-rk="score">评分</button><button data-rk="new">入库</button></div>';
    html += '<ol class="rank-list" id="rank-list"><li class="loading">加载中…</li></ol></div></div>';

    var ai = meta.ai_counts;
    html += '<div class="box"><div class="boxtitle"><span>AI 标注分布</span></div><div class="boxbody" style="font-size:12px;line-height:2">' +
      '<div>' + tagAi('yes') + ' 标注 ' + ai.yes + '</div>' +
      '<div>' + tagAi('suspected') + ' 疑似 ' + ai.suspected + '</div>' +
      '<div>' + tagAi('no') + ' 判非 ' + ai.no + '</div>' +
      '<div>' + tagAi('unknown') + ' 未判定 ' + ai.unknown + '</div>' +
      '<div style="margin-top:4px"><a href="#/about">判定口径说明 &raquo;</a></div></div></div>';

    html += '<div class="box"><div class="boxtitle"><span>数据说明</span></div><div class="boxbody" style="font-size:12px;color:#6b7684;line-height:1.9">' +
      '收录 <b>' + meta.total + '</b> 部作品<br>来自 <b>' + meta.sites.length + '</b> 个站点<br>' +
      '数据构建于 ' + esc(fmtDate(meta.built_at)) + '<br>本站只存书目与原文外链，不存正文。</div></div>';
    $('#col-right').innerHTML = html;

    var cur = 'latest';
    function drawRanks() {
      getRank().then(function (rank) {
        var list = rank[cur] || [];
        var ol = $('#rank-list');
        if (!ol) return;
        if (!list.length) { ol.innerHTML = '<li class="loading">暂无数据</li>'; return; }
        ol.innerHTML = list.slice(0, 15).map(function (b, i) {
          return '<li><span class="rk">' + (i + 1) + '</span><span class="rk-name"><a href="#/book/' + encodeURIComponent(b.i) + '" title="' + esc(b.t) + '">' + esc(b.t) + '</a>' +
            '<span class="rk-sub">' + esc(b.a) + ' · ' + esc(b.sn) + (cur === 'words' ? ' · ' + fmtWords(b.w) : (cur === 'score' ? ' · ' + b.r + '分' : '')) + '</span></span></li>';
        }).join('');
      }).catch(function () { var ol = $('#rank-list'); if (ol) ol.innerHTML = '<li class="loading">加载失败</li>'; });
    }
    var tabs = $('#rank-tabs');
    if (tabs) {
      tabs.addEventListener('click', function (e) {
        var btn = e.target.closest('button[data-rk]');
        if (!btn) return;
        cur = btn.getAttribute('data-rk');
        Array.prototype.forEach.call(tabs.children, function (b) { b.classList.toggle('on', b === btn); });
        drawRanks();
      });
    }
    drawRanks();
  }

  // ---------- 列表渲染 ----------
  function bookRows(list) {
    return list.map(function (b) {
      return '<tr>' +
        '<td class="col-name"><span class="book-name"><a href="#/book/' + encodeURIComponent(b.i) + '">' + esc(b.t) + '</a></span> ' + (b.ai !== 'unknown' ? tagAi(b.ai) : '') +
        (b.x ? '<span class="book-syn" title="' + esc(b.x) + '">' + esc(b.x) + '</span>' : '') + '</td>' +
        '<td class="col-cat"><a href="#/c/' + esc(b.k) + '">' + esc(b.c) + '</a></td>' +
        '<td class="col-author"><a href="#/search?q=' + encodeURIComponent(b.a) + '">' + esc(b.a) + '</a></td>' +
        '<td class="col-site">' + esc(b.sn) + '</td>' +
        '<td class="col-words">' + fmtWords(b.w) + '</td>' +
        '<td class="col-date">' + fmtDate(b.d) + '</td>' +
        '<td class="col-status">' + tagSt(b.st) + '</td>' +
        '</tr>';
    }).join('');
  }
  function bookTable(list) {
    return '<table class="booklist"><thead><tr>' +
      '<th class="col-name">作品名称</th><th class="col-cat">分类</th><th class="col-author">作者</th>' +
      '<th class="col-site">来源</th><th class="col-words">字数</th><th class="col-date">更新</th><th class="col-status">状态</th>' +
      '</tr></thead><tbody>' + bookRows(list) + '</tbody></table>';
  }
  function pagerHtml(total, page, path, q) {
    var pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
    if (pages <= 1) return '<div class="pager"><span class="pinfo">共 ' + total + ' 条</span></div>';
    function href(p) {
      var o = {}; q.forEach(function (v, k) { o[k] = v; }); o.page = p > 1 ? p : '';
      var usp = new URLSearchParams();
      Object.keys(o).forEach(function (k) { if (o[k] !== '' && o[k] != null) usp.set(k, o[k]); });
      var s = usp.toString();
      return '#/' + path + (s ? '?' + s : '');
    }
    var html = '<div class="pager">';
    html += page > 1 ? '<a href="' + href(page - 1) + '">上一页</a>' : '<span class="dis">上一页</span>';
    var start = Math.max(1, page - 3), end = Math.min(pages, page + 3);
    if (start > 1) html += '<a href="' + href(1) + '">1</a>' + (start > 2 ? '<span class="dis">…</span>' : '');
    for (var p = start; p <= end; p++) {
      html += p === page ? '<span class="cur">' + p + '</span>' : '<a href="' + href(p) + '">' + p + '</a>';
    }
    if (end < pages) html += (end < pages - 1 ? '<span class="dis">…</span>' : '') + '<a href="' + href(pages) + '">' + pages + '</a>';
    html += page < pages ? '<a href="' + href(page + 1) + '">下一页</a>' : '<span class="dis">下一页</span>';
    html += '<span class="pinfo">第 ' + page + ' / ' + pages + ' 页 · 共 ' + total + ' 条</span></div>';
    return html;
  }

  // ---------- 筛选 ----------
  function applyFilters(list, q) {
    var out = list;
    var ch = q.get('ch'), site = q.get('site'), st = q.get('st'), ai = q.get('ai'), w = q.get('w'), yr = q.get('yr'), sort = q.get('sort') || 'latest';
    if (ch) out = out.filter(function (r) { return r.ch === ch || r.ch === '综合'; });
    if (site) out = out.filter(function (r) { return r.s === site; });
    if (st) out = out.filter(function (r) { return r.st === st; });
    if (ai) out = out.filter(function (r) { return r.ai === ai; });
    if (w) {
      var seg = w.split('-'), lo = Number(seg[0]) * 10000, hi = seg[1] ? Number(seg[1]) * 10000 : Infinity;
      out = out.filter(function (r) { return r.w != null && r.w >= lo && r.w < hi; });
    }
    if (yr) {
      if (yr.slice(-1) === '-') { var y0 = yr.slice(0, -1); out = out.filter(function (r) { return r.d && r.d.slice(0, 4) < y0; }); }
      else out = out.filter(function (r) { return r.d && r.d.slice(0, 4) === yr; });
    }
    out = out.slice();
    if (sort === 'words') out.sort(function (a, b) { return (b.w || 0) - (a.w || 0); });
    else if (sort === 'score') out.sort(function (a, b) { return (b.r || -1) - (a.r || -1); });
    else out.sort(function (a, b) { return String(b.d || '').localeCompare(String(a.d || '')); });
    return out;
  }
  function selectHtml(name, label, options, cur) {
    return '<span class="f"><label>' + label + '</label><select data-filter="' + name + '">' +
      options.map(function (o) {
        return '<option value="' + esc(o[0]) + '"' + (String(o[0]) === String(cur || '') ? ' selected' : '') + '>' + esc(o[1]) + '</option>';
      }).join('') + '</select></span>';
  }
  function bindFilters(path, q) {
    var box = $('#filters');
    if (!box) return;
    box.addEventListener('change', function (e) {
      var sel = e.target.closest('select[data-filter]');
      if (!sel) return;
      var params = {};
      q.forEach(function (v, k) { if (k !== 'page') params[k] = v; });
      params[sel.getAttribute('data-filter')] = sel.value;
      setQuery(path, params);
    });
  }

  // ---------- 页面：首页 ----------
  function renderHome() {
    crumb([{ text: '首页' }]);
    return Promise.all([getMeta(), getAll()]).then(function (res) {
      var meta = res[0], all = res[1];
      var cats = meta.categories;
      var html = '<div class="box"><div class="boxtitle"><span>频道分类</span><span class="more">按内容类别索引</span></div><div class="boxbody">' +
        '<div class="cat-grid">' + cats.map(function (c) {
          return '<a href="#/c/' + esc(c.key) + '">' + esc(c.name) + '<em>' + c.count + ' 部</em></a>';
        }).join('') + '</div></div></div>';

      var latest = applyFilters(all, new URLSearchParams('sort=latest')).slice(0, PAGE_SIZE);
      html += '<div class="box"><div class="boxtitle"><span>最新更新</span><span class="more"><a href="#/c/all">查看全部 ' + meta.total + ' 部 &raquo;</a></span></div>' +
        bookTable(latest) + '</div>';
      $('#center').innerHTML = html;
    });
  }

  // ---------- 页面：分类 / 全部 ----------
  function renderCategory(parts, q) {
    var catKey = parts[1] || 'all';
    return Promise.all([getMeta(), catKey === 'all' ? getAll() : getCat(catKey)]).then(function (res) {
      var meta = res[0], list = res[1];
      var cat = null;
      for (var i = 0; i < meta.categories.length; i++) if (meta.categories[i].key === catKey) cat = meta.categories[i];
      if (catKey !== 'all' && !cat) { $('#center').innerHTML = '<div class="box"><div class="boxbody empty">没有这个分类。</div></div>'; return; }

      var title = cat ? cat.name : '全部作品';
      if (catKey === 'all' && q.get('site')) {
        meta.sites.forEach(function (s) { if (s.key === q.get('site')) title = s.name + ' · 全部作品'; });
      }
      if (catKey === 'all' && q.get('ch')) title = q.get('ch') + '频道 · 全部作品';

      var filtered = applyFilters(list, q);
      var page = Math.max(1, parseInt(q.get('page') || '1', 10) || 1);
      var pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
      if (page > pages) page = pages;
      var rows = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

      var cr = [{ text: '首页', href: '#/' }];
      if (catKey !== 'all') cr.push({ text: '全部作品', href: '#/c/all' });
      cr.push({ text: title });
      crumb(cr);

      var yearOpts = [['', '全部年份']];
      var curYear = new Date().getFullYear();
      for (var y = curYear; y >= curYear - 4; y--) yearOpts.push([String(y), y + '年']);
      yearOpts.push([(curYear - 4) + '-', (curYear - 5) + '年及更早']);

      var html = '<div class="box"><div class="boxbody" style="padding-bottom:2px">' +
        '<div class="list-head"><h1>' + esc(title) + '</h1><span class="count">共 ' + filtered.length + ' 部' + (list.length !== filtered.length ? '（原始 ' + list.length + ' 部）' : '') + '</span></div>' +
        '<div class="filters" id="filters">';
      if (catKey === 'all') {
        html += selectHtml('ch', '频道', [['', '全部频道'], ['男生', '男生频道'], ['女生', '女生频道']], q.get('ch'));
      }
      html += selectHtml('st', '状态', [['', '全部状态'], ['完结', '完结'], ['连载', '连载'], ['未知', '未知']], q.get('st'));
      html += selectHtml('site', '来源', [['', '全部来源']].concat(meta.sites.map(function (s) { return [s.key, s.name]; })), q.get('site'));
      html += selectHtml('w', '字数', WORD_RANGES, q.get('w'));
      html += selectHtml('yr', '更新年份', yearOpts, q.get('yr'));
      html += selectHtml('ai', 'AI 标注', [['', '全部'], ['yes', '已标注（AI）'], ['suspected', '疑似 AI'], ['no', '判非 AI'], ['unknown', '未判定']], q.get('ai'));
      html += selectHtml('sort', '排序', [['latest', '最近更新'], ['words', '字数从多到少'], ['score', '评分从高到低']], q.get('sort'));
      html += '<a class="reset" href="#/c/' + esc(catKey) + '">重置条件</a>';
      html += '</div></div>';

      html += rows.length ? bookTable(rows) + '<div class="boxbody">' + pagerHtml(filtered.length, page, 'c/' + catKey, q) + '</div>'
        : '<div class="boxbody empty">没有符合条件的作品，换个筛选条件试试。</div>';
      html += '</div>';

      $('#center').innerHTML = html;
      bindFilters('c/' + catKey, q);
    });
  }

  // ---------- 页面：搜索 ----------
  function renderSearch(parts, q) {
    var kw = (q.get('q') || '').trim();
    crumb([{ text: '首页', href: '#/' }, { text: '搜索结果' }]);
    $('#center').innerHTML = '<div class="box"><div class="boxbody loading">正在检索…</div></div>';
    return Promise.all([getMeta(), getSearch()]).then(function (res) {
      var meta = res[0], entries = res[1];
      if (!kw) {
        $('#center').innerHTML = '<div class="box"><div class="boxbody empty">输入书名、作者或拼音首字母开始搜索。</div></div>';
        return;
      }
      var k = kw.toLowerCase();
      var hits = [];
      entries.forEach(function (e) {
        // e: [id, title, author, py, site_name, category, url, ai]
        var t = e[1].toLowerCase(), a = e[2].toLowerCase(), p = (e[3] || '').toLowerCase();
        var score = -1;
        if (t === k) score = 100;
        else if (t.indexOf(k) === 0) score = 90;
        else if (t.indexOf(k) > 0) score = 70;
        else if (a === k) score = 80;
        else if (a.indexOf(k) <= 0 && a.indexOf(k) >= 0) score = 60;
        else if (p.indexOf(k) === 0) score = 50;
        else if (p.indexOf(k) > 0) score = 30;
        if (score >= 0) hits.push([score, e]);
      });
      hits.sort(function (x, y) { return y[0] - x[0]; });
      var total = hits.length;
      var shown = hits.slice(0, 200);

      function hl(text) {
        var safe = esc(text);
        var re = new RegExp('(' + escRe(esc(kw)) + ')', 'ig');
        return safe.replace(re, '<mark>$1</mark>');
      }
      var html = '<div class="box"><div class="boxbody" style="padding-bottom:2px">' +
        '<div class="list-head"><h1>搜索：' + esc(kw) + '</h1><span class="count">共找到 ' + total + ' 部' + (total > 200 ? '（显示前 200 部）' : '') + '</span></div>' +
        '<div class="search-tips">支持书名、作者名、书名拼音首字母（如 <code>gmzz</code> → 诡秘之主）。结果按匹配程度排序。</div></div>';
      if (!shown.length) {
        html += '<div class="boxbody empty">没有找到相关作品。可以缩短关键词，或只输入书名前两个字试试。</div></div>';
      } else {
        html += '<table class="booklist"><thead><tr><th class="col-name">作品名称</th><th class="col-cat">分类</th><th class="col-author">作者</th><th class="col-site">来源</th><th class="col-status">AI</th></tr></thead><tbody>' +
          shown.map(function (h) {
            var e = h[1];
            return '<tr><td class="col-name"><span class="book-name"><a href="#/book/' + encodeURIComponent(e[0]) + '">' + hl(e[1]) + '</a></span></td>' +
              '<td class="col-cat">' + esc(e[5]) + '</td>' +
              '<td class="col-author"><a href="#/search?q=' + encodeURIComponent(e[2]) + '">' + hl(e[2]) + '</a></td>' +
              '<td class="col-site">' + esc(e[4]) + '</td>' +
              '<td class="col-status">' + (e[7] !== 'unknown' ? tagAi(e[7]) : '<span class="tag ai-unknown">未判定</span>') + '</td></tr>';
          }).join('') + '</tbody></table></div>';
      }
      $('#center').innerHTML = html;
    });
  }

  // ---------- 页面：排行榜 ----------
  function renderRank() {
    crumb([{ text: '首页', href: '#/' }, { text: '排行榜' }]);
    return getMeta().then(function (meta) {
      $('#center').innerHTML = '<div class="box"><div class="boxtitle"><span>排行榜</span></div><div class="boxbody" id="rank-full"><div class="loading">加载中…</div></div></div>';
      var defs = [
        ['latest', '最近更新榜', function (b) { return '更新 ' + fmtDate(b.d); }],
        ['words', '字数榜', function (b) { return fmtWords(b.w); }],
        ['score', '评分榜', function (b) { return b.r + ' 分'; }],
        ['new', '最新入库', function (b) { return b.sn; }]
      ];
      return Promise.all([getRank()].concat(defs.map(function (d) { return Promise.resolve(d); }))).then(function (r) {
        var rank = r[0];
        var tabs = '<div class="rank-tabs" id="rank-full-tabs">' + defs.map(function (d, i) {
          return '<button data-i="' + i + '"' + (i === 0 ? ' class="on"' : '') + '>' + d[1] + '</button>';
        }).join('') + '</div>';
        function draw(i) {
          var d = defs[i], list = rank[d[0]] || [];
          $('#rank-full').innerHTML = tabs + '<table class="booklist"><thead><tr><th style="width:44px">排名</th><th class="col-name">作品名称</th><th class="col-cat">分类</th><th class="col-author">作者</th><th class="col-site">来源</th><th class="col-words">数据</th></tr></thead><tbody>' +
            list.map(function (b, idx) {
              return '<tr><td><b style="font-family:Georgia,serif;color:' + (idx < 3 ? '#d9534f' : '#9aa3b0') + '">' + (idx + 1) + '</b></td>' +
                '<td class="col-name"><span class="book-name"><a href="#/book/' + encodeURIComponent(b.i) + '">' + esc(b.t) + '</a></span> ' + (b.ai !== 'unknown' ? tagAi(b.ai) : '') + '</td>' +
                '<td class="col-cat"><a href="#/c/' + esc(b.k) + '">' + esc(b.c) + '</a></td>' +
                '<td class="col-author">' + esc(b.a) + '</td><td class="col-site">' + esc(b.sn) + '</td>' +
                '<td class="col-words">' + esc(d[2](b)) + '</td></tr>';
            }).join('') + '</tbody></table>';
          var t = $('#rank-full-tabs');
          Array.prototype.forEach.call(t.children, function (btn) { btn.classList.toggle('on', Number(btn.getAttribute('data-i')) === i); });
          t.addEventListener('click', function (e) {
            var btn = e.target.closest('button[data-i]');
            if (btn) draw(Number(btn.getAttribute('data-i')));
          });
        }
        draw(0);
      });
    });
  }

  // ---------- 页面：详情 ----------
  function renderBook(parts) {
    var id = parts[1] || '';
    crumb([{ text: '首页', href: '#/' }, { text: '作品详情' }]);
    $('#center').innerHTML = '<div class="box"><div class="boxbody loading">加载中…</div></div>';
    return Promise.all([getMeta(), getBook(id)]).then(function (res) {
      var meta = res[0], r = res[1];
      if (!r) { $('#center').innerHTML = '<div class="box"><div class="boxbody empty">没有找到这部作品（可能未收录）。</div></div>'; return; }
      crumb([{ text: '首页', href: '#/' }, { text: r.category, href: '#/c/' + r.category_key }, { text: r.title }]);
      var ai = r.ai || { flag: 'unknown' };
      var aiHtml = '<div class="notice"><strong>AI 判定：</strong>' + tagAi(ai.flag) + ' ' + esc(AI_DESC[ai.flag] || '') + '<br>' +
        '<strong>判定依据：</strong>' + esc(ai.evidence || '无（来源站未标注 AI，且未做模型抽样打分）') + '<br>' +
        '<span style="color:#8a7850">说明：这是对书名、标签、简介等公开文本做的间接判断，不能作为全书是否由 AI 写作的定论。详见 <a href="#/about">AI 标注说明</a>。</span></div>';

      var html = '<div class="box"><div class="boxbody">';
      html += '<div class="book-head"><h1>' + esc(r.title) + '</h1><div class="sub">' +
        '<span class="author"><a href="#/search?q=' + encodeURIComponent(r.author) + '">' + esc(r.author) + '</a></span>' +
        '<span>·</span><a href="#/c/' + esc(r.category_key) + '">' + esc(r.category) + '</a>' +
        '<span>·</span>' + tagSt(r.status) + ' ' + tagAi(ai.flag) +
        '</div></div>';

      html += '<table class="meta-table">' +
        '<tr><td class="k">书名</td><td>' + esc(r.title) + '</td><td class="k">作者</td><td>' + esc(r.author) + '</td></tr>' +
        '<tr><td class="k">来源站点</td><td>' + esc(r.site_name) + '</td><td class="k">原站分类</td><td>' + esc(r.category_raw || '—') + (r.subcategory && r.subcategory !== r.category_raw ? ' / ' + esc(r.subcategory) : '') + '</td></tr>' +
        '<tr><td class="k">本站分类</td><td>' + esc(r.category) + '（' + esc(r.channel) + '）</td><td class="k">状态</td><td>' + esc(r.status) + '</td></tr>' +
        '<tr><td class="k">字数</td><td>' + fmtWords(r.word_count) + '</td><td class="k">评分</td><td>' + (r.score != null ? esc(r.score) + ' 分' : '—') + '</td></tr>' +
        '<tr><td class="k">最近更新</td><td>' + fmtDate(r.updated_at) + '</td><td class="k">首次收录</td><td>' + fmtDate(r.crawled_at) + '</td></tr>' +
        '<tr><td class="k">拼音缩写</td><td>' + esc(r.py || '—') + '</td><td class="k">书目编号</td><td>' + esc(r.id) + '</td></tr>' +
        '</table>';

      html += '<div class="section-title">内容简介</div><p class="synopsis">' + (r.synopsis ? esc(r.synopsis) : '原站未提供简介。') + '</p>';

      html += '<div class="section-title">AI 判定</div>' + aiHtml;

      html += '<div class="section-title">阅读</div><a class="btn-read" href="' + esc(r.url) + '" target="_blank" rel="noopener noreferrer nofollow">去原站阅读 &raquo;</a>' +
        '<span style="margin-left:10px;font-size:12px;color:#8a93a0">本站不存储正文，点击将跳转到 ' + esc(r.site_name) + ' 官方页面</span>';

      html += '<div class="section-title">同分类作品</div><div id="rel-box" class="loading">加载中…</div>';
      html += '</div></div>';
      $('#center').innerHTML = html;

      return getCat(r.category_key).then(function (list) {
        var rel = list.filter(function (x) { return x.i !== r.id; }).slice(0, 8);
        var box = $('#rel-box');
        if (!box) return;
        if (!rel.length) { box.innerHTML = '<div class="empty">暂无</div>'; return; }
        box.className = '';
        box.innerHTML = '<ul class="rel-list">' + rel.map(function (b) {
          return '<li><a href="#/book/' + encodeURIComponent(b.i) + '">' + esc(b.t) + '</a><span class="r-author">' + esc(b.a) + '</span></li>';
        }).join('') + '</ul>';
      });
    });
  }

  // ---------- 页面：说明 ----------
  function renderAbout() {
    crumb([{ text: '首页', href: '#/' }, { text: '收录说明' }]);
    return getMeta().then(function (meta) {
      var ai = meta.ai_counts;
      var html = '<div class="box"><div class="boxbody about">';
      html += '<h2 style="margin-top:6px">这是什么站</h2>' +
        '<p>万卷书库是一个<b>小说书目索引站</b>：把各家小说网站公开的书目信息（书名、作者、分类、字数、状态、简介、更新日期）聚合到一起，按老式门户站的方式分类、排行、检索。' +
        '<b>本站不存储任何小说正文</b>，每本书只保留一条指向原站页面的链接，阅读请点击「去原站阅读」。</p>';
      html += '<div class="stat-grid">' +
        '<div class="st"><b>' + meta.total + '</b><span>收录书目</span></div>' +
        '<div class="st"><b>' + meta.sites.length + '</b><span>来源站点</span></div>' +
        '<div class="st"><b>' + meta.categories.length + '</b><span>统一分类</span></div>' +
        '<div class="st"><b>' + esc(fmtDate(meta.built_at)) + '</b><span>数据构建</span></div></div>';

      html += '<h2>收录了哪些站</h2><table><tr><th>站点</th><th>书目数</th></tr>' +
        meta.sites.map(function (s) { return '<tr><td>' + esc(s.name) + '（' + esc(s.key) + '）</td><td>' + s.count + '</td></tr>'; }).join('') +
        '<tr><td>番茄小说、晋江文学城、纵横中文网、17K小说网、飞卢小说网</td><td>待适配（反爬 / 字体混淆 / 页面结构变动）</td></tr></table>';

      html += '<h2>字段口径</h2><table><tr><th>字段</th><th>说明</th></tr>' +
        '<tr><td>分类</td><td>本站统一分类（玄幻 / 仙侠 / 都市 / 古代言情 …），由各站原始分类映射而来，原站分类保留在详情页</td></tr>' +
        '<tr><td>字数</td><td>原站列表或详情页标注的字数，换算成整数；「万字」按 ×10000 取整</td></tr>' +
        '<tr><td>状态</td><td>完结 / 连载 / 未知（原站未标明时记为未知）</td></tr>' +
        '<tr><td>最近更新</td><td>原站标注的最后更新时间，未标注则为空，筛选「更新年份」时不计入</td></tr>' +
        '<tr><td>评分</td><td>仅在原站提供评分时存在（如 SF 轻小说），其余为空，评分榜只排有评分的书</td></tr>' +
        '<tr><td>简介</td><td>原站公开简介，截断到 500 字以内</td></tr></table>';

      html += '<h2 id="ai">AI 标注说明</h2>' +
        '<p>没有任何方法能仅凭书名和简介断定一本书是不是 AI 写的。本站把「是否 AI」拆成四级，并把依据写在详情页：</p>' +
        '<table><tr><th>标记</th><th>含义</th><th>数量</th></tr>' +
        '<tr><td>' + tagAi('yes') + '</td><td>来源方明确标注：平台标签 / 作者自述 / 页面文本含「AI 生成、AI 创作、AIGC」等字样</td><td>' + ai.yes + '</td></tr>' +
        '<tr><td>' + tagAi('suspected') + '</td><td>模型对「书名 + 简介」抽样打分 ≥ 0.75，属间接证据</td><td>' + ai.suspected + '</td></tr>' +
        '<tr><td>' + tagAi('no') + '</td><td>模型抽样打分 ≤ 0.25；只说明简介不像 AI 文案，不代表全书一定非 AI</td><td>' + ai.no + '</td></tr>' +
        '<tr><td>' + tagAi('unknown') + '</td><td>来源站未标注，且未经过模型打分</td><td>' + ai.unknown + '</td></tr></table>' +
        '<p>模型打分的实现：<code>crawler/ai_score.py</code>，使用 OpenAI 兼容接口对简介做 0–1 概率打分，结果缓存在 <code>data/ai_scores.json</code>；' +
        '未配置 <code>AI_SCORING_API_KEY</code> 时不打分，所有条目保持「未判定」。打分处于 0.25–0.75 灰区的一律记为未判定。</p>';

      html += '<h2>页面皮肤</h2><p>站点提供两套皮肤，点右上角「换新版皮肤 / 换回古早皮肤」切换，选择会记在浏览器本地：' +
        '<b>古早门户风</b>（默认）是藏蓝头图、米白纸底、宋体标题、三栏门户；<b>明快现代风</b>是白底浅蓝、圆角卡片、无衬线标题。' +
        '两套皮肤共用同一套结构：左侧分类导航 → 中间列表筛选 → 详情页 → 跳转原站，动线不变。</p>';

      html += '<h2>抓取与版权</h2><ul>' +
        '<li>只抓取各站公开的<b>列表页与书籍详情页</b>的元数据，不抓取章节正文，不存储封面图。</li>' +
        '<li>遵守 <code>robots.txt</code>，同域名请求间隔不低于 1 秒并带随机抖动，失败退避重试。</li>' +
        '<li>书名、作者、简介等信息的著作权归原网站与作者所有；如有侵权请联系删除对应条目。</li>' +
        '<li>发现失效或错误的条目，欢迎提 Issue 更正。</li></ul>';

      html += '<h2>数据是怎么来的</h2>' +
        '<p>整条流水线在 GitHub Actions 上定时运行：<code>crawler/sites/</code> 下每个站一个适配器 → <code>data/raw/*.jsonl</code> 原始记录 → ' +
        '归一化去重 → 分片输出到 <code>site/data/</code> → GitHub Pages 纯静态托管。新增一个站点只需要加一个适配器文件并登记到注册表。</p>';

      html += '</div></div>';
      $('#center').innerHTML = html;
    });
  }

  // ---------- 皮肤切换（古早门户风 / 明快现代风） ----------
  function currentTheme() {
    return document.documentElement.getAttribute('data-theme') === 'modern' ? 'modern' : 'classic';
  }
  function applyTheme(t, save) {
    if (t === 'modern') document.documentElement.setAttribute('data-theme', 'modern');
    else document.documentElement.removeAttribute('data-theme');
    if (save !== false) { try { localStorage.setItem('wjsk_theme', t); } catch (e) {} }
    var btn = $('#theme-toggle');
    if (btn) {
      btn.textContent = t === 'modern' ? '换回古早皮肤' : '换新版皮肤';
      btn.title = t === 'modern' ? '当前：明快现代风，点击切回古早门户风' : '当前：古早门户风，点击换明快现代风';
    }
  }

  // ---------- 主渲染 ----------
  function render() {
    var r = parseHash();
    var top = r.parts[0] || 'home';
    var metaP = getMeta();
    // 同步导航高亮与搜索框
    var navKey = top === 'home' ? 'home' : top;
    Array.prototype.forEach.call(document.querySelectorAll('#mainnav a'), function (a) {
      a.classList.toggle('active', a.getAttribute('data-nav') === navKey);
    });
    if (top === 'search') $('#search-input').value = r.q.get('q') || '';

    metaP.then(function (meta) {
      var active = {};
      if (top === 'c') active.cat = r.parts[1] || 'all';
      renderLeft(meta, active);
      renderRight(meta);

      var p;
      if (top === 'home') p = renderHome();
      else if (top === 'c') p = renderCategory(r.parts, r.q);
      else if (top === 'search') p = renderSearch(r.parts, r.q);
      else if (top === 'book') p = renderBook(r.parts);
      else if (top === 'rank') p = renderRank();
      else if (top === 'about') p = renderAbout();
      else p = renderHome();
      if (p && p.catch) p.catch(function (e) {
        $('#center').innerHTML = '<div class="box"><div class="boxbody empty">加载失败：' + esc(e.message) + '</div></div>';
      });
    }).catch(function (e) {
      $('#center').innerHTML = '<div class="box"><div class="boxbody empty">数据加载失败：' + esc(e.message) + '（请确认已运行采集与构建脚本）</div></div>';
    });
    window.scrollTo(0, 0);
  }

  function initTop(meta) {
    $('#top-stats').textContent = '共收录 ' + meta.total + ' 部作品 · ' + meta.sites.length + ' 个来源站 · 数据构建于 ' + fmtDate(meta.built_at) + '（UTC）';
    $('#foot-meta').textContent = '数据来源：' + meta.sites.map(function (s) { return s.name; }).join('、') + ' 公开书目页 · 构建时间 ' + meta.built_at;
  }

  applyTheme(currentTheme(), false);
  getMeta().then(function (meta) { initTop(meta); render(); }).catch(function () { render(); });
  window.addEventListener('hashchange', render);
  var themeBtn = $('#theme-toggle');
  if (themeBtn) themeBtn.addEventListener('click', function () {
    applyTheme(currentTheme() === 'modern' ? 'classic' : 'modern');
  });
  $('#search-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var v = $('#search-input').value.trim();
    if (v) location.hash = '#/search?q=' + encodeURIComponent(v);
  });
})();
