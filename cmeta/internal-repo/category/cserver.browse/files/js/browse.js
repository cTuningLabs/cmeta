/* Licensed under the Apache License, Version 2.0. See the COPYRIGHT and LICENSE files in the project root for details.
 *
 * cserver.browse - search, browse and graph the artifacts of every plugged repository.
 *
 * One query drives three views: Search (a list, best matches first), Browse (a sortable table with facets)
 * and Graph (the results joined by their connections). The state lives in the URL, so a view can be shared and
 * a reload reproduces it; the footer shows the same query as a cx command.
 *
 * No third-party libraries: the page works offline, on the engine cserver and on the cTuning.ai site alike.
 */
(function () {
  'use strict';
  var CFG = window.CONFIG || {};
  var root = document.getElementById('cbr');
  if (!root) return;
  function $(id) { return document.getElementById(id); }

  var THEME_KEY = 'cserver.browse.theme';
  var SHARED_THEME = 'cmeta.theme';           // the theme of every page of this server (2026-11-10)
  var VIEWS = ['browse', 'search', 'graph'];
  var GCFG = CFG.graph || {max_nodes: 300, max: 20000, depth_max: 12};

  // The state in the URL: the query, the view, the open artifact, and the graph (focus, depth, nodes, switches:
  // '' = the default, '1' / '0' = set). A bare page opens on Browse: the categories, nothing searched yet.
  // An artifact is named there by its cRef, never by a bare UID (unique only with its category's): the open one is
  // cref=<category UID>::<artifact UID>, a focus the same; st.uid is the page's own handle, resolved by the server.
  // as_at: the day the views are read as of (YYYY-MM-DD); group, open: the Graph's groups and the opened ones;
  // around: what the Graph shows around the artifacts (linked, all; only: a focus alone); full: in the full window.
  var URL_KEYS = ['q', 'repos', 'cats', 'after', 'before', 'sort', 'dir', 'cref', 'file', 'focus', 'depth', 'max_nodes',
                  'categories', 'core', 'isolated', 'neighbors', 'labels', 'links', 'names', 'texts', 'as_at', 'group', 'open', 'around', 'full', 'ways', 'flow', 'slides', 'slide'];
  var st = {view: 'browse', uid: ''};
  URL_KEYS.forEach(function (k) { st[k] = ''; });
  Object.keys(st).forEach(function (k) { if (CFG.state && CFG.state[k]) st[k] = CFG.state[k]; });
  if (VIEWS.indexOf(st.view) < 0) st.view = 'browse';
  if (['only', 'linked', 'all'].indexOf(st.around) < 0) st.around = '';
  if (st.neighbors && st.neighbors !== '0' && !st.around && !st.focus) st.around = 'linked';      // an older address
  st.neighbors = '';
  // the file search's switches (2026-11-12): what the address says, else what this browser chose last
  var FS = CFG.file_search || {};
  ['names', 'texts'].forEach(function (k) {
    if (st[k] === '' && FS.on) { try { st[k] = localStorage.getItem('cbr-files-' + k) === '1' ? '1' : ''; } catch (e) { /* ignore */ } }
    if (st[k] && st[k] !== '1') st[k] = (st[k] === '0' || st[k] === 'no' || st[k] === 'false') ? '' : '1';
  });
  st.offset = 0;
  st.limit = 50;

  var options = null;      // {repos: [[name, n]], cats: [[name, n]], categories: [{alias, n, name, desc, repos}], total, catalog, index}
  var tocFold = {};        // the folded groups of the category index (by their prefix)
  var tocFilter = '';      // what the filter box above the category index holds
  var indexState = null;   // the connection index as the last answer reported it: {ready, links, ...}
  var last = null;         // the last search result
  var lastView = '';       // the tab it was made for (a Browse listing is not a Search result)
  var busyCount = 0;
  var runToken = 0;

  /* ------------------------------------------------------------------ helpers */
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
    });
  }
  function escRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
  function h(tag, attrs) {
    var e = document.createElement(tag);
    var a = attrs || {};
    Object.keys(a).forEach(function (k) {
      if (k === 'class') e.className = a[k];
      else if (k === 'html') e.innerHTML = a[k];
      else e.setAttribute(k, a[k]);
    });
    for (var i = 2; i < arguments.length; i++) {
      var kid = arguments[i];
      if (kid == null || kid === false) continue;
      e.appendChild(typeof kid === 'string' ? document.createTextNode(kid) : kid);
    }
    return e;
  }
  // a box of the editors of tags (the hot tags, the tags of an artifact): Enter keeps what it holds, Esc leaves it
  // (cancel: draws again). 2026-11-17, the user, on Android: "I don't see Enter on the keyboard but sign Right that is
  // not pressing enter" - the phone's keyboard asked for an Enter key (enterkeyhint), keyCode 13 taken for one, and
  // what the box holds kept when it is left (the arrow leaves it)
  function tagBox(value, place, ok, cancel) {
    var inp = h('input', {type: 'text', class: 'cbr-taginput', 'aria-label': place, spellcheck: 'false', placeholder: place,
                          enterkeyhint: 'enter', autocapitalize: 'none', autocomplete: 'off'});
    inp.value = value || '';
    var done = false;
    inp.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done = true; cancel(); }
      else if (e.key === 'Enter' || e.keyCode === 13) { e.preventDefault(); done = true; ok(inp.value); }
    });
    inp.addEventListener('blur', function () {
      if (done || !inp.isConnected || inp.value.trim() === String(value || '').trim()) return;
      done = true;
      ok(inp.value);
    });
    return inp;
  }
  function quoteIf(v) { return /[\s"]/.test(v) ? '"' + v.replace(/"/g, '') + '"' : v; }

  // A location written in a text as {{{<category>::<alias>,<UID>}}}/<path> (how memories, records and docs name a
  // place inside an artifact) becomes a link that opens that artifact here - and that file, when a path follows
  var CREF_RE = /\{\{\{([^{}:]+)::([^{}]+?),([0-9a-fA-F]{16})\}\}\}((?:\/[^\s"'`<>)\]]*)?)/g;
  function withRefs(text) {
    var frag = document.createDocumentFragment(), last = 0, m;
    CREF_RE.lastIndex = 0;
    while ((m = CREF_RE.exec(text))) {
      var rel = m[4].replace(/[.,;:]+$/, '');
      var end = m.index + m[0].length - (m[4].length - rel.length);
      if (m.index > last) frag.appendChild(document.createTextNode(text.slice(last, m.index)));
      frag.appendChild(refLink(m[3].toLowerCase(), rel.replace(/^\/+/, ''), text.slice(m.index, end), m[1], m[2]));
      last = end;
      CREF_RE.lastIndex = end;
    }
    if (last < text.length) frag.appendChild(document.createTextNode(text.slice(last)));
    return frag;
  }
  // The page of one artifact (cserver.cref): /cref/<category>::<alias>,<UID>[/<path>] - the cRef stays in the
  // address bar (a host that serves this page says where its /cref/ is: CFG.cref_url). A row of the search or
  // the table opens it; the graph keeps its side panel and offers it.
  function crefUrl(cat, alias, uid, rel) {
    var u = (CFG.cref_url || ((CFG.url_server || '/') + 'cref/')) + encodeURI(cat + '::' + alias + ',' + uid) +
            (rel ? '/' + rel.split('/').map(encodeURIComponent).join('/') : '');
    // the page of the artifact as at the day this page reads
    return st.as_at ? u + (u.indexOf('?') >= 0 ? '&' : '?') + 'as_at=' + encodeURIComponent(st.as_at) : u;
  }

  // A click that asks for a new tab or window (Ctrl / Cmd / Shift, or the middle button), which a link handles itself
  // (2026-11-11, the user: "I can't use Ctrl-click to open this artifact in a new page")
  function newTabClick(e) { return !!(e.ctrlKey || e.metaKey || e.shiftKey || e.button === 1); }

  // A row that opens an artifact: its name is a real link (Ctrl-click, the middle button and "Open link in new tab"
  // work there), and a click elsewhere on the row does the same - in this tab, or in a new one when asked
  function rowLink(row, url) {
    function go(e) {
      if (e.target.closest('a, button, input, select, textarea')) return;
      if (newTabClick(e)) { e.preventDefault(); window.open(url, '_blank', 'noopener'); }
      else if (e.type === 'click') window.location.href = url;
    }
    row.addEventListener('click', go);
    row.addEventListener('auxclick', function (e) { if (e.button === 1) go(e); });
  }
  // this page with another state (a category, a repository, the graph of one artifact): the same address, new keys
  function pageUrl(changes) {
    var u = new URL(window.location.href);
    URL_KEYS.concat(['view']).forEach(function (k) { u.searchParams.delete(k); });
    Object.keys(changes).forEach(function (k) { if (changes[k]) u.searchParams.set(k, changes[k]); });
    return u.toString();
  }
  function refLink(uid, rel, label, cat, alias) {
    return h('a', {href: crefUrl(cat, alias, uid, rel), class: 'cbr-cref',
                   title: 'open ' + (rel ? rel + ' of ' : '') + (alias || 'this artifact')}, label);
  }
  // how this page names an artifact in its address: <category UID>::<artifact UID>
  function crefOf(catUid, uid) { return catUid ? catUid.toLowerCase() + '::' + uid : uid; }
  // A text block coloured by its kind (js/hl.js, when its name says one) with the cRefs inside as links; a plain
  // text keeps the cRef links alone
  function codePre(text, name) {
    var pre = h('pre', {});
    if (window.cmetaHL && cmetaHL.lang(name)) pre.innerHTML = cmetaHL(text, name, {cref_url: CFG.cref_url || ((CFG.url_server || '/') + 'cref/')});
    else pre.appendChild(withRefs(text));
    return pre;
  }
  function busy(on, what) {
    busyCount = Math.max(0, busyCount + (on ? 1 : -1));
    var b = $('cbr-busy');
    if (on && what) b.querySelector('.what').textContent = what;
    b.hidden = busyCount === 0;
  }
  function showError(msg) {
    var e = $('cbr-error');
    e.textContent = msg || '';
    e.hidden = !msg;
  }
  function apiUrl(action) {
    var u = CFG.api_url || '?';
    var sep = /[?&]$/.test(u) ? '' : (u.indexOf('?') >= 0 ? '&' : '?');
    return u + sep + 'native_action=' + action;
  }
  // what === null: a quiet call (no spinner) - the progress polls
  function call(action, params, what) {
    var quiet = what === null;
    if (!quiet) busy(true, what || 'loading');
    return fetch(apiUrl(action), {method: 'POST', headers: {'Content-Type': 'application/json'},
                                  body: JSON.stringify(params || {})})
      .then(function (res) {
        return res.text().then(function (text) {
          var data;
          try { data = JSON.parse(text); } catch (e) { throw new Error('HTTP ' + res.status + ': ' + text.slice(0, 300)); }
          if (data && data.error) throw new Error(data.error);
          return data;
        });
      })
      .finally(function () { if (!quiet) busy(false); });
  }
  function on(v, dflt) { return v === '' || v == null ? dflt : v !== '0'; }
  function num(n) { return Number(n || 0).toLocaleString('en-US'); }
  function msText(ms) { return ms >= 1000 ? (ms / 1000).toFixed(1) + ' s' : Math.round(ms) + ' ms'; }
  function fmtSize(n) {                  // 1000-based, as every size of cMeta (2026-11-12)
    if (n < 1000) return n + ' B';
    if (n < 1e6) return (n / 1e3).toFixed(n < 1e4 ? 1 : 0) + ' kB';
    if (n < 1e9) return (n / 1e6).toFixed(1) + ' MB';
    return (n / 1e9).toFixed(1) + ' GB';
  }
  function qs(o) {
    return Object.keys(o).filter(function (k) { return o[k] !== '' && o[k] != null; })
      .map(function (k) { return encodeURIComponent(k) + '=' + encodeURIComponent(o[k]); }).join('&');
  }
  function copy(text, btn) {
    function done() { if (btn) { var t = btn.textContent; btn.textContent = 'copied'; setTimeout(function () { btn.textContent = t; }, 1200); } }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done, function () { fallback(); });
    } else fallback();
    function fallback() {
      var ta = h('textarea'); ta.value = text; document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); done(); } catch (e) { /* ignore */ }
      document.body.removeChild(ta);
    }
  }

  /* ------------------------------------------------------------------ state, URL, the query words */
  function params() {
    return {q: st.q, repos: st.repos, cats: st.cats, after: st.after, before: st.before, sort: st.sort, dir: st.dir,
            offset: st.offset, limit: st.limit, names: st.names ? '1' : '', texts: st.texts ? '1' : '',
            as_at: st.as_at, dated: '1'};      // dated: the days of the dated records in view, for the date control
  }
  function cliLine() {
    var s = 'cx cserver.browse query "' + (st.q || '').replace(/"/g, '\\"') + '"';
    ['repos', 'cats', 'after', 'before', 'sort', 'dir'].forEach(function (k) { if (st[k]) s += ' --' + k + '=' + st[k]; });
    if (st.names) s += ' --names';
    if (st.texts) s += ' --texts';
    if (st.as_at) s += ' --as_at=' + st.as_at;
    return s;
  }
  function syncUrl() {
    try {
      var u = new URL(window.location.href);
      URL_KEYS.forEach(function (k) {
        var v = st[k];
        if (DEFAULT_PICK.hasOwnProperty(k)) {
          // a picker at the server's default (the same names ticked) stays out of the address; "all" goes in as
          // "*" when that default leaves some out, so that a reload keeps it
          if (samePick(pickNames(k), v, DEFAULT_PICK[k])) v = '';
          else if (!v && DEFAULT_PICK[k]) v = '*';
        }
        if (v) u.searchParams.set(k, v); else u.searchParams.delete(k);
      });
      if (st.view !== 'search') u.searchParams.set('view', st.view); else u.searchParams.delete('view');
      u.searchParams.delete('uid');            // an older link's bare UID: the cRef names the artifact now
      history.replaceState(null, '', u.toString());
    } catch (e) { /* old browser: the state stays in the page */ }
    $('cbr-json').href = st.view === 'graph' ? apiUrl('graph') + '&' + qs(graphParams())
                                             : apiUrl('search') + '&' + qs(params());
    $('cbr-cli').textContent = cliLine();
  }
  function queryWords() {
    var out = [];
    (st.q.match(/-?[^\s"]*"[^"]*"|\S+/g) || []).forEach(function (t) {
      if (t.charAt(0) === '-' || /^[A-Za-z_][\w.\-]*:/.test(t) || t.indexOf('::') >= 0) return;
      t = t.replace(/^"|"$/g, '').toLowerCase();
      if (t.length > 1) out.push(t);
    });
    return out;
  }
  function hl(text) {
    var s = esc(text);
    queryWords().forEach(function (w) {
      s = s.replace(new RegExp('(' + escRe(esc(w)) + ')', 'gi'), '<mark>$1</mark>');
    });
    return s;
  }
  function addToQuery(tok) {
    if ((' ' + st.q + ' ').indexOf(' ' + tok + ' ') < 0) st.q = (st.q ? st.q + ' ' : '') + tok;
    $('cbr-q').value = st.q;
    run();
  }
  // the tag words of the query - tag:x, -tag:x, a quoted value too - and taking some out again, the rest kept
  // (2026-11-12, the user: "clear my selection of tags and start from new tags" without clearing the category)
  function tagWords() {
    var out = [], re = /(^|\s)(-?tag:("[^"]*"|\S+))/g, m;
    while ((m = re.exec(st.q))) out.push(m[2]);
    return out;
  }
  function dropFromQuery(words) {
    var q = ' ' + st.q + ' ';
    words.forEach(function (w) { q = q.split(' ' + w + ' ').join(' '); });
    st.q = q.replace(/\s+/g, ' ').trim();
    $('cbr-q').value = st.q;
    run();
  }

  /* ------------------------------------------------------------------ theme */
  // One dark or light for every page of this server (2026-11-10): cmeta.theme in this browser, read first - this
  // page's own key until there is one, which then becomes the shared one -, written by the switch, and followed when
  // another page (another tab) changes it
  function applyTheme(dark) {
    root.classList.toggle('dark', !!dark);
    // inside a host's shell the shell paints the window (the page's band over it covered the shell's menu, 2026-11-12)
    if (CFG.hosted) { root.classList.add('hosted'); return; }
    document.body.style.backgroundColor = dark ? getComputedStyle(root).getPropertyValue('--cbr-bg').trim() : '';
  }
  function setDark(dark) {
    applyTheme(dark);
    if (graph) graph.setDark(dark);
    if (gdata) drawLegend(gdata);
  }
  function initTheme() {
    var stored = null;
    try {
      stored = localStorage.getItem(SHARED_THEME);
      if (!stored) {
        stored = localStorage.getItem(THEME_KEY) || localStorage.getItem('cserver.projects.theme');
        if (stored) localStorage.setItem(SHARED_THEME, stored);
      }
    } catch (e) { /* ignore */ }
    applyTheme(stored ? stored === 'dark' : !!CFG.dark_mode);
    $('cbr-theme').addEventListener('click', function () {
      var dark = !root.classList.contains('dark');
      setDark(dark);
      try {
        localStorage.setItem(SHARED_THEME, dark ? 'dark' : 'light');
        localStorage.setItem(THEME_KEY, dark ? 'dark' : 'light');
      } catch (e) { /* ignore */ }
    });
    window.addEventListener('storage', function (e) {
      if (e.key === SHARED_THEME && e.newValue && (e.newValue === 'dark') !== root.classList.contains('dark')) setDark(e.newValue === 'dark');
    });
  }

  /* ------------------------------------------------------------------ the pickers */
  // A picker holds what is ticked: names (none = all, "*" = all), a name with "-" in front left out ("-my-archive":
  // all but my-archive; "-*": none at all), as the server reads it. The server's unticked repositories (Clear goes back
  // to them, the address leaves them out) come in CFG.untick.
  var DEFAULT_PICK = {repos: ((CFG.untick && CFG.untick.repos) || []).map(function (x) { return '-' + x; }).join(','), cats: ''};
  // What a host lets this page search for this viewer (CFG.offered: {repos: [...], cats: [...]}, from the host's word
  // misc "allowed"): a picker offers those alone, and an address that names none searches them all - so "all of them"
  // is the default there, and the address keeps it out (a reload, a bookmark or a link then asks the host again, and a
  // repository it adds to its list later comes in by itself)
  var OFFERED = {repos: offeredWord('repos'), cats: offeredWord('cats')};
  if (OFFERED.repos) DEFAULT_PICK.repos = '';
  if (OFFERED.cats) DEFAULT_PICK.cats = '';
  function offeredWord(kind) {
    var v = CFG.offered && CFG.offered[kind];
    return (v && v.length) ? v : null;
  }
  function picked(kind) { return (st[kind] || '').split(',').filter(Boolean); }
  function partsOf(value) {
    var keep = [], drop = [];
    String(value || '').split(',').filter(Boolean).forEach(function (x) {
      if (x.charAt(0) === '-') { if (x.length > 1) drop.push(x.slice(1)); } else if (x !== '*') keep.push(x);
    });
    return {keep: keep, drop: drop};
  }
  function pickParts(kind) { return partsOf(st[kind]); }
  function tickedIn(value, name) {
    var p = partsOf(value);
    if (p.keep.length && !p.keep.some(function (w) { return nameIs(name, w); })) return false;
    return !p.drop.some(function (w) { return nameIs(name, w); });
  }
  // the names a picker offers: what the index holds - those a host lets this page search, when it says them
  function offeredOf(names, offered) {
    if (!offered) return names;
    return names.filter(function (n) { return offered.some(function (w) { return nameIs(n, w); }); });
  }
  function pickList(kind) {
    var list = (options && options[kind]) || [];
    if (!OFFERED[kind]) return list;
    var keep = offeredOf(list.map(function (x) { return x[0]; }), OFFERED[kind]);
    return list.filter(function (x) { return keep.indexOf(x[0]) >= 0; });
  }
  // the names a value of a picker is read against: the list offered (the host's own names while the index's are not
  // there yet)
  function pickNames(kind) {
    var names = pickList(kind).map(function (x) { return x[0]; });
    return (!names.length && OFFERED[kind]) ? OFFERED[kind].slice() : names;
  }
  // two values of a picker that tick the same names of the list (the same choice written two ways: '' and '*',
  // the host's whole list by name, ...)
  function samePick(names, a, b) {
    if (a === b) return true;
    if (!names.length) return false;
    return names.every(function (n) { return tickedIn(a, n) === tickedIn(b, n); });
  }
  function nameIs(name, want) {
    // an alias, alias,UID, the part after "@", or a pattern - as the server matches them
    var n = String(name || '').toLowerCase(), w = String(want || '').toLowerCase();
    // alias,UID: the UID - an alias may hold commas, so only a UID after the last one is taken
    if (w.indexOf(',') >= 0) {
      var u = w.slice(w.lastIndexOf(',') + 1).trim();
      w = /^[0-9a-f]{16}$/.test(u) ? u : w.trim();
    }
    if (/[*?[]/.test(w)) return new RegExp('^' + escRe(w).replace(/\\\*/g, '.*').replace(/\\\?/g, '.') + '$').test(n);
    return n === w || (n.indexOf('@') >= 0 && n.split('@')[1] === w);
  }
  function isTicked(kind, name) { return tickedIn(st[kind], name); }
  function encodePick(kind, on) {
    // the shortest value for the names ticked: all ('') , none ('-*'), the few left out, or the few kept
    var all = pickList(kind).map(function (x) { return x[0]; });
    var yes = all.filter(function (n) { return on[n]; }), no = all.filter(function (n) { return !on[n]; });
    if (!no.length) return '';
    if (!yes.length) return '-*';
    // a host that narrows the page to its own list keeps the names asked that are on it (a name left out would be
    // read as nothing asked, so all of them): the ones ticked, by name
    if (OFFERED[kind]) return yes.join(',');
    return no.length <= yes.length ? no.map(function (n) { return '-' + n; }).join(',') : yes.join(',');
  }
  function pickerLabel(kind) {
    var wrap = root.querySelector('.cbr-pick[data-kind="' + kind + '"]');
    var btn = wrap.querySelector('.cbr-pick-btn');
    var p = pickParts(kind);
    var what = kind === 'repos' ? 'Repositories' : 'Categories';
    var none = p.drop.indexOf('*') >= 0;
    var shown = none ? 'none' : p.keep.length ? (p.keep.length === 1 ? p.keep[0] : p.keep.length + ' selected') +
                                             (p.drop.length ? ' - ' + p.drop.length : '')
              : p.drop.length ? 'all but ' + (p.drop.length === 1 ? p.drop[0] : p.drop.length) : 'all';
    if (OFFERED[kind] && options) {
      // what a host lets this page search: how many of them are ticked ("9 of 10")
      var offer = pickList(kind), on = offer.filter(function (x) { return isTicked(kind, x[0]); });
      shown = on.length === offer.length ? 'all' : !on.length ? 'none' : on.length === 1 ? on[0][0] + ' (1 of ' + offer.length + ')'
            : on.length + ' of ' + offer.length;
    }
    btn.innerHTML = what + ': <b>' + esc(shown) + '</b> &#9662;';
    btn.classList.toggle('set', shown !== 'all');
    btn.title = none ? 'None ticked' : (p.keep.length ? p.keep.join('\n') : 'All ' + what.toLowerCase()) +
                (p.drop.length ? '\nleft out:\n' + p.drop.join('\n') : '');
  }
  var pickTimer = null;
  function scheduleRun() { clearTimeout(pickTimer); pickTimer = setTimeout(run, 450); }
  function buildPicker(kind) {
    var wrap = root.querySelector('.cbr-pick[data-kind="' + kind + '"]');
    var btn = wrap.querySelector('.cbr-pick-btn');
    var pop = wrap.querySelector('.cbr-pick-pop');
    var list = pickList(kind);
    pop.innerHTML = '';
    var filter = h('input', {type: 'search', placeholder: 'filter ' + list.length + (kind === 'repos' ? ' repositories' : ' categories')});
    var allBtn = h('button', {type: 'button', class: 'cbr-link', title: 'Tick every one'}, 'all');
    var noneBtn = h('button', {type: 'button', class: 'cbr-link', title: 'Untick every one (then tick the ones you want)'}, 'none');
    var shownBtn = h('button', {type: 'button', class: 'cbr-link', title: 'Tick only the ones the filter shows'}, 'only the shown');
    var box = h('div', {class: 'cbr-pick-list'});
    function visible() {
      var f = filter.value.toLowerCase();
      return list.filter(function (x) { return !f || x[0].toLowerCase().indexOf(f) >= 0; });
    }
    function render() {
      box.innerHTML = '';
      visible().forEach(function (x) {
        var cb = h('input', {type: 'checkbox'});
        cb.checked = isTicked(kind, x[0]);
        cb.addEventListener('change', function () {
          var on = {};
          list.forEach(function (y) { on[y[0]] = isTicked(kind, y[0]); });
          on[x[0]] = cb.checked;
          st[kind] = encodePick(kind, on);
          pickerLabel(kind);
          scheduleRun();
        });
        var row = h('label', {}, cb, h('span', {class: 'nm', title: x[0]}, x[0]), h('span', {class: 'n'}, String(x[1])));
        // a category's star (2026-11-12): in the Favourites picker or not - its tick here stays as it is
        if (kind === 'cats' && CFG.star) row.appendChild(starButton(catKey(x[0])));
        box.appendChild(row);
      });
    }
    filter.addEventListener('input', render);
    filter.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); shownBtn.click(); } });
    allBtn.addEventListener('click', function () { st[kind] = ''; pickerLabel(kind); render(); scheduleRun(); });
    noneBtn.addEventListener('click', function () { st[kind] = '-*'; pickerLabel(kind); render(); scheduleRun(); });
    shownBtn.addEventListener('click', function () {
      var on = {};
      visible().forEach(function (x) { on[x[0]] = true; });
      st[kind] = encodePick(kind, on);
      pickerLabel(kind); render(); scheduleRun();
    });
    pop.appendChild(filter);
    pop.appendChild(h('div', {class: 'cbr-pick-acts'}, allBtn, noneBtn, shownBtn));
    pop.appendChild(box);
    render();
    btn.onclick = function () {
      var open = pop.hidden;
      closePickers();
      pop.hidden = !open;
      if (open) { render(); filter.focus(); }
    };
    pickerLabel(kind);
  }
  function closePickers() {
    root.querySelectorAll('.cbr-pick-pop').forEach(function (p) { p.hidden = true; });
  }

  /* ------------------------------------------------------------------ the favourite categories */
  // (2026-11-12, the user: "Favourite categories ... list hot categories that we will star in Categories ... if we
  // click on any in Favourite category, it will start browsing just that category and allow to add a new artifact
  // there"): browse_favourite_categories of the server's config - the same on every device - starred in the Categories
  // picker (its tick untouched), one click in the Favourites picker browses one alone (+ new there when this viewer
  // may write); a star again takes it out of the Favourites alone.
  // Kept as alias,UID and found by the UID (2026-12-14, the user: "everything underneath is using UIDs to make sure
  // that we can change names"): a renamed category keeps its star and shows its name of today. CFG.favourite_refs is
  // what the config holds (until the index is read), options.favourite_refs the same found by the server:
  // [{ref, name, uid, here}].
  function uidOf(ref) {
    // the UID of alias,UID (or of a UID alone) - an alias may hold commas, so only a UID after the last one counts
    var s = String(ref || ''), i = s.lastIndexOf(','), u = (i >= 0 ? s.slice(i + 1) : s).trim().toLowerCase();
    return /^[0-9a-f]{16}$/.test(u) ? u : '';
  }
  function aliasOf(ref) {
    var s = String(ref || '').trim(), i = s.lastIndexOf(',');
    return !uidOf(s) ? s : i >= 0 ? s.slice(0, i).trim() : '';
  }
  function favourites() {
    var list = (options && options.favourite_refs) || CFG.favourite_refs || [];
    return list.map(function (f) {
      return typeof f === 'string' ? {ref: f, name: aliasOf(f) || f, uid: uidOf(f), here: false} : f;
    });
  }
  // a category of the pickers as the favourites name it: its name and its UID (from the index of the categories)
  function catKey(alias) {
    var c = catInfo(alias);
    return {name: alias, uid: c && c.uid ? String(c.uid).toLowerCase() : ''};
  }
  // by its UID; only a category the index gives no UID is compared by its name, with a favourite of no UID
  function isFavourite(key) {
    return favourites().some(function (f) { return key.uid ? f.uid === key.uid : (!f.uid && f.name === key.name); });
  }
  var favBusy = false;
  function starButton(key) {
    var b = h('button', {type: 'button', class: 'cbr-star'});
    function paint() {
      var on = isFavourite(key);
      b.classList.toggle('on', on);
      b.textContent = on ? '★' : '☆';
      b.title = on ? key.name + ' is a favourite - click: not any more (it stays here)' : 'A favourite: ' + key.name + ' in ★ Favourites, one click away';
    }
    paint();
    b.addEventListener('click', function (e) {
      e.preventDefault();                          // inside the row's label: never its tick
      e.stopPropagation();
      toggleFavourite(key, paint);
    });
    return b;
  }
  function toggleFavourite(key, done) {
    if (favBusy) return;
    favBusy = true;
    var on = !isFavourite(key);
    call('favourite', {cat: key.uid ? (key.name ? key.name + ',' : '') + key.uid : key.name, on: on ? 'yes' : 'no'}, null).then(function (j) {
      CFG.favourite_refs = j.favourite_refs || [];
      if (options) options.favourite_refs = j.favourite_refs || [];
      buildFavourites();
      if (done) done();
    }).catch(function (e) {
      showError('The favourites: ' + (e && e.message || e));
    }).finally(function () { favBusy = false; });
  }
  function buildFavourites() {
    var wrap = root.querySelector('.cbr-pick[data-kind="favs"]');
    if (!wrap) return;
    var btn = wrap.querySelector('.cbr-pick-btn'), pop = wrap.querySelector('.cbr-pick-pop');
    var list = favourites(), counts = {};
    ((options && options.cats) || []).forEach(function (x) { counts[x[0]] = x[1]; });
    btn.innerHTML = '&#9733; Favourites' + (list.length ? ': <b>' + list.length + '</b>' : '') + ' &#9662;';
    btn.title = list.length ? 'Your favourite categories - one click browses one alone:\n' + list.map(function (f) { return f.name; }).join('\n')
                            : 'No favourite category yet: star one in Categories';
    btn.classList.toggle('set', list.some(function (f) { return f.name === st.cats; }));
    pop.innerHTML = '';
    if (!list.length) {
      pop.appendChild(h('div', {class: 'cbr-fav-note'}, CFG.star
        ? 'No favourite yet. Open Categories and click the ☆ of a category: it shows here, one click away - Categories keeps it as it is.'
        : 'No favourite category on this server yet (a viewer who may write here stars them in Categories).'));
    } else {
      var box = h('div', {class: 'cbr-pick-list'});
      list.forEach(function (f) {
        var name = f.name;                         // its name of today (found by its UID)
        var here = Object.prototype.hasOwnProperty.call(counts, name);
        var go = h('button', {type: 'button', class: 'cbr-fav-go', 'data-uid': f.uid || '',
                              title: here ? 'Browse ' + name + ' alone' + (CFG.edit ? ' - and add an artifact there (+ new)' : '')
                                          : name + ': not in the repositories plugged here'},
                   h('span', {class: 'nm'}, name), h('span', {class: 'n'}, here ? num(counts[name]) : '-'));
        go.addEventListener('click', function () { closePickers(); pickCategory(name); });
        var row = h('div', {class: 'cbr-fav' + (st.cats === name ? ' on' : '') + (here ? '' : ' gone')}, go);
        if (CFG.star) row.appendChild(starButton({name: name, uid: f.uid || ''}));
        box.appendChild(row);
      });
      pop.appendChild(box);
      if (CFG.star) {
        pop.appendChild(h('div', {class: 'cbr-fav-note'}, 'More: the ☆ of a category in Categories. Their order: ',
          h('a', {href: (CFG.url_server || '/') + 'settings', title: 'browse_favourite_categories of the cserver config'}, '/settings'), '.'));
      }
    }
    btn.onclick = function () {
      var open = pop.hidden;
      closePickers();
      pop.hidden = !open;
    };
  }

  /* ------------------------------------------------------------------ run a query */
  function run(keepOffset) {
    haltPlay();
    if (keepOffset !== true) st.offset = 0;
    syncUrl();
    showError('');
    if (st.view === 'graph') { last = null; return loadGraph(); }
    // the Search tab waits for words: without them it says what to do (the Browse tab lists the categories)
    if (st.view === 'search' && !st.q.trim()) { last = null; renderSearchHint(); return; }
    var my = ++runToken;
    return call('search', params(), 'searching')
      .then(function (r) {
        if (my !== runToken) return;          // a newer query has started meanwhile
        last = r; lastView = st.view;
        render();
        renderAsAt(r.as_at);
      })
      .catch(function (e) { showError(e.message); });
  }
  function renderSearchHint() {
    $('cbr-list').innerHTML = '';
    $('cbr-list-acts').hidden = true;
    root.querySelector('[data-pager="search"]').innerHTML = '';
    $('cbr-status').textContent = '';
    notices([]);
    renderAsAt(null);
    var box = $('cbr-search-hint');
    box.innerHTML = '';
    box.hidden = false;
    box.appendChild(h('h2', {}, 'Search'));
    box.appendChild(h('p', {}, 'Type words above: a name, a tag, a customer, a GPU, anything in the meta or the descriptions. ' +
      'The best matches come first, with where each word was found. The repositories, the categories and the dates narrow the search.'));
    var p = h('p', {class: 'cbr-muted'}, 'Nothing typed yet - or ');
    var b = h('button', {type: 'button', class: 'cbr-link'}, 'browse the categories');
    b.addEventListener('click', function () { setView('browse'); });
    p.appendChild(b);
    p.appendChild(document.createTextNode(' instead.'));
    box.appendChild(p);
  }
  function statusLine(r) {
    var s = r.total + ' of ' + r.of + ' artifacts';
    if (r.total) s += ' · ' + (r.offset + 1) + '–' + (r.offset + r.rows.length) + ' shown';
    s += ' · sorted by ' + r.sort + (r.sort === 'relevance' ? '' : (r.dir === 'desc' ? ' ↓' : ' ↑'));
    s += ' · ' + r.ms + ' ms';
    var dsc = r.descs || {};
    if (dsc.asked) s += dsc.searched ? ' · meta and ' + num(dsc.count) + ' descriptions searched'
                                     : ' · the descriptions are not read yet: the meta alone was searched';
    var fs = r.file_search || {};
    if (fs.used) s += ' · the files\' ' + [fs.names ? 'names' : '', fs.texts ? 'texts' : ''].filter(Boolean).join(' and ') +
      (fs.names || fs.texts ? '' : 'files') + ' searched (' + fs.ms + ' ms)';
    if (r.catalog && r.catalog.built) s += ' · index loaded ' + r.catalog.built;
    // a server started before an engine upgrade keeps the core it loaded while its pages reload: say so
    if (r.catalog && r.catalog.stale_engine) showError('This server runs an older cMeta core than its pages (Repos.find_in_index without scope): restart it (cx app run cserver) to load the engine it was upgraded to.');
    $('cbr-status').textContent = s;
  }
  function render() {
    if (!last) return;
    statusLine(last);
    notices(last.notices);
    offerNote();
    if (st.view === 'search') renderList();
    else if (st.view === 'browse') renderBrowse();
  }
  // the repositories a host lets this page search that are not ticked (an older address, a list that grew, an unlock):
  // said under the bar, with one click to search them all
  function offerNote() {
    var box = $('cbr-notices');
    if (!box || !OFFERED.repos || !options || pickParts('repos').drop.indexOf('*') >= 0) return;
    var offer = pickList('repos'), off = offer.filter(function (x) { return !isTicked('repos', x[0]); });
    if (!off.length) return;
    var b = h('button', {type: 'button', class: 'cbr-link'}, 'search all ' + offer.length);
    b.addEventListener('click', function () {
      st.repos = '';
      pickerLabel('repos'); if (options) buildPicker('repos'); run();
    });
    box.appendChild(h('div', {class: 'cbr-offer-note'}, (off.length === 1 ? '1 repository' : off.length + ' repositories') +
      ' of the ' + offer.length + ' this page searches ' + (off.length === 1 ? 'is' : 'are') + ' not ticked: ' +
      off.slice(0, 5).map(function (x) { return x[0]; }).join(', ') + (off.length > 5 ? ', ...' : '') + ' - ', b));
  }
  // what the server adds to a result: a category the query names is hidden here, an empty result on a server that hides some
  function notices(list) {
    var box = $('cbr-notices');
    if (!box) return;
    box.innerHTML = '';
    (list || []).forEach(function (t) { box.appendChild(h('div', {}, t)); });
  }

  /* ------------------------------------------------------------------ values that need a decision */
  // Two people wrote about one variable, and neither had seen the other's value: the line above the views says how
  // many wait, a click opens them with their two buttons (words.js). Asked quietly once the page is there.
  var waitingOpen = false, waitingAsked = 0;
  function wordsBox(rows, done) {
    return window.cmetaWords({api: function (a, p) { return call(a, p, 'writing the word'); }, rows: rows,
                              link: function (r) { return crefUrl(r.cat, r.alias, r.uid); }, done: done});
  }
  function loadWaiting() {
    if (!window.cmetaWords || !$('cbr-waiting')) return;
    call('waiting', {}, null).then(function (w) {
      // the first look of a server runs in its background: asked again, ever more seldom, for a few minutes
      if (w.ready === false) { if (++waitingAsked < 25) setTimeout(loadWaiting, 2000 + 1000 * waitingAsked); return; }
      drawWaiting(w);
    }, function () { $('cbr-waiting').hidden = true; });
  }
  function waitingText(w) {
    return num(w.total) + (w.total === 1 ? ' value needs' : ' values need') + ' a decision' +
      (w.mine ? (w.total === 1 ? ' - it is about a value of yours' : ' - ' + num(w.mine) + (w.mine === 1 ? ' is' : ' are') + ' about a value of yours') : '');
  }
  function drawWaiting(w) {
    var box = $('cbr-waiting');
    box.textContent = '';
    box.hidden = !w.total;
    if (!w.total) { waitingOpen = false; return; }
    var line = h('button', {type: 'button', class: 'cbr-waiting-line', 'aria-expanded': String(waitingOpen),
                            title: 'Two people wrote about the same thing. Both are kept and the later one is used - say which one is right'}, waitingText(w));
    var list = h('div', {class: 'cbr-waiting-list'});
    list.hidden = !waitingOpen;
    // (an answered question stays with its Undo until the list is opened again; the count follows at once)
    list.appendChild(wordsBox(w.waiting, function () {
      call('waiting', {}, null).then(function (n) { line.textContent = n.total ? waitingText(n) : 'No value needs a decision any more'; }, function () {});
    }));
    line.addEventListener('click', function () {
      waitingOpen = !waitingOpen;
      if (waitingOpen) loadWaiting(); else list.hidden = true;
      line.setAttribute('aria-expanded', String(waitingOpen));
    });
    box.appendChild(line);
    box.appendChild(list);
  }

  /* ------------------------------------------------------------------ as at a day */
  // The date control under the search bar: the day the three views are read as of. An answer says the days of the
  // dated records of the artifacts in view (ascending): the slider stops at each of them, and one step further is
  // today. The row shows when there are such days, or a day is set - never on a home without dated records.
  var asAt = null;           // what the last answer said: {ready, date, n, days, min, max, dated, hidden}
  var asAtPoll = 0;
  // the slider's place for a day: the last stop not later than it (the first one for an earlier day); past the last: today
  function stopOf(days, day) {
    if (!day) return days.length;
    var at = 0;
    for (var k = 0; k < days.length; k++) if (days[k] <= day) at = k;
    return at;
  }
  function dayOfStop(days, pos) { return pos >= days.length ? '' : days[Math.max(0, pos)]; }
  function datedText(d) {
    if (!d.n) return 'no dated record yet' + (d.of ? ' (' + d.of + ' later)' : '');
    return d.n + (d.of ? ' of ' + d.of : '') + (d.n === 1 && !d.of ? ' day' : ' days') + ' of dated records, ' +
      (d.first === d.last ? d.first : d.first + ' to ' + d.last);
  }
  function asAtNote(a, day) {
    a = a || {};
    var span = a.n ? a.n + (a.n === 1 ? ' day' : ' days') + ' of dated records' +
      (a.min ? ', ' + (a.min === a.max ? a.min : a.min + ' to ' + a.max) : '') : '';
    if (!day) return span ? num(a.dated) + (a.dated === 1 ? ' artifact keeps' : ' artifacts keep') + ' dated records here: ' + span.replace(' of dated records', '') : '';
    return 'what was known on ' + day + (a.hidden ? ' · ' + num(a.hidden) + ' not yet known then' : '') + (span ? ' · ' + span : '');
  }
  function renderAsAt(a) {
    if (a) asAt = a;
    var row = $('cbr-asat-row');
    if (!row) return;
    var days = (asAt && asAt.days) || [];
    var show = !!st.as_at || days.length > 0;
    row.hidden = !show;
    if (!show) return;
    var rg = $('cbr-asat-range');
    rg.max = String(days.length);
    rg.value = String(stopOf(days, st.as_at));
    rg.disabled = !days.length;
    $('cbr-asat-date').value = st.as_at || '';
    $('cbr-asat-now').hidden = !st.as_at;
    $('cbr-asat-play').hidden = !days.length || (st.view === 'search' && !st.q.trim());
    $('cbr-asat-note').textContent = asAtNote(asAt, st.as_at);
    row.classList.toggle('on', !!st.as_at);
    if (asAt && asAt.ready === false) pollDays();
  }
  function setAsAt(day) {
    st.as_at = day || '';
    run();
    if (!$('cbr-detail').hidden && st.uid) openDetail(st.uid, st.file);     // the open artifact as at the same day
  }
  // Play: the view grows from its first day to today, evenly through the calendar. The Graph asks the server once at
  // most - for the view of today, unless it is the one on screen: every node in it says from which day it is known, so
  // each step is drawn here. Browse and Search show what the server lists, so they ask it for a day at a time: the
  // next one after the answer came, and the slower the answers the fewer days are asked. A click stops the run at the
  // day it reached (the view of that day is then read as after a move of the slider); so does anything that asks for
  // another view.
  var GRAPH_DAYS = 110, GRAPH_MS = 90, ROW_DAYS = 24, ROW_MS = 450;
  var playing = null;        // the run: {day: the one it reached}
  function dayNumber(d) { return Math.round(Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10)) / 864e5); }
  function dayOfNumber(n) { return new Date(n * 864e5).toISOString().slice(0, 10); }
  function playDays(first, end, most) {
    var a = dayNumber(first), b = dayNumber(end), step = Math.max(1, (b - a) / (most - 1)), out = [];
    for (var x = a; Math.round(x) < b; x += step) out.push(dayOfNumber(Math.round(x)));
    out.push(end);
    return out;
  }
  // the first and the last day something of a graph is known from ('' for a graph without days)
  function graphSpan(nodes) {
    var a = '', b = '';
    nodes.forEach(function (n) {
      (n.ds || (n.d ? [[n.d]] : [])).forEach(function (x) {
        if (x[0] === '00000000') return;
        if (!a || x[0] < a) a = x[0];
        if (x[0] > b) b = x[0];
      });
    });
    function iso(d) { return d ? d.slice(0, 4) + '-' + d.slice(4, 6) + '-' + d.slice(6, 8) : ''; }
    return [iso(a), iso(b)];
  }
  // which day comes after the i-th one: the next, or - an answer took longer than a step should - some further on; the
  // last one is always shown
  function nextDay(i, n, took, pace) {
    var j = i + Math.max(1, Math.ceil(took / pace));
    return i < n - 1 && j > n - 1 ? n - 1 : j;
  }
  function playButton() {
    var b = $('cbr-asat-play');
    b.innerHTML = playing ? '&#9632; stop' : '&#9654; play';
    b.setAttribute('aria-pressed', playing ? 'true' : 'false');
  }
  function showPlayed(me, day, n) {
    me.day = day;
    $('cbr-asat-range').value = String(stopOf((asAt && asAt.days) || [], day));
    $('cbr-asat-date').value = day;
    $('cbr-asat-note').textContent = num(n) + ' known on ' + day;
    $('cbr-asat-row').classList.add('on');
  }
  function haltPlay() {                        // something else was asked for: the run is over, nothing more is drawn
    if (!playing) return;
    playing = null;
    playButton();
  }
  function stopPlay() {                        // the button: the view of the day the run reached
    var day = playing && playing.day;
    haltPlay();
    if (day) setAsAt(day);
  }
  function endPlay() {                         // today reached: everything that is known is on the screen
    haltPlay();
    st.as_at = '';
    if (st.view === 'graph') { if (graph) graph.setAsAt('', false); syncUrl(); renderAsAt(null); }
    else run();
  }
  function startPlay() {
    var me = {day: ''}, days;
    function graphStep(i) {
      if (playing !== me) return;
      if (i >= days.length) { endPlay(); return; }
      showPlayed(me, days[i], graph.setAsAt(days[i].replace(/-/g, ''), true));
      setTimeout(graphStep, GRAPH_MS, i + 1);
    }
    function graphReady() {                    // (a large graph is still being arranged)
      if (playing !== me) return;
      if (!graph || graph.layoutMs() === null) { setTimeout(graphReady, 60); return; }
      var span = graphSpan(gdata.nodes);
      if (!span[0]) { endPlay(); return; }
      days = playDays(span[0], span[1], GRAPH_DAYS);
      graphStep(0);
    }
    function rowStep(i) {
      if (playing !== me) return;
      if (i >= days.length) { endPlay(); return; }
      var t0 = performance.now(), p = params();
      p.as_at = days[i]; p.offset = 0;
      call('search', p, null).then(function (r) {
        if (playing !== me) return;
        last = r; lastView = st.view;
        render();
        showPlayed(me, days[i], r.total);
        var took = performance.now() - t0;
        setTimeout(rowStep, Math.max(0, ROW_MS - took), nextDay(i, days.length, took, ROW_MS));
      }).catch(function (e) { haltPlay(); showError(e.message); });
    }
    if (st.view !== 'graph') {
      if (!asAt || !asAt.days || !asAt.days.length) return;
      playing = me; playButton();
      runToken++;                              // an answer still on its way is of another view
      days = playDays(asAt.days[0], asAt.days[asAt.days.length - 1], ROW_DAYS);
      rowStep(0);
      return;
    }
    var whole = gdata && gdata.as_at && !gdata.as_at.date && (!gdata.options.group || gdata.timeline);
    if (!whole) {
      var p = graphParams(), my = ++gToken;
      p.as_at = ''; p.timeline = '1';
      call('graph', p, 'reading every day of the view').then(function (g) {
        if (my !== gToken || playing !== me) return;
        g.timeline = true;
        gdata = g;
        renderGraph(g);
        asAt = g.as_at;
        graphReady();
      }).catch(function (e) { haltPlay(); showError(e.message); });
    }
    playing = me; playButton();
    if (whole) graphReady();
  }
  // the days are not read yet (the first answer of a server process): the view is asked again when they are
  function pollDays() {
    if (asAtPoll) return;
    var tries = 0;
    asAtPoll = setInterval(function () {
      call('index', {}, null).then(function (i) {
        if (!i.ready && ++tries < 60) return;
        clearInterval(asAtPoll); asAtPoll = 0;
        if (i.ready) run(true);
      }).catch(function () { clearInterval(asAtPoll); asAtPoll = 0; });
    }, 1500);
  }
  function initAsAt() {
    var rg = $('cbr-asat-range'), df = $('cbr-asat-date');
    if (!rg) return;
    // while the slider moves: the day is said, and on the Graph the nodes known later fade; let go, the view is read again
    $('cbr-asat-play').addEventListener('click', function () { if (playing) stopPlay(); else startPlay(); });
    rg.addEventListener('input', function () {
      haltPlay();
      var day = dayOfStop((asAt && asAt.days) || [], +rg.value);
      df.value = day;
      $('cbr-asat-note').textContent = asAtNote(asAt, day);
      if (graph && st.view === 'graph') graph.setAsAt(day.replace(/-/g, ''));
    });
    rg.addEventListener('change', function () { setAsAt(dayOfStop((asAt && asAt.days) || [], +rg.value)); });
    df.addEventListener('change', function () { setAsAt(df.value); });
    $('cbr-asat-now').addEventListener('click', function () { setAsAt(''); });
    renderAsAt(null);                       // a day of the address shows at once
  }
  // the dated records of the open artifact: the entries up to the day, the copy of each file in force then
  function datedBox(d) {
    var x = d.dated, wrap = h('div', {class: 'cbr-d-dated'});
    wrap.appendChild(h('h3', {}, 'Dated records' + (x.as_at ? ' as at ' + x.as_at : '')));
    wrap.appendChild(h('p', {class: 'cbr-muted'}, x.as_at
      ? x.shown + ' of ' + x.total + (x.total === 1 ? ' entry was' : ' entries were') + ' there that day' + (x.later ? ' - ' + x.later + ' came later' : '')
      : x.total + (x.total === 1 ? ' entry, ' : ' entries, ') + (x.first === x.last ? x.first : x.first + ' to ' + x.last)));
    if (x.in_force && x.in_force.length) {
      var ul = h('ul', {class: 'cbr-d-force'});
      x.in_force.forEach(function (f) {
        ul.appendChild(h('li', {}, h('a', {href: crefUrl(d.row.cat, d.row.alias, d.row.uid, 'ck/' + f[1] + '/' + f[0]),
                                           title: 'The copy in force' + (x.as_at ? ' on ' + x.as_at : ' today') + ': open it on the page of the artifact'}, f[0]),
                       h('span', {class: 'cbr-muted'}, ' from ' + f[1])));
      });
      wrap.appendChild(ul);
    }
    var names = (x.entries || []).slice().reverse();
    var line = names.slice(0, 12).map(function (e) { return e.name + (e.n_files ? ' (' + e.n_files + ')' : ''); }).join(' · ');
    if (line) wrap.appendChild(h('p', {class: 'cbr-d-entries'}, line + (names.length > 12 ? ' · ... ' + (x.shown - 12) + ' older' : '')));
    return wrap;
  }

  /* ------------------------------------------------------------------ slides */
  // A slide is a view of this page - the words of its address - with a title and a few words; an artifact holds a list
  // of them in its _desc. They show in the full window, one after the other; slides=<cRef>&slide=<n> is the address.
  var deck = null;           // {cref, title, slides: [{title, text, view: {word: value}}]}
  function loadSlides(ref, n) {
    return call('slides', {cref: ref}, 'reading the slides').then(function (d) { deck = d; showSlide(n); })
      .catch(function (e) { st.slides = st.slide = st.full = ''; setView(st.view); showError(e.message); });
  }
  function clampSlide(n, of) { n = parseInt(n, 10); return Math.max(1, Math.min(of, isFinite(n) ? n : 1)); }
  function showSlide(n) {
    var at = clampSlide(n, deck.slides.length), s = deck.slides[at - 1];
    URL_KEYS.forEach(function (k) { if (k !== 'slides') st[k] = s.view[k] || ''; });
    if (!s.view.repos) st.repos = DEFAULT_PICK.repos;
    if (!s.view.cats) st.cats = DEFAULT_PICK.cats;
    st.slide = String(at);
    st.full = '1'; st.offset = 0; st.uid = '';
    last = null;
    $('cbr-q').value = st.q; $('cbr-after').value = st.after; $('cbr-before').value = st.before;
    ['names', 'texts'].forEach(function (k) { if ($('cbr-' + k)) $('cbr-' + k).checked = st[k] === '1'; });
    pickerLabel('repos'); pickerLabel('cats');
    if (options) { buildPicker('repos'); buildPicker('cats'); }
    if (!$('cbr-detail').hidden) closeDetail();
    root.classList.add('full', 'present');
    document.documentElement.style.overflow = 'hidden';
    $('cbr-present').hidden = false;
    $('cbr-p-title').textContent = s.title;
    $('cbr-p-text').textContent = s.text;
    $('cbr-p-at').textContent = 'slide ' + at + ' of ' + deck.slides.length + (st.as_at ? ' · as at ' + st.as_at : '');
    $('cbr-p-back').disabled = at === 1;
    $('cbr-p-next').disabled = at === deck.slides.length;
    setView(s.view.view);
  }
  function turnSlide(by) {
    var to = clampSlide(+st.slide + by, deck.slides.length);
    if (to !== +st.slide) showSlide(to);
  }
  function leaveSlides() {                     // the view of the slide stays, as any view of this page
    var page = fullFrom === 'page' && window.history.length > 1;
    if (page) { window.history.back(); return; }
    deck = null;
    st.slides = st.slide = '';
    $('cbr-present').hidden = true;
    root.classList.remove('present');
    setFull(false, '', true);
    renderAsAt(null);
  }
  // the words of the view on the screen, as an address holds them (the pickers' defaults, the window and the open
  // artifact left out), and the entry of a list of slides
  function viewWords() {
    var u = new URLSearchParams();
    u.set('view', st.view);
    URL_KEYS.forEach(function (k) {
      if (['slides', 'slide', 'full', 'cref', 'file', 'neighbors'].indexOf(k) >= 0 || !st[k]) return;
      if (DEFAULT_PICK.hasOwnProperty(k) && samePick(pickNames(k), st[k], DEFAULT_PICK[k])) return;
      u.set(k, st[k]);
    });
    return u.toString().replace(/%2C/gi, ',').replace(/%3A/gi, ':').replace(/%2A/gi, '*');
  }
  function slideYaml(title, view) {
    return '- title: ' + JSON.stringify(title) + '\n  text: ""\n  view: ' + JSON.stringify(view) + '\n';
  }
  function initSlides() {
    $('cbr-p-back').addEventListener('click', function () { turnSlide(-1); });
    $('cbr-p-next').addEventListener('click', function () { turnSlide(1); });
    $('cbr-p-leave').addEventListener('click', leaveSlides);
    root.querySelectorAll('.cbr-slidecopy').forEach(function (b) {
      b.addEventListener('click', function () {
        copy(slideYaml(whatText(), viewWords()), b);
        toast('This view is copied as a slide: paste it into the list slides: of an artifact\'s _desc.yaml');
      });
    });
  }

  /* ------------------------------------------------------------------ Search view */
  // the files of an artifact that matched (the file search, 2026-11-12): each a link to the file on the artifact's
  // page, a text hit with its snippet (the words marked); "..." when the index found more than it names
  // a list under the artifact, set in from it (2026-11-12, the user: "move in to the right ... in file(s): and then
  // on the new line with * file1 * file2 (each on new line)"): one file a line, its snippet under it
  function filesLine(r) {
    var box = h('div', {class: 'cbr-r-files'});
    box.appendChild(h('div', {class: 'cbr-r-files-in'}, r.files.length > 1 || r.files_more ? 'in files:' : 'in file:'));
    var ul = h('ul', {class: 'cbr-r-filelist'});
    r.files.forEach(function (f) {
      var a = h('a', {class: 'cbr-r-file' + (f.kind === 'text' ? ' text' : '') + (f.best ? ' best' : ''),
                       href: crefUrl(r.cat, r.alias, r.uid, f.rel),
                       title: (f.best ? 'this file holds every word' : f.kind === 'text' ? 'the text holds a word' : 'the name holds a word') +
                              ' - open it on the artifact\'s page'},
                h('span', {html: hl(f.rel)}));
      a.addEventListener('click', function (e) { e.stopPropagation(); });
      var li = h('li', {}, a);
      // a small button after the file (2026-11-12, the user): Far with its cursor on it when Far is here, else the
      // folder with the file selected - a browser on the server's own machine only (CFG.open)
      var ow = CFG.open ? (CFG.open.far ? 'far' : CFG.open.folder ? 'folder' : '') : '';
      if (ow) {
        var ob = h('button', {type: 'button', class: 'cbr-mini cbr-r-fopen',
                              title: ow === 'far' ? 'Far Manager, its cursor on ' + f.rel : 'The folder, ' + f.rel + ' selected'},
                   ow === 'far' ? 'Far' : 'Folder');
        ob.addEventListener('click', function (e) {
          e.stopPropagation();
          call('open', {uid: r.uid, what: ow, rel: f.rel}, null)
            .then(function () { toast((ow === 'far' ? 'Far' : 'The folder') + ' opened at ' + f.rel); })
            .catch(function (err) { toast(err.message, true); });
        });
        li.appendChild(ob);
      }
      if (f.snip) li.appendChild(h('div', {class: 'cbr-r-snip', html: hl(f.snip)}));
      ul.appendChild(li);
    });
    if (r.files_more) ul.appendChild(h('li', {class: 'cbr-r-more', title: 'more files of this artifact hold the words'}, '...'));
    box.appendChild(ul);
    return box;
  }
  function chip(t) {
    var c = h('button', {type: 'button', class: 'cbr-chip', title: 'Add tag:' + t + ' to the query'}, t);
    c.addEventListener('click', function (e) { e.stopPropagation(); addToQuery('tag:' + quoteIf(t)); });
    return c;
  }
  function renderList() {
    var ol = $('cbr-list');
    ol.innerHTML = '';
    $('cbr-search-hint').hidden = true;
    var acts = $('cbr-list-acts');
    acts.innerHTML = '';
    acts.hidden = !last.total;
    acts.appendChild(focusListLink());
    last.rows.forEach(function (r) {
      // a row found through a file that holds every word opens the artifact on that file (expanded, highlighted)
      var best = r.files && r.files.length && r.files[0].best ? r.files[0].rel : '';
      var url = crefUrl(r.cat, r.alias, r.uid, best);
      var title = h('a', {class: 'cbr-r-title', href: url, html: hl(r.alias),
                          title: best ? 'open the artifact on ' + best : 'open the artifact'});
      var li = h('li', {}, title);
      rowLink(li, url);
      if (r.name && r.name !== r.alias) li.appendChild(h('span', {class: 'cbr-r-name', html: hl(r.name)}));
      if (r.migrated_to) li.appendChild(h('span', {class: 'cbr-badge', title: 'migrated to ' + r.migrated_to}, 'migrated'));
      var when = r.updated ? 'updated ' + r.updated : (r.created ? 'created ' + r.created : '');
      li.appendChild(h('div', {class: 'cbr-r-meta'}, [r.cat, r.repo || '(registry)', when, r.dated ? datedText(r.dated) : ''].filter(Boolean).join(' · '), rowOpen(r)));
      if (r.snippet) li.appendChild(h('div', {class: 'cbr-r-snip', html: hl(r.snippet)}));
      if (r.files && r.files.length) li.appendChild(filesLine(r));
      if (r.tags && r.tags.length) {
        var tg = h('div');
        r.tags.forEach(function (t) { tg.appendChild(chip(t)); });
        li.appendChild(tg);
      }
      ol.appendChild(li);
    });
    if (!last.rows.length) {
      var unticked = ['repos', 'cats'].filter(function (k) { return pickParts(k).drop.indexOf('*') >= 0; });
      ol.appendChild(h('li', {class: 'cbr-muted'}, unticked.length
        ? 'No ' + (unticked[0] === 'repos' ? 'repository' : 'category') + ' is ticked - tick some in its picker.'
        : 'Nothing matches. Try fewer words, or clear the pickers and the dates.'));
    }
    pager('search');
  }
  function pager(which) {
    var el = root.querySelector('[data-pager="' + which + '"]');
    el.innerHTML = '';
    if (!last || !last.total || (last.offset === 0 && last.total <= last.rows.length && st.limit === 50)) return;
    var prev = h('button', {type: 'button', class: 'cbr-btn'}, '‹ previous');
    prev.disabled = st.offset === 0;
    prev.addEventListener('click', function () { st.offset = Math.max(0, st.offset - st.limit); run(true); });
    var next = h('button', {type: 'button', class: 'cbr-btn'}, 'next ›');
    next.disabled = st.offset + st.limit >= last.total;
    next.addEventListener('click', function () { st.offset += st.limit; run(true); });
    var size = h('select', {});
    [25, 50, 100, 200, 500].forEach(function (n) {
      var o = h('option', {value: String(n)}, String(n));
      if (n === st.limit) o.selected = true;
      size.appendChild(o);
    });
    size.addEventListener('change', function () { st.limit = parseInt(size.value, 10); run(); });
    el.appendChild(prev);
    el.appendChild(h('span', {}, (last.offset + 1) + '–' + (last.offset + last.rows.length) + ' of ' + last.total));
    el.appendChild(next);
    el.appendChild(h('span', {}, 'per page'));
    el.appendChild(size);
  }

  /* ------------------------------------------------------------------ Browse view: the categories, then the artifacts */
  // The index on the left: every category with how many of its artifacts the query keeps (the words, the
  // repositories and the dates - not the category picked), grouped by the first part of their names; a click opens
  // the category on the right, a second click closes it. The right side: what is here (nothing picked), or the
  // category's artifacts in a table, with the tags, years and repositories of the matches as chips to prune by.
  var FACETS = [['tag', 'Tags'], ['year', 'Created'], ['repo', 'Repositories'], ['generator', 'Made by']];
  var facetOpen = {};
  function catInfo(alias) {
    var list = (options && options.categories) || [];
    for (var i = 0; i < list.length; i++) if (list[i].alias === alias) return list[i];
    return null;
  }
  function tocGroups(counts) {
    // [{key, items: [[alias, n]]}]: dotted names grouped by their first part when two or more share it
    var byKey = {}, order = [];
    counts.forEach(function (x) {
      var k = x[0].indexOf('.') > 0 ? x[0].split('.')[0] : '';
      if (!byKey[k]) { byKey[k] = []; order.push(k); }
      byKey[k].push(x);
    });
    var out = [], rest = [];
    order.sort(function (a, b) { return a.toLowerCase() < b.toLowerCase() ? -1 : 1; }).forEach(function (k) {
      if (k && byKey[k].length > 1) out.push({key: k, items: byKey[k]});
      else rest = rest.concat(byKey[k]);
    });
    rest.sort(function (a, b) { return a[0].toLowerCase() < b[0].toLowerCase() ? -1 : 1; });
    if (rest.length) out.push({key: '', items: rest});
    return out;
  }
  function renderToc() {
    var box = $('cbr-toc-list');
    box.innerHTML = '';
    var counts = (last && last.toc) || (options && options.cats) || [];
    var f = tocFilter.toLowerCase();
    var shown = counts.filter(function (x) { return !f || x[0].toLowerCase().indexOf(f) >= 0; });
    var sel = st.cats;
    var total = 0;
    counts.forEach(function (x) { total += x[1]; });
    var all = h('button', {type: 'button', class: 'cbr-toc-all' + (sel ? '' : ' on'), title: 'Every category'},
                h('span', {class: 'nm'}, 'All categories'), h('span', {class: 'n'}, num(total)));
    all.addEventListener('click', function () { pickCategory(''); });
    box.appendChild(all);
    tocGroups(shown).forEach(function (g) {
      var gn = 0;
      g.items.forEach(function (x) { gn += x[1]; });
      var folded = !!tocFold[g.key] && !f;
      if (g.key) {
        var head = h('button', {type: 'button', class: 'cbr-toc-group' + (folded ? ' folded' : ''), 'aria-expanded': folded ? 'false' : 'true'},
                     h('span', {class: 'tri'}, folded ? '▸' : '▾'), h('span', {class: 'nm'}, g.key + '.*'),
                     h('span', {class: 'n', title: g.items.length + ' categories, ' + num(gn) + ' artifacts'}, g.items.length + ' · ' + num(gn)));
        head.addEventListener('click', function () { tocFold[g.key] = !tocFold[g.key]; renderToc(); });
        box.appendChild(head);
        if (folded && !(sel && sel.indexOf(g.key + '.') === 0)) return;
      }
      var ul = h('div', {class: 'cbr-toc-items' + (g.key ? ' in' : '')});
      g.items.forEach(function (x) {
        var info = catInfo(x[0]);
        var label = g.key ? x[0].slice(g.key.length + 1) : x[0];
        var b = h('button', {type: 'button', class: 'cbr-toc-item' + (sel === x[0] ? ' on' : ''),
                             title: x[0] + (info && info.name ? ' - ' + info.name : '')},
                  h('span', {class: 'nm'}, label), h('span', {class: 'n'}, num(x[1])));
        b.addEventListener('click', function () { pickCategory(sel === x[0] ? '' : x[0]); });
        ul.appendChild(b);
      });
      box.appendChild(ul);
    });
    if (!shown.length) box.appendChild(h('div', {class: 'cbr-muted', style: 'padding:6px'}, f ? 'No category matches the filter.' : 'No category to show.'));
  }
  function pickCategory(alias) {
    st.cats = alias || '';
    st.sort = '';
    st.dir = '';
    pickerLabel('cats');
    if (options) buildPicker('cats');
    buildFavourites();
    if (st.view !== 'browse') setView('browse'); else run();
  }
  function renderCatHead() {
    var box = $('cbr-cat-head');
    box.innerHTML = '';
    var sel = st.cats;
    var words = st.q.trim();
    if (!sel && !words) {
      // nothing picked: what this server holds and how it is organised
      var o = options || {repos: [], cats: [], total: 0};
      var intro = h('div', {class: 'cbr-intro'});
      intro.appendChild(h('h2', {}, 'What is here'));
      intro.appendChild(h('p', {}, num(o.total) + ' artifacts in ' + o.cats.length + ' categories of ' + o.repos.length +
        ' repositories' + (last && last.total !== o.total ? ' - ' + num(last.total) + ' kept by the repositories and dates picked' : '') + '.'));
      intro.appendChild(h('p', {}, 'A ', h('b', {}, 'repository'), ' is a folder (a git repository, a shared folder) that holds ',
        h('b', {}, 'categories'), ' - one kind of thing each: a customer, a deal, a GPU, a data centre, a task, a report. ',
        'A category holds ', h('b', {}, 'artifacts'), ': one folder per thing, with its meta (', h('code', {}, '_cmeta'), ': who, when, tags), ',
        'its description (', h('code', {}, '_desc'), ': the facts and the connections to other artifacts) and its files - dated records live in ',
        h('code', {}, 'ck/YYYYMMDD/'), ', one folder per day the facts were observed, so nothing is ever overwritten. ',
        'Every artifact has an address, its ', h('b', {}, 'cRef'), ' (', h('code', {}, 'category::alias,UID'), '), that any page, document or tool can point at.'));
      intro.appendChild(h('p', {class: 'cbr-muted'}, 'Pick a category on the left to see its artifacts, type words above to search across them, ' +
        'or open the Graph tab to see how they connect. Click an artifact for its page: its text, its connections, its files.'));
      if (o.repos && o.repos.length) {
        var rp = h('div', {class: 'cbr-intro-repos'}, h('span', {class: 'cbr-muted'}, 'Repositories: '));
        pickList('repos').forEach(function (x) {
          var alone = picked('repos').length === 1 && picked('repos')[0] === x[0];
          var c = h('button', {type: 'button', class: 'cbr-chip' + (alone ? ' on' : (isTicked('repos', x[0]) ? '' : ' off')),
                               title: num(x[1]) + ' artifacts - click to keep this repository alone, again for the usual ones'},
                    x[0] + ' (' + num(x[1]) + ')');
          c.addEventListener('click', function () {
            st.repos = alone ? DEFAULT_PICK.repos : x[0];
            pickerLabel('repos'); if (options) buildPicker('repos'); run();
          });
          rp.appendChild(c);
        });
        intro.appendChild(rp);
      }
      box.appendChild(intro);
      return;
    }
    var head = h('div', {class: 'cbr-cat-title'});
    if (sel) {
      var info = catInfo(sel);
      head.appendChild(h('h2', {}, sel));
      if (info && (info.name || info.desc)) {
        head.appendChild(h('p', {class: 'cbr-cat-desc'}, (info.name ? info.name : '') + (info.name && info.desc ? ' - ' : '') + (info.desc || '')));
      }
      var line = h('p', {class: 'cbr-muted'}, num(last ? last.total : 0) + ' artifact' + (last && last.total === 1 ? '' : 's') +
        (words ? ' matching "' + words + '"' : '') + (info && info.repos ? ' in ' + info.repos.map(function (x) { return x[0]; }).join(', ') : '') + ' · ');
      if (info && info.uid) {
        line.appendChild(h('a', {href: crefUrl('category', sel, info.uid), title: 'The category itself: its definition, its commands'}, 'the category\'s page'));
        line.appendChild(document.createTextNode(' · '));
      }
      line.appendChild(focusListLink());
      line.appendChild(document.createTextNode(' · '));
      var x = h('button', {type: 'button', class: 'cbr-link'}, 'all categories');
      x.addEventListener('click', function () { pickCategory(''); });
      line.appendChild(x);
      if (CFG.edit) {                            // a viewer who may write: a new artifact of this category
        line.appendChild(document.createTextNode(' · '));
        var nb = h('button', {type: 'button', class: 'cbr-mini', title: 'A new artifact of this category: its name, its tags, its repository'}, '+ new ' + sel);
        nb.addEventListener('click', function () { newArtifactForm(head, sel, {repo: lastRepo(), tags: ''}); });
        line.appendChild(nb);
      }
      head.appendChild(line);
    } else {
      head.appendChild(h('h2', {}, 'Matching "' + words + '"'));
      head.appendChild(h('p', {class: 'cbr-muted'}, num(last ? last.total : 0) + ' artifacts across the categories on the left - pick one to narrow · ', focusListLink()));
    }
    box.appendChild(head);
  }
  // A new artifact (2026-11-03): one small form - the name, the tags, the repository, a tick for today's date in
  // front of the name (-dt; on by default for a category that names its artifacts by their date, 2026-11-05) - made
  // by the category's own "add" on the server, then its page opens. The repositories offered are the ones this
  // viewer may write to (CFG.edit: everything, or the patterns of the host's grant).
  function globMatch(s, p) {
    return new RegExp('^' + p.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*').replace(/\?/g, '.') + '$').test(s);
  }
  function writableRepos() {
    var all = (options && options.repos ? options.repos : []).map(function (x) { return x[0]; }).filter(function (r) { return r !== '(registry)'; });
    if (CFG.edit === true) return all;
    var pats = Array.isArray(CFG.edit) ? CFG.edit : [];
    return all.filter(function (r) { return pats.some(function (p) { return globMatch(r.toLowerCase(), String(p).toLowerCase()); }); });
  }
  // the repository of the last new artifact, kept as alias,UID (2026-12-14): chosen again by its UID, under its name of
  // today; a bare alias kept before is chosen by its name and kept as alias,UID from then on
  function lastRepo() {
    var v = '';
    try { v = localStorage.getItem('cbr-new-repo') || ''; } catch (e) { return ''; }
    var uids = (options && options.repo_uids) || {}, u = uidOf(v), r;
    if (u) {
      for (r in uids) if (Object.prototype.hasOwnProperty.call(uids, r) && String(uids[r]).toLowerCase() === u) return r;
      return '';
    }
    if (v && uids[v]) { try { localStorage.setItem('cbr-new-repo', v + ',' + String(uids[v]).toLowerCase()); } catch (e) { /* private mode */ } }
    return v;
  }
  function newArtifactForm(anchor, cat, preset) {
    var old = root.querySelector('.cbr-newform');
    if (old) { old.remove(); return; }
    var f = h('form', {class: 'cbr-newform'});
    var name = h('input', {type: 'text', required: 'required', autocomplete: 'off', placeholder: 'the name'});
    var tags = h('input', {type: 'text', autocomplete: 'off', placeholder: 'tags, comma-separated'});
    tags.value = preset.tags || '';
    var dated = ((options && options.categories) || []).some(function (c) { return c.alias === cat && c.dated; });
    var dt = h('input', {type: 'checkbox'});
    dt.checked = dated;
    var repo = h('select', {});
    var repos = writableRepos();
    repos.forEach(function (r) {
      var o = h('option', {value: r}, r);
      if (r === preset.repo) o.selected = true;
      repo.appendChild(o);
    });
    var msg = h('span', {class: 'cbr-emsg'});
    var ok = h('button', {type: 'submit', class: 'cbr-btn'}, 'Create');
    var no = h('button', {type: 'button', class: 'cbr-copy'}, 'cancel');
    no.addEventListener('click', function () { f.remove(); });
    f.appendChild(h('div', {class: 'cbr-newform-title'}, 'New ' + cat));
    f.appendChild(h('label', {}, 'Name', name));
    f.appendChild(h('label', {}, 'Tags', tags));
    f.appendChild(h('label', {}, 'Repository', repo));
    f.appendChild(h('label', {class: 'cbr-newform-dt'}, dt, ' today\'s date in front of the name (-dt)'));
    f.appendChild(h('div', {class: 'cbr-newform-acts'}, ok, no, msg));
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!repos.length) { msg.textContent = 'no repository you may write to is shown here'; return; }
      msg.textContent = '';
      ok.disabled = true;
      call('create', {cat: cat, repo: repo.value, alias: name.value.trim(), tags: tags.value, dt: dt.checked ? 1 : 0}, 'creating ' + name.value.trim()).then(function (r) {
        try { localStorage.setItem('cbr-new-repo', r.repo + (r.repo_uid ? ',' + r.repo_uid : '')); } catch (x) {}
        window.location.href = crefUrl(r.cat, r.created, r.uid);
      }).catch(function (err) { ok.disabled = false; msg.textContent = err.message; });
    });
    anchor.appendChild(f);
    name.focus();
  }
  function renderBrowse() {
    renderToc();
    renderCatHead();
    var tb = $('cbr-table').querySelector('tbody');
    tb.innerHTML = '';
    var wrap = root.querySelector('.cbr-tablewrap');
    var showTable = !!(st.cats || st.q.trim());
    wrap.hidden = !showTable;
    $('cbr-facets').hidden = !showTable;
    if (!showTable) return;
    $('cbr-table').classList.toggle('one-cat', !!st.cats);
    COLS.forEach(function (c) { $('cbr-table').classList.toggle('no-' + c, !colOn(c)); });
    last.rows.forEach(function (r) {
      // found through a file that holds every word: the row opens the artifact on it, and names the files under the
      // artifact's name (the file search, as in the Search tab)
      var best = r.files && r.files.length && r.files[0].best ? r.files[0].rel : '';
      var url = crefUrl(r.cat, r.alias, r.uid, best);
      var a = h('td', {class: 'alias'});
      a.appendChild(h('a', {class: 'cbr-a', href: url, html: hl(r.alias), title: best ? 'open the artifact on ' + best : 'open the artifact'}));
      if (r.name && r.name !== r.alias) a.appendChild(h('span', {class: 'nm', html: hl(r.name)}));
      if (r.migrated_to) a.appendChild(h('span', {class: 'cbr-badge'}, 'migrated'));
      if (r.dated) a.appendChild(h('span', {class: 'cbr-dated', title: 'Its dated records (ck/YYYYMMDD/ folders): ' + datedText(r.dated)},
                                   r.dated.n ? r.dated.n + (r.dated.of ? '/' + r.dated.of : '') + ' dated · ' + r.dated.last : 'not dated yet'));
      if (r.files && r.files.length) a.appendChild(filesLine(r));
      var tags = h('td', {class: 'tags'});
      (r.tags || []).slice(0, 6).forEach(function (t) { tags.appendChild(chip(t)); });
      var tr = h('tr', {}, a, h('td', {class: 'cat'}, r.cat), h('td', {class: 'repo'}, r.repo || '(registry)'), tags,
                 h('td', {class: 'when'}, r.created), h('td', {class: 'when updated'}, r.updated), h('td', {class: 'acts'}, rowOpen(r)));
      rowLink(tr, url);
      tb.appendChild(tr);
    });
    if (!last.rows.length) tb.appendChild(h('tr', {}, h('td', {colspan: '7', class: 'cbr-muted'}, 'Nothing matches.')));
    $('cbr-table').querySelectorAll('th[data-sort]').forEach(function (th) {
      var key = th.getAttribute('data-sort');
      var dated = key === 'alias' && last.sort === 'dated';     // the Artifact column's third order
      var on = key === last.sort || dated;
      th.classList.toggle('sorted', on);
      th.title = key === 'alias' ? 'Click: by name A to Z, Z to A, then the names without a date first and the dated ones newest first' : '';
      th.textContent = th.getAttribute('data-label') + (dated ? ' · undated, then newest' : (on ? (last.dir === 'desc' ? ' ▾' : ' ▴') : ''));
    });
    renderFacets();
    pager('browse');
  }
  // the hot tags (2026-11-12, the user: "Hot tags to cserver.browse on top of tags ... add/edit/remove them there ...
  // a set of hot tags to search"): browse_hot_tags of the server's config - the same on every device, on /settings
  // too -, the row above the Tags: one click prunes the search by a tag, again takes it out, each with the number of
  // the results that have it; a viewer who may write edits them here - a rename and a delete on each, "+ tag" (commas:
  // several), each change saved at once, "done"
  var hotEditing = false, hotBusy = false, hotSaid = '';
  function hotRow(counts) {
    var list = (CFG.hot_tags || []).slice();
    if (!list.length && !CFG.star) return null;
    var applied = tagWords();
    var sec = h('div', {class: 'cbr-facet cbr-hotrow'}, h('span', {class: 'cbr-facet-name'}, 'Hot tags:'));
    function save(next, what) {
      if (hotBusy) return;
      hotBusy = true;
      call('hot_tags', {tags: next}, null).then(function (r) {
        CFG.hot_tags = r.hot_tags || [];
        hotSaid = r.changed ? what : 'nothing changed';
      }).catch(function (e) { hotSaid = e.message; })
        .finally(function () { hotBusy = false; renderFacets(); });
    }
    function box(value, place, ok) {
      return tagBox(value, place, ok, renderFacets);
    }
    function split(v) {
      var out = [];
      String(v || '').split(',').forEach(function (x) { x = x.trim(); if (x && out.indexOf(x) < 0) out.push(x); });
      return out;
    }
    list.forEach(function (t, i) {
      if (hotEditing) {
        var c = h('span', {class: 'cbr-chip cbr-tagedit cbr-hot'}, h('span', {class: 'cbr-tagtext'}, t));
        var rn = h('button', {type: 'button', class: 'cbr-tagbtn', title: 'Rename the hot tag ' + t, 'aria-label': 'Rename ' + t}, '✎');
        var rm = h('button', {type: 'button', class: 'cbr-tagbtn cbr-tagdel', title: 'Not a hot tag any more: ' + t, 'aria-label': 'Delete ' + t}, '✕');
        rn.addEventListener('click', function () {
          var inp = box(t, 'the new name of ' + t, function (v) {
            var parts = split(v);
            if (!parts.length || (parts.length === 1 && parts[0] === t)) { renderFacets(); return; }
            save(list.slice(0, i).concat(parts, list.slice(i + 1)), 'renamed ' + t + ' to ' + parts.join(', '));
          });
          c.replaceWith(inp);
          inp.focus();
          inp.select();
        });
        rm.addEventListener('click', function () { save(list.filter(function (x, j) { return j !== i; }), 'deleted ' + t); });
        c.appendChild(rn);
        c.appendChild(rm);
        sec.appendChild(c);
        return;
      }
      var word = 'tag:' + quoteIf(t), on = applied.indexOf(word) >= 0, n = counts[t] || 0;
      var b = h('button', {type: 'button', class: 'cbr-chip cbr-hot' + (on ? ' on' : '') + (n || on ? '' : ' zero'),
                           title: on ? word + ' narrows the search - click to take it out'
                                     : num(n) + ' of these results have the tag ' + t + ' - click to narrow'},
                t + ' ', h('span', {class: 'n'}, on ? '×' : String(n)));
      b.addEventListener('click', function () { if (on) dropFromQuery([word]); else addToQuery(word); });
      sec.appendChild(b);
    });
    if (CFG.star) {
      if (!hotEditing) {
        var eb = h('button', {type: 'button', class: 'cbr-link cbr-hotedit', title: 'Add, rename or delete the hot tags'},
                   list.length ? 'edit' : '+ hot tags');
        eb.addEventListener('click', function () {
          hotEditing = true;
          hotSaid = '';
          renderFacets();
          var a = $('cbr-facets').querySelector('.cbr-hotadd');      // none yet: the box of a new one at once
          if (!list.length && a) a.click();
        });
        sec.appendChild(eb);
      } else {
        var add = h('button', {type: 'button', class: 'cbr-mini cbr-hotadd', title: 'A new hot tag (commas between several)'}, '+ tag');
        add.addEventListener('click', function () {
          var inp = box('', 'a new hot tag (commas: several)', function (v) {
            var parts = split(v);
            if (!parts.length) { renderFacets(); return; }
            save(list.concat(parts), 'added ' + parts.join(', '));
          });
          sec.insertBefore(inp, add);
          inp.focus();
        });
        var done = h('button', {type: 'button', class: 'cbr-mini', title: 'The hot tags as they are now'}, 'done');
        done.addEventListener('click', function () { hotEditing = false; hotSaid = ''; renderFacets(); });
        sec.appendChild(add);
        sec.appendChild(done);
        if (hotSaid) sec.appendChild(h('span', {class: 'cbr-muted cbr-lmsg'}, hotSaid));
      }
    }
    return sec;
  }
  function renderFacets() {
    var box = $('cbr-facets');
    box.innerHTML = '';
    // (no facets - nothing found -: still the hot tags and the tags applied, so that a tag can be taken out again)
    var facets = last.facets || {};
    var counts = {};
    (facets.tag || []).forEach(function (x) { counts[x[0]] = x[1]; });
    var hot = hotRow(counts);
    if (hot) box.appendChild(hot);
    FACETS.forEach(function (f) {
      var vals = facets[f[0]] || [];
      var applied = f[0] === 'tag' ? tagWords() : [];
      if (f[0] === 'repo' && vals.length < 2) return;
      if (!vals.length && !applied.length) return;
      var sec = h('div', {class: 'cbr-facet'}, h('span', {class: 'cbr-facet-name'}, f[1] + ':'));
      // the tags the query narrows by: each one out with its x, all of them with "clear tags" - the category, the
      // repositories, the dates and the other words stay
      if (applied.length) {
        applied.forEach(function (w) {
          var c = h('button', {type: 'button', class: 'cbr-chip on cbr-tagword', title: w + ' - click to take it out'}, w + ' ',
                    h('span', {class: 'x', 'aria-hidden': 'true'}, '×'));
          c.addEventListener('click', function () { dropFromQuery([w]); });
          sec.appendChild(c);
        });
        var clr = h('button', {type: 'button', class: 'cbr-link cbr-cleartags',
                               title: 'Take every tag out of the search - the category and the rest stay'}, 'clear tags');
        clr.addEventListener('click', function () { dropFromQuery(tagWords()); });
        sec.appendChild(clr);
        if (vals.length) sec.appendChild(h('span', {class: 'cbr-facet-sep', 'aria-hidden': 'true'}, '|'));
      }
      var lim = facetOpen[f[0]] ? vals.length : 8;
      vals.slice(0, lim).forEach(function (x) {
        var b = h('button', {type: 'button', class: 'cbr-chip', title: f[1] + ' ' + x[0] + ': ' + num(x[1]) + ' - click to narrow'},
                  x[0] + ' ', h('span', {class: 'n'}, String(x[1])));
        b.addEventListener('click', function () { applyFacet(f[0], x[0]); });
        sec.appendChild(b);
      });
      if (vals.length > 8) {
        var more = h('button', {type: 'button', class: 'cbr-link more'}, facetOpen[f[0]] ? 'fewer' : '+ ' + (vals.length - 8) + ' more');
        more.addEventListener('click', function () { facetOpen[f[0]] = !facetOpen[f[0]]; renderFacets(); });
        sec.appendChild(more);
      }
      box.appendChild(sec);
    });
  }
  function applyFacet(kind, v) {
    if (kind === 'cat') {
      pickCategory(v);
    } else if (kind === 'repo') {
      st.repos = v;
      pickerLabel('repos');
      if (options) buildPicker('repos');
      run();
    } else if (kind === 'tag') {
      addToQuery('tag:' + quoteIf(v));
    } else if (kind === 'year') {
      if (!/^\d{4}$/.test(v)) return;
      st.after = v + '-01-01';
      st.before = (parseInt(v, 10) + 1) + '-01-01';
      $('cbr-after').value = st.after;
      $('cbr-before').value = st.before;
      run();
    } else if (kind === 'generator') {
      addToQuery(v === '(none)' ? '-has:generator' : 'generator.method:' + v);
    }
  }

  /* ------------------------------------------------------------------ the detail of one artifact */
  function cmdLine(text) {
    var b = h('button', {type: 'button', class: 'cbr-copy', title: 'Copy'}, 'copy');
    b.addEventListener('click', function () { copy(text, b); });
    return h('div', {class: 'cbr-cmd'}, h('code', {}, text), b);
  }
  var detailToken = 0;       // a later open or a close wins over an answer still on its way
  var detailFlash = null;    // what a change made in the panel said, shown when the panel is drawn again (2026-11-10)
  function openDetail(uid, file) {
    if (!uid) return;
    st.uid = uid;
    st.file = file || '';
    var my = ++detailToken;
    call('artifact', {uid: uid, as_at: st.as_at}, 'reading the artifact').then(function (d) {
      if (my !== detailToken) return;
      st.cref = crefOf(d.row.cat_uid, d.row.uid);   // the address names it once its category is known
      syncUrl();
      subtitle({index: d.index});
      var box = $('cbr-detail');
      box.innerHTML = '';
      var close = h('button', {type: 'button', class: 'cbr-d-close', title: 'Close (Esc)'}, '×');
      close.addEventListener('click', closeDetail);
      var full = h('a', {class: 'cbr-btn cbr-d-full', href: crefUrl(d.row.cat, d.row.alias, d.row.uid), title: 'The page of this artifact'}, 'Open full view');
      box.appendChild(h('div', {class: 'cbr-d-head'}, h('h2', {}, d.row.alias), full, close));
      if (detailFlash && detailFlash.uid === uid) box.appendChild(h('div', {class: 'cbr-d-flash'}, detailFlash.text));
      detailFlash = null;
      if (d.row.name && d.row.name !== d.row.alias) box.appendChild(h('div', {class: 'cbr-d-name'}, d.row.name));
      box.appendChild(cmdLine(d.cref));
      var facts = h('table', {class: 'cbr-d-facts'});
      var catLink = h('a', {href: pageUrl({view: 'browse', cats: d.row.cat}), title: 'Every artifact of this category'}, d.row.cat);
      var repoLink = d.row.repo ? h('a', {href: pageUrl({view: 'browse', repos: d.row.repo}), title: 'Every artifact of this repository'}, d.row.repo)
                                : document.createTextNode('(registry)');
      var origin = d.origin || {};
      var originCell = origin.url ? h('a', {href: origin.url, target: '_blank', rel: 'noopener', title: origin.url},
                                      (origin.kind === 'github' ? 'GitHub: ' : '') + (origin.label || origin.url))
                                  : document.createTextNode(origin.label || 'none');
      [['Category', catLink], ['Repository', repoLink], ['Origin', originCell], ['UID', d.row.uid],
       ['Created', d.row.created], ['Updated', d.row.updated], ['Path', d.path || '']].forEach(function (x) {
        if (x[1]) facts.appendChild(h('tr', {}, h('td', {}, x[0]), h('td', {}, x[1])));
      });
      box.appendChild(facts);
      if (CFG.open && OPEN.some(function (w) { return CFG.open[w[0]]; })) box.appendChild(openBar(d.row.uid));
      if (d.edit && window.cmetaMove) {               // "Move to" (2026-11-11): into another repository, Undo after
        var mvb = h('button', {type: 'button', class: 'cbr-btn cbr-d-move', title: 'Move it to another repository: same name, same UID, same files'}, 'Move to another repository ...');
        mvb.addEventListener('click', function () { openMove(d.row.uid); });
        box.appendChild(h('div', {class: 'cbr-d-open'}, mvb));
      }
      if (d.row.migrated_to) {
        var m = h('p', {}, 'Migrated to ');
        if (d.migrated_to_uid) {
          var go = h('a', {href: '#'}, d.row.migrated_to);
          go.addEventListener('click', function (e) { e.preventDefault(); openDetail(d.migrated_to_uid); });
          m.appendChild(go);
        } else m.appendChild(document.createTextNode(d.row.migrated_to));
        box.appendChild(m);
      }
      // the tags (2026-11-10: edited here too - the chips, "edit tags" opens a field with all of them in order)
      var canList = !!d.edit;                       // the lists and the tags: a viewer who may write to the artifact
      if ((d.row.tags && d.row.tags.length) || canList) box.appendChild(tagsRow(d));
      box.appendChild(focusBar(crefOf(d.row.cat_uid, d.row.uid)));
      if (d.slides) {
        box.appendChild(h('p', {}, h('a', {href: pageUrl({slides: crefOf(d.row.cat_uid, d.row.uid)}), title: 'Its views of this page, one after the other in the full window'},
                                    'Present its ' + d.slides + ' slide' + (d.slides === 1 ? '' : 's'))));
      }
      if (d.as_at && d.known_from && d.known_from > d.as_at) {
        box.appendChild(h('p', {class: 'cbr-d-asat'}, 'Not yet known on ' + d.as_at + ': it is known from ' + d.known_from + '.'));
      }
      if (d.waiting && d.waiting.length && window.cmetaWords) {
        box.appendChild(wordsBox(d.waiting.map(function (r) { return {uid: r.uid, record: r.record, may: r.may, used: r.used, others: r.others}; }), loadWaiting));
      }
      if (d.dated) box.appendChild(datedBox(d));
      // the texts (2026-11-10): README.md, _info.md, the file the view names - as the artifact page renders them;
      // edited in place by a viewer who may save files here (the user: "edit Readme/_note in the sub-view too"), a
      // missing README.md or _info.md made the same way
      var canText = !!d.edit && !!d.files;          // the texts are saved through the file browser, under its rules
      var texts = d.texts || [];
      if (texts.length || canText) {
        box.appendChild(h('h3', {}, 'Text'));
        texts.forEach(function (t) {
          var tx = h('div', {class: 'cbr-d-text'});
          tx.innerHTML = t.html;
          var wrap = h('div', {class: 'cbr-d-tblock', 'data-rel': t.rel}, h('div', {class: 'cbr-d-tname'}, t.rel), tx);
          var bar = h('div', {class: 'cbr-d-tbar'});
          var more = h('button', {type: 'button', class: 'cbr-mini cbr-d-more'}, 'more');
          more.addEventListener('click', function () { var open = wrap.classList.toggle('open'); more.textContent = open ? 'less' : 'more'; });
          bar.appendChild(more);
          if (canText) {
            var eb = h('button', {type: 'button', class: 'cbr-mini cbr-d-tedit', title: 'Edit ' + t.rel + ' here (Ctrl+S saves)'}, 'edit');
            eb.addEventListener('click', function () { textEdit(d, t.rel, wrap, false); });
            bar.appendChild(eb);
          }
          wrap.appendChild(bar);
          box.appendChild(wrap);
          // "more" only when the text is cut (measured once the panel is shown)
          requestAnimationFrame(function () { if (tx.scrollHeight <= tx.clientHeight + 4) more.hidden = true; });
        });
        if (canText) {
          var have = texts.map(function (t) { return String(t.rel).toLowerCase(); });
          var row = h('div', {class: 'cbr-d-tnew'});
          TEXT_NEW.forEach(function (n) {
            if (n.names.some(function (x) { return have.indexOf(x.toLowerCase()) >= 0; })) return;
            var nb = h('button', {type: 'button', class: 'cbr-mini', title: n.hint}, '+ ' + n.names[0]);
            nb.addEventListener('click', function () {
              var ex = box.querySelector('.cbr-d-tblock.cbr-new[data-rel="' + n.names[0] + '"]');
              if (ex) { var ta = ex.querySelector('textarea'); if (ta) ta.focus(); return; }
              var blk = h('div', {class: 'cbr-d-tblock cbr-new', 'data-rel': n.names[0]}, h('div', {class: 'cbr-d-tname'}, n.names[0]));
              box.insertBefore(blk, row);
              textEdit(d, n.names[0], blk, true);
            });
            row.appendChild(nb);
          });
          if (row.childNodes.length) box.appendChild(row);
        }
      }
      // the connections apart (2026-11-10): with (both name each other), to (this _desc only), from (the other's only);
      // the AI uses; each with a picker and x where this viewer may write
      var links = d.connections || [];
      var withL = links.filter(function (c) { return c.mutual; }), toL = links.filter(function (c) { return !c.mutual; });
      var fromL = (d.incoming || []).filter(function (c) { return !c.mutual; });
      var nFrom = (d.incoming_total || (d.incoming || []).length) - ((d.incoming || []).length - fromL.length);
      editList(box, d, 'Connected with', withL, {key: 'connections', both: true, hint: 'connect with: type a name or a word, pick one, ";" for the next - both name each other'});
      editList(box, d, 'Connected to', toL, {key: 'connections', both: false, hint: 'connect to: type a name or a word, pick one - this artifact\'s _desc only'});
      linkList(box, 'Uses', d.uses, function (c) { return c.ref; });
      editList(box, d, 'AI uses (reads the memory and skills of)', d.ai_uses || [], {key: 'ai_uses', both: false, hint: 'an AI context: its short name, a name or a cRef'});
      if (d.index && d.index.ready) {
        linkList(box, 'Connected from', fromL, null, nFrom);
      } else if (d.index) {
        box.appendChild(h('h3', {}, 'Connected from'));
        box.appendChild(h('p', {class: 'cbr-muted'}, 'The connections are still being read (' + num(d.index.done) +
          ' of ' + num(d.index.total) + ' artifacts) - open this artifact again in a moment.'));
      }
      if (d.files) {
        box.appendChild(h('h3', {}, 'Files'));
        var fbox = h('div', {class: 'cbr-files'});
        var fbtn = h('button', {type: 'button', class: 'cbr-btn'}, 'List the files');
        fbtn.addEventListener('click', function () { listFiles(d.row.uid, fbox, fbtn); });
        box.appendChild(fbtn);
        box.appendChild(fbox);
        if (st.file) listFiles(d.row.uid, fbox, fbtn, st.file);
      }
      box.appendChild(h('h3', {}, 'Commands'));
      (d.commands || []).forEach(function (c) { box.appendChild(cmdLine(c)); });
      box.appendChild(h('h3', {}, 'Meta (_cmeta)'));
      box.appendChild(codePre(JSON.stringify(d.meta, null, 2), '_cmeta.json'));
      var canEdit = d.edit && d.files;             // the editor saves through the file browser
      if (canEdit && d.meta_file) box.appendChild(editRow(d.row.uid, d.meta_file, fbox, fbtn, false));
      if (d.desc) {
        box.appendChild(h('h3', {}, 'Description (' + d.desc_file + ')'));
        box.appendChild(codePre(JSON.stringify(d.desc, null, 2), '_desc.json'));
        if (canEdit && d.desc_file) box.appendChild(editRow(d.row.uid, d.desc_file, fbox, fbtn, false));
      } else if (canEdit) {
        box.appendChild(editRow(d.row.uid, '_desc.yaml', fbox, fbtn, true));
      }
      box.hidden = false;
      box.scrollTop = 0;
    }).catch(function (e) { showError(e.message); });
  }
  function closeDetail() {
    detailToken++;
    $('cbr-detail').hidden = true;
    st.uid = st.cref = st.file = '';
    syncUrl();
  }
  // Open the folder on this machine (a browser on the server's own machine only): file manager, shell, Far
  var OPEN = [['folder', 'Open folder', 'Open this folder in the file manager'],
              ['shell', 'Shell', 'A terminal in this folder'],
              ['far', 'Far', 'Far Manager in this folder']];
  // The same buttons on every row of a list (2026-11-03): short, after the artifact; a row's click opens the
  // artifact, a button's does not. What happened shows in a notice that fades. Since 2026-11-11 also Move, for a
  // viewer who may write (the dialog of move.js lists where it may go).
  function rowOpen(r) {
    var uid = r.uid;
    // a row with files the search found: the buttons open at the first of them (Far's cursor on it, selected in
    // Explorer / Finder, a shell in its folder)
    var at = r.files && r.files.length ? r.files[0].rel : '';
    var box = h('span', {class: 'cbr-row-open'});
    OPEN.forEach(function (w) {
      if (!CFG.open || !CFG.open[w[0]]) return;
      var b = h('button', {type: 'button', class: 'cbr-mini', title: w[2] + (at ? ' - at ' + at : '')}, w[0] === 'folder' ? 'Folder' : w[1]);
      b.addEventListener('click', function (e) {
        e.stopPropagation();
        call('open', {uid: uid, what: w[0], rel: at}, null)
          .then(function () { toast((w[0] === 'folder' ? 'The folder' : w[1]) + ' opened on this machine'); })
          .catch(function (err) { toast(err.message, true); });
      });
      box.appendChild(b);
    });
    if (CFG.edit && window.cmetaMove) {
      var mv = h('button', {type: 'button', class: 'cbr-mini cbr-move', title: 'Move it to another repository (same name, same UID)'}, 'Move');
      mv.addEventListener('click', function (e) { e.stopPropagation(); openMove(uid); });
      box.appendChild(mv);
    }
    return box;
  }
  // "Move to" (2026-11-11): the dialog of move.js; after the move (and after its Undo) the list is read again and the
  // detail panel of the artifact, when it is open, too
  function openMove(uid) {
    window.cmetaMove({
      api: function (action, params) { return call(action, params, null); },
      uid: uid, dark: root.classList.contains('dark'),
      done: function () {
        run(true);
        if (st.uid === uid) openDetail(uid);
      }
    });
  }
  // The tags and updated columns of the Browse list: off by default, so that the list stays compact; the boxes of its
  // header turn them on, and the browser remembers them
  var COLS = ['tags', 'updated'];
  function colOn(col) { try { return localStorage.getItem('cbr-browse-' + col) === '1'; } catch (e) { return false; } }
  var toastTimer = null;
  function toast(text, bad) {
    var t = $('cbr-toast');
    if (!t) { t = h('div', {id: 'cbr-toast', class: 'cbr-toast', role: 'status', 'aria-live': 'polite'}); root.appendChild(t); }
    t.textContent = text;
    t.className = 'cbr-toast show' + (bad ? ' bad' : '');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.className = 'cbr-toast' + (bad ? ' bad' : ''); }, bad ? 6000 : 2500);
  }
  function openBar(uid) {
    var bar = h('div', {class: 'cbr-d-open'});
    var msg = h('span', {class: 'msg', 'aria-live': 'polite'});
    OPEN.forEach(function (w) {
      if (!CFG.open[w[0]]) return;
      var b = h('button', {type: 'button', class: 'cbr-btn', title: w[2]}, w[1]);
      b.addEventListener('click', function () {
        msg.className = 'msg';
        msg.textContent = 'opening...';
        call('open', {uid: uid, what: w[0]}, null)
          .then(function () { msg.textContent = (w[0] === 'folder' ? 'the folder' : w[1]) + ' opened on this machine'; })
          .catch(function (e) { msg.className = 'msg bad'; msg.textContent = e.message; });
      });
      bar.appendChild(b);
    });
    bar.appendChild(msg);
    return bar;
  }
  // "Focus graph", one action wherever artifacts are listed or shown: the Graph in the full window on exactly those -
  // of a list what it lists (the same query), of an artifact that one with what connects to it (what stands around
  // them is a choice there: only these, with what connects to them, within the whole cloud)
  function focusListLink() {
    var a = h('a', {href: listGraphUrl(), class: 'cbr-focusgraph', title: 'Exactly these artifacts drawn with their connections, in the full window'}, 'Focus graph');
    a.addEventListener('click', function (e) {
      if (newTabClick(e)) return;
      e.preventDefault();
      st.focus = st.depth = st.around = st.group = st.open = '';
      setFull(true, st.view);
    });
    return a;
  }
  function listGraphUrl() {
    var u = new URL(window.location.href);
    ['cref', 'uid', 'file', 'focus', 'depth', 'around', 'group', 'open', 'sort', 'dir'].forEach(function (k) { u.searchParams.delete(k); });
    u.searchParams.set('view', 'graph'); u.searchParams.set('full', '1');
    return u.toString();
  }
  // the full window on, and off again: back to the list it was opened from, to the page of the artifact it was opened
  // from (another page of this server: the browser's own way back), else to the Graph tab
  var fullFrom = '';
  function setFull(on, from, stay) {           // stay: the tab as it is (the slides show any of them)
    st.full = on ? '1' : '';
    fullFrom = on ? (from || '') : '';
    root.classList.toggle('full', on);
    document.documentElement.style.overflow = on ? 'hidden' : '';
    var b = $('cbr-g-full');
    b.textContent = on ? 'Back' : 'Full window';
    b.title = on ? 'Leave the full window (Esc)' : 'The graph in the full window';
    b.classList.toggle('on', on);
    if (st.view !== 'graph' && !stay) setView('graph');
    else if (st.view !== 'graph') syncUrl();
    else { syncUrl(); showWhat(); if (graph) { graph.resize(); graph.fit(); } }
  }
  function leaveFull() {
    var to = fullFrom;
    if (to === 'page' && window.history.length > 1) { window.history.back(); return; }
    setFull(false);
    if (to && to !== 'page' && to !== 'graph') { st.around = ''; st.focus = st.depth = ''; setView(to); }
  }
  // what the view shows, in words
  function whatText() {
    var bits = [];
    if (st.focus) bits.push(gdata && gdata.focus ? gdata.focus.alias : st.focus);
    else {
      if (st.q.trim()) bits.push('"' + st.q.trim() + '"');
      if (st.cats) bits.push(st.cats);
      if (st.repos && !samePick(pickNames('repos'), st.repos, DEFAULT_PICK.repos)) bits.push('in ' + st.repos);
      if (st.after) bits.push('after ' + st.after);
      if (st.before) bits.push('before ' + st.before);
      if (!bits.length) bits.push('every artifact here');
    }
    return bits.join(' · ');
  }
  // (the full window says it beside the switches: the search bar is not there; a focus has its own mark)
  function showWhat() {
    var el = $('cbr-g-what');
    el.textContent = whatText();
    el.hidden = !st.full || !!st.focus;
  }
  // the depth of a focus: everything within N connections of the artifact
  function depthSelect(cur) {
    var sel = h('select', {title: 'How many connections away'});
    [1, 2, 3, 4, 5, 6, GCFG.depth_max].forEach(function (v) {
      var o = h('option', {value: String(v)}, v === GCFG.depth_max ? 'all' : String(v));
      if (String(v) === String(cur || 2)) o.selected = true;
      sel.appendChild(o);
    });
    return sel;
  }
  function focusBar(ref) {
    var sel = depthSelect(st.depth);
    var b = h('button', {type: 'button', class: 'cbr-btn cbr-primary', title: 'This artifact with what connects to it, drawn in the full window'}, 'Focus graph');
    b.addEventListener('click', function () {
      var from = st.view;
      st.around = '';
      if (st.view === 'graph') { focusOn(ref, sel.value); if (!st.full) setFull(true, 'graph'); return; }
      st.focus = ref;
      st.depth = sel.value === '2' ? '' : sel.value;
      closeDetail();
      setFull(true, from);
    });
    return h('div', {class: 'cbr-d-graph'}, b, h('label', {}, 'depth ', sel));
  }
  // ref: <category UID>::<artifact UID> (the address carries it as focus=)
  function focusOn(ref, depth) {
    st.focus = ref;
    st.depth = depth && String(depth) !== '2' ? String(depth) : '';
    closeDetail();
    setView('graph');
  }
  // as at a day: an entry of a list whose artifact was not yet known then (the lists say what is declared today)
  function laterText(c) { return c.later ? ' · not yet known on ' + st.as_at : ''; }
  // A list of linked artifacts: each opens its detail; one not shown here stays as plain text
  function linkList(box, title, items, refOf, total) {
    if (!items || !items.length) return;
    var n = total || items.length;
    box.appendChild(h('h3', {}, title + ' (' + num(n) + ')'));
    var ul = h('ul', {class: 'cbr-links'});
    items.forEach(function (c) {
      if (c.found === false) {
        ul.appendChild(h('li', {class: 'missing', title: 'not shown by this server'}, refOf ? refOf(c) : c.alias));
        return;
      }
      var a = h('a', {href: c.cat ? crefUrl(c.cat, c.alias, c.uid) : '#', title: refOf ? refOf(c) : c.alias}, c.alias);
      a.addEventListener('click', function (e) { if (newTabClick(e) && c.cat) return; e.preventDefault(); openDetail(c.uid); });
      ul.appendChild(h('li', c.later ? {class: 'later'} : {}, a, h('span', {class: 'cbr-muted'}, '  ' + c.cat + (c.uses ? ' · uses it' : '') +
        (c.ai ? ' · its AI reads this one' : '') + laterText(c))));
    });
    if (n > items.length) {
      ul.appendChild(h('li', {class: 'cbr-muted'}, '... and ' + num(n - items.length) +
        ' more: focus the graph here to see them all'));
    }
    box.appendChild(ul);
  }

  // A list of the detail that a viewer who may write changes in place (2026-11-10): x removes an entry (a connection
  // from both sides, where this viewer may write there), the picker adds (cmetaPicker of picker.js: searched as one
  // types, chips, ";" for the next; "with" written on both sides); the panel is read again after a change
  function editList(box, d, title, items, opts) {
    var can = !!d.edit && !!window.cmetaPicker;
    if (!items.length && !can) return;
    box.appendChild(h('h3', {}, title + (items.length ? ' (' + num(items.length) + ')' : '')));
    var ul = h('ul', {class: 'cbr-links'});
    items.forEach(function (c) {
      var li = h('li');
      if (c.found === false) li.appendChild(h('span', {class: 'missing', title: 'not shown by this server'}, c.alias || c.cref));
      else {
        var a = h('a', {href: c.cat ? crefUrl(c.cat, c.alias, c.uid) : '#', title: c.cref || c.alias}, c.alias);
        a.addEventListener('click', function (e) { if (newTabClick(e) && c.cat) return; e.preventDefault(); openDetail(c.uid); });
        li.appendChild(a);
        li.appendChild(h('span', {class: 'cbr-muted'}, '  ' + (c.cat || '') + laterText(c)));
        if (c.later) li.className = 'later';
      }
      if (can && c.cref && !c.meta) {
        var x = h('button', {type: 'button', class: 'cbr-mini cbr-lx', title: opts.key === 'connections' ? 'Remove this connection (from the other artifact too, where it names this one)' : 'Remove it from the AI uses'}, '×');
        x.addEventListener('click', function () {
          if (!confirm('Remove ' + c.alias + ' from "' + title + '"?')) return;
          x.disabled = true;
          call('link', {uid: d.row.uid, key: opts.key, remove: c.cref}, 'removing')
            .then(function (r) { note(r); openDetail(d.row.uid); })
            .catch(function (e) { x.disabled = false; showError(e.message); });
        });
        li.appendChild(x);
      }
      ul.appendChild(li);
    });
    if (!items.length) ul.appendChild(h('li', {class: 'cbr-muted'}, 'none yet'));
    box.appendChild(ul);
    if (!can) return;
    var f = h('form', {class: 'cbr-ladd', autocomplete: 'off'}, h('input', {type: 'text', placeholder: opts.hint, 'aria-label': 'Add to ' + title, spellcheck: 'false'}),
              h('button', {type: 'submit', class: 'cbr-mini'}, 'Add'));
    var msg = h('span', {class: 'cbr-muted cbr-lmsg'});
    f.appendChild(msg);
    box.appendChild(f);
    window.cmetaPicker(f, {api: function (action, p) { return call(action, p); }, self: d.row.uid, key: opts.key, submit: function (all) {
      msg.textContent = '';
      return call('link', {uid: d.row.uid, key: opts.key, add: all.join(';'), both: opts.both ? '1' : ''}, 'connecting')
        .then(function (r) { if (!(r.changes || []).length) { msg.textContent = ((r.warnings || []).join('; ')) || 'nothing changed'; return true; } note(r); openDetail(d.row.uid); })
        .catch(function (e) { msg.textContent = e.message; return true; });
    }});
    function note(r) {
      var l = (r.changes || []).map(function (c) { return c.charAt(0) === '+' ? 'added ' + c.slice(2) : c.charAt(0) === '-' ? 'removed ' + c.slice(2) : c; }).concat(r.warnings || []);
      if (l.length) detailFlash = {uid: d.row.uid, text: l.join('; ')};
    }
  }
  // The texts a panel offers to make when they are missing (as the artifact page does): the names each may have, the
  // first is the one made
  var TEXT_NEW = [{names: ['README.md', 'readme.md'], hint: 'A README: what this artifact is - the page shows it first'},
                  {names: ['_info.md'], hint: 'A note of your own, shown after the README'}];
  // A text of the detail edited where it is read (2026-11-10): the block's rendering gives way to the editor (the
  // file browser's: the text with the fingerprint it was read with, Ctrl+S saves), a missing text starts empty; after
  // a save the panel is drawn again with the new text, cancel puts the rendering back (or takes a new block away)
  function textEdit(d, rel, block, isNew) {
    if (block.querySelector('.cbr-editor')) return;
    var kids = Array.prototype.slice.call(block.children);
    var view = h('div', {class: 'cbr-d-tedit'});
    function start(j) {
      kids.forEach(function (k) { k.hidden = true; });
      block.appendChild(view);
      editFile(d.row.uid, j, view, function (r) {
        detailFlash = {uid: d.row.uid, text: (r.created ? 'made ' : 'saved ') + rel + ((r.warnings || []).length ? '; ' + r.warnings.join('; ') : '')};
        openDetail(d.row.uid);
      }, function () {
        view.remove();
        if (isNew) block.remove(); else kids.forEach(function (k) { k.hidden = false; });
      });
      view.scrollIntoView({block: 'nearest'});
    }
    if (isNew) { start({rel: rel, text: '', stamp: ''}); return; }
    call('file', {uid: d.row.uid, rel: rel}, 'reading ' + rel).then(function (j) {
      if (j.kind === 'text' && j.editable && j.stamp) start(j);
      else toast(rel + ': ' + (j.truncated ? 'too large to edit here' : 'not editable here'), true);
    }).catch(function (e) { toast(e.message, true); });
  }
  // the tags of the detail: the chips; for a viewer who may write, "edit tags" (2026-11-12, the user: "add cross (to
  // delete) and edit (to rename) for each tag and a button to add new tag") turns each chip into one with a rename and
  // a delete, "+ tag" adds one (commas between several), "as text" is the field of before (reorder, paste a list) -
  // each change saved at once through the tags action; "done" draws the detail again (Esc leaves a box, Enter saves it)
  function tagsRow(d) {
    var tg = h('div', {class: 'cbr-d-tags'});
    var tags = (d.row.tags || []).slice(), first = tags.slice(), editing = false, busy = false;
    var msg = h('span', {class: 'cbr-muted cbr-lmsg'});
    function uniq(list) {
      var out = [];
      list.forEach(function (x) { x = String(x || '').trim(); if (x && out.indexOf(x) < 0) out.push(x); });
      return out;
    }
    function split(v) { return uniq(String(v || '').split(',')); }
    function save(next, what) {
      if (busy) return;
      busy = true;
      msg.textContent = 'saving ...';
      call('tags', {uid: d.row.uid, tags: uniq(next)}, null).then(function (r) {
        busy = false;
        tags = (r.tags || uniq(next)).slice();
        d.row.tags = tags.slice();
        msg.textContent = r.changed ? what : 'nothing changed';
        draw();
      }).catch(function (er) { busy = false; msg.textContent = er.message; });
    }
    function box(value, place, ok) {
      return tagBox(value, place, ok, draw);
    }
    function draw() {
      tg.innerHTML = '';
      tg.classList.toggle('cbr-tags-editing', editing);
      tags.forEach(function (t, i) {
        if (!editing) { tg.appendChild(chip(t)); return; }
        var c = h('span', {class: 'cbr-chip cbr-tagedit'}, h('span', {class: 'cbr-tagtext'}, t));
        var rn = h('button', {type: 'button', class: 'cbr-tagbtn', title: 'Rename ' + t, 'aria-label': 'Rename ' + t}, '✎');
        var rm = h('button', {type: 'button', class: 'cbr-tagbtn cbr-tagdel', title: 'Delete the tag ' + t, 'aria-label': 'Delete ' + t}, '✕');
        rn.addEventListener('click', function () {
          var inp = box(t, 'the new name of ' + t, function (v) {
            var parts = split(v);
            if (!parts.length || (parts.length === 1 && parts[0] === t)) { draw(); return; }
            save(tags.slice(0, i).concat(parts, tags.slice(i + 1)), 'renamed ' + t + ' to ' + parts.join(', '));
          });
          c.replaceWith(inp);
          inp.focus();
          inp.select();
        });
        rm.addEventListener('click', function () { save(tags.filter(function (x, j) { return j !== i; }), 'deleted ' + t); });
        c.appendChild(rn);
        c.appendChild(rm);
        tg.appendChild(c);
      });
      if (!d.edit) return;
      if (!editing) {
        var eb = h('button', {type: 'button', class: 'cbr-mini cbr-d-tags-edit', title: 'Rename, delete or add tags'}, tags.length ? 'edit tags' : '+ tags');
        eb.addEventListener('click', function () {
          editing = true;
          draw();
          var a = tg.querySelector('.cbr-tagadd');                  // no tag yet: the box of a new one at once
          if (!tags.length && a) a.click();
        });
        tg.appendChild(eb);
        return;
      }
      var add = h('button', {type: 'button', class: 'cbr-mini cbr-tagadd', title: 'A new tag (commas between several)'}, '+ tag');
      add.addEventListener('click', function () {
        var inp = box('', 'a new tag (commas: several)', function (v) {
          var parts = split(v);
          if (!parts.length) { draw(); return; }
          save(tags.concat(parts), 'added ' + parts.join(', '));
        });
        tg.insertBefore(inp, add);
        inp.focus();
      });
      var txt = h('button', {type: 'button', class: 'cbr-link', title: 'All the tags as one text: reorder them, paste a list'}, 'as text');
      txt.addEventListener('click', function () {
        var inp = box(tags.join(', '), 'the tags, in order - commas between them', function (v) {
          save(split(String(v).split(' ').join(',')), 'the tags written as given');
        });
        inp.classList.add('wide');
        tg.insertBefore(inp, add);
        inp.focus();
        inp.select();
      });
      var done = h('button', {type: 'button', class: 'cbr-mini', title: 'The detail drawn again with the tags as they are now'}, 'done');
      done.addEventListener('click', function () {
        editing = false;
        if (JSON.stringify(tags) !== JSON.stringify(first)) {
          detailFlash = {uid: d.row.uid, text: 'tags: ' + (tags.join(', ') || 'none')};
          openDetail(d.row.uid);             // the table and the panel with the new tags
        } else draw();
      });
      tg.appendChild(add);
      tg.appendChild(txt);
      tg.appendChild(done);
      tg.appendChild(msg);
    }
    draw();
    return tg;
  }

  /* ------------------------------------------------------------------ the files of one artifact */
  var blobUrl = null;
  // An edit button under a viewer of the detail (the meta, the description): the editor opens on that file in
  // the files box (listed first when needed); a new _desc.yaml starts from the template
  function editRow(uid, rel, fbox, fbtn, isNew) {
    var b = h('button', {type: 'button', class: 'cbr-mini', title: (isNew ? 'Create ' : 'Edit ') + rel + ' here'},
              (isNew ? '+ ' : 'edit ') + rel);
    b.addEventListener('click', function () { openEditor(uid, rel, fbox, fbtn, isNew); });
    return h('p', {class: 'cbr-edit-row'}, b);
  }
  function openEditor(uid, rel, fbox, fbtn, isNew) {
    var go = function () {
      var view = fbox.querySelector('.cbr-fview');
      if (!view) return;
      if (isNew) editFile(uid, {rel: rel, text: '', stamp: ''}, view);
      else openFile(uid, rel, view, true);
      view.scrollIntoView({block: 'nearest'});
    };
    if (fbox.getAttribute('data-loaded')) { fbox.hidden = false; fbtn.textContent = 'Hide the files'; go(); }
    else listFiles(uid, fbox, fbtn, null, go);
  }
  // delete a file or an empty folder: the person is asked first; the list is read again after
  function delButton(uid, rel, what, box, btn) {
    var x = h('button', {type: 'button', class: 'cbr-mini cbr-del', title: 'Delete this ' + what}, '×');
    x.addEventListener('click', function (e) {
      e.stopPropagation();
      if (!window.confirm('Delete the ' + what + ' ' + rel + '? This cannot be undone here.')) return;
      call('delete', {uid: uid, rel: rel}, 'deleting ' + rel).then(function (r) { toast('deleted ' + r.deleted); reloadFiles(uid, box, btn); })
        .catch(function (err) { toast(err.message, true); });
    });
    return x;
  }
  function reloadFiles(uid, box, btn, want) {
    box.removeAttribute('data-loaded');
    listFiles(uid, box, btn, want);
  }
  function listFiles(uid, box, btn, want, after) {
    if (box.getAttribute('data-loaded')) {
      box.hidden = !box.hidden;
      btn.textContent = box.hidden ? 'List the files' : 'Hide the files';
      return;
    }
    call('files', {uid: uid}, 'listing the files').then(function (j) {
      box.innerHTML = '';
      box.hidden = false;
      box.setAttribute('data-loaded', '1');
      btn.textContent = 'Hide the files';
      box.appendChild(h('div', {class: 'cbr-muted'}, j.files.length + ' of ' + num(j.total) + (j.more ? '+' : '') +
        ' file' + (j.total === 1 ? '' : 's') + ' - the meta first; click one to read it'));
      var ul = h('ul', {class: 'cbr-flist'});
      var view = h('div', {class: 'cbr-fview'});
      if (j.edit) {                              // a new text file (made when saved), a new folder
        var tb = h('p', {class: 'cbr-edit-row'});
        var nf = h('button', {type: 'button', class: 'cbr-mini', title: 'A new text file in this artifact: the editor opens, the file is made when you save'}, '+ file');
        nf.addEventListener('click', function () {
          var n = window.prompt('The name of the new file - a path inside the artifact, a text name (notes.md, files/plan.txt):', '');
          if (n && n.trim()) editFile(uid, {rel: n.trim(), text: '', stamp: ''}, view);
        });
        var nd = h('button', {type: 'button', class: 'cbr-mini', title: 'A new folder in this artifact'}, '+ folder');
        nd.addEventListener('click', function () {
          var n = window.prompt('The name of the new folder - a path inside the artifact:', '');
          if (n && n.trim()) call('mkdir', {uid: uid, rel: n.trim()}, 'making ' + n).then(function (r) { toast('made ' + r.made); reloadFiles(uid, box, btn); })
            .catch(function (e) { toast(e.message, true); });
        });
        tb.appendChild(nf);
        tb.appendChild(nd);
        box.appendChild(tb);
      }
      j.files.forEach(function (f) {
        var li = h('li', {title: f.mtime}, h('span', {class: 'nm'}, f.rel), h('span', {class: 'n'}, fmtSize(f.size)));
        li.addEventListener('click', function () {
          ul.querySelectorAll('li.on').forEach(function (x) { x.classList.remove('on'); });
          li.classList.add('on');
          st.file = f.rel;
          syncUrl();
          openFile(uid, f.rel, view);
        });
        if (j.edit && !/^_(cmeta|desc)\./i.test(f.rel)) li.appendChild(delButton(uid, f.rel, 'file', box, btn));
        if (want && f.rel === want) li.classList.add('on');
        ul.appendChild(li);
      });
      // the empty folders (no file, no folder inside): shown so that they can be deleted
      (j.dirs || []).forEach(function (d) {
        var under = function (x) { return x.indexOf(d + '/') === 0; };
        if (j.files.some(function (f) { return under(f.rel); }) || j.dirs.some(under)) return;
        var li = h('li', {class: 'dir'}, h('span', {class: 'nm'}, d + '/'), h('span', {class: 'n'}, 'empty'));
        if (j.edit) li.appendChild(delButton(uid, d, 'folder', box, btn));
        ul.appendChild(li);
      });
      box.appendChild(ul);
      (j.can_add || []).forEach(function (name) {   // a file the editor may create here (none of that name yet)
        var add = h('button', {type: 'button', class: 'cbr-mini', title: 'Create ' + name + ' in this artifact'}, '+ ' + name);
        add.addEventListener('click', function () { editFile(uid, {rel: name, text: '', stamp: ''}, view); });
        box.appendChild(add);
      });
      box.appendChild(view);
      if (want) openFile(uid, want, view);     // a link or the URL named the file: open it (also one past the list)
      if (after) after();
    }).catch(function (e) { box.hidden = false; box.textContent = e.message; });
  }
  function openFile(uid, rel, view, edit) {
    call('file', {uid: uid, rel: rel}, 'reading ' + rel).then(function (j) {
      view.innerHTML = '';
      if (blobUrl) { URL.revokeObjectURL(blobUrl); blobUrl = null; }
      var close = h('button', {type: 'button', class: 'cbr-copy'}, 'close');
      close.addEventListener('click', function () { view.innerHTML = ''; st.file = ''; syncUrl(); });
      var head = h('div', {class: 'cbr-fhead'}, h('b', {}, j.rel), ' · ' + fmtSize(j.size) +
        (j.truncated ? ' · the first 512 KB' : '') + ' ', close);
      if (j.kind === 'text' && j.editable) {     // the server says this viewer may save it here
        var edit = h('button', {type: 'button', class: 'cbr-copy', title: 'Edit this file here (Ctrl+S saves)'}, 'edit');
        edit.addEventListener('click', function () { editFile(uid, j, view); });
        head.insertBefore(edit, close);
      }
      view.appendChild(head);
      if (j.kind === 'text') {
        view.appendChild(codePre(j.text, j.rel));
      } else if (j.kind === 'binary' && j.b64) {
        var bin = atob(j.b64), arr = new Uint8Array(bin.length);
        for (var i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
        blobUrl = URL.createObjectURL(new Blob([arr], {type: j.mime}));
        view.appendChild(h('a', {href: blobUrl, target: '_blank', rel: 'noopener'}, 'open in a new tab'));
        if (j.mime.indexOf('image/') === 0) view.appendChild(h('img', {src: blobUrl, alt: j.rel}));
        else if (j.mime === 'application/pdf') view.appendChild(h('iframe', {src: blobUrl, title: j.rel}));
      } else {
        view.appendChild(h('p', {class: 'cbr-muted'}, j.note || 'not shown'));
      }
      if (edit && j.kind === 'text' && j.editable) editFile(uid, j, view);   // asked to edit it at once
    }).catch(function (e) { view.textContent = e.message; });
  }
  // The editor (2026-11-03): a plain text box for a text file this viewer may save - a browser on the server's
  // own machine, or a reader the host lets write here. The server checks YAML and JSON, keeps the identity of a
  // _cmeta (and reindexes it), and refuses a file changed meanwhile (the fingerprint it gave with the text).
  var DESC_TEMPLATE = '# What this artifact declares: links to other artifacts (connections), what it runs (uses),\n' +
                      '# whose memory its AI sessions read (ai_uses), and any facts of its own.\nconnections: []\n';
  // after: what to do once saved (the texts of the detail, 2026-11-10: the panel drawn again); cancelled: on cancel
  function editFile(uid, j, view, after, cancelled) {
    view.innerHTML = '';
    var ta = h('textarea', {class: 'cbr-editor', spellcheck: 'false', wrap: 'off'});
    ta.value = j.text || (j.rel === '_desc.yaml' && !j.stamp ? DESC_TEMPLATE : '');
    ta.rows = Math.max(8, Math.min(40, (ta.value.match(/\n/g) || []).length + 2));
    var msg = h('span', {class: 'cbr-emsg'});
    var save = h('button', {type: 'button', class: 'cbr-btn'}, 'Save');
    var cancel = h('button', {type: 'button', class: 'cbr-copy'}, 'cancel');
    function doSave() {
      msg.textContent = '';
      save.disabled = true;
      call('save', {uid: uid, rel: j.rel, text: ta.value, stamp: j.stamp || ''}, 'saving ' + j.rel).then(function (r) {
        toast('saved ' + r.saved + (r.reindexed ? ' - the artifact is reindexed' : ''));
        (r.warnings || []).forEach(function (w) { toast(w, true); });
        if (after) after(r);
        else if (/^_(cmeta|desc)\./i.test(j.rel)) openDetail(uid);      // the meta and the description on the page follow
        else openFile(uid, j.rel, view);
      }).catch(function (e) { save.disabled = false; msg.textContent = e.message; });
    }
    save.addEventListener('click', doSave);
    cancel.addEventListener('click', function () { if (cancelled) cancelled(); else if (j.stamp) openFile(uid, j.rel, view); else view.innerHTML = ''; });
    ta.addEventListener('keydown', function (e) {
      if ((e.ctrlKey || e.metaKey) && e.key === 's') { e.preventDefault(); doSave(); }
      else if (e.key === 'Tab') {                // two spaces, as YAML wants
        e.preventDefault();
        var s = ta.selectionStart, t = ta.selectionEnd;
        ta.value = ta.value.slice(0, s) + '  ' + ta.value.slice(t);
        ta.selectionStart = ta.selectionEnd = s + 2;
      }
    });
    view.appendChild(h('div', {class: 'cbr-fhead'}, h('b', {}, (j.stamp ? 'editing ' : 'new file ') + j.rel), save, cancel, msg));
    view.appendChild(ta);
    ta.focus();
  }

  /* ------------------------------------------------------------------ Graph view */
  var graph = null;          // the graph on screen (CBRGraph)
  var gdata = null;          // what the server sent for it
  var gToken = 0;
  var gTimes = {};           // the stages measured here: transfer, draw, layout
  function graphParams() {
    return {q: st.q, repos: st.repos, cats: st.cats, after: st.after, before: st.before, focus: st.focus,
            depth: st.depth, max_nodes: st.max_nodes, categories: st.categories, core: st.core,
            isolated: st.isolated, as_at: st.as_at, group: st.group, open: st.group ? st.open : '', around: st.around,
            ways: st.ways};
  }
  // whether a key of the meta can be asked for by <key>:<value> in the search box (some words mean something else there)
  function asWord(key) { return !/^(repo|cat|category|tag|uid|after|before|has|file|text|_desc(\..*)?)$/i.test(key); }
  // a group of the Graph opened or closed: its artifacts drawn, or the one node again (the address keeps which)
  function toggledOpen(open, key) {
    var keys = String(open || '').split(',').filter(Boolean), at = keys.indexOf(key);
    if (at >= 0) keys.splice(at, 1); else keys.push(key);
    return keys.join(',');
  }
  function toggleGroup(n) {
    if (n.rest) { toast('The smallest groups are drawn as one: narrow the query, or group another way, to open them.'); return; }
    st.open = toggledOpen(st.open, n.key);
    syncUrl();
    loadGraph();
  }
  function loadGraph() {
    haltPlay();
    var my = ++gToken, t0 = performance.now();
    syncGraphControls();
    // the first graph of a server process waits for the connections to be read (seconds, once)
    var what = indexState && indexState.ready ? 'building the graph'
                                              : 'building the graph (the first one reads every connection)';
    return call('graph', graphParams(), what)
      .then(function (g) {
        if (my !== gToken) return;
        gTimes = {transfer: Math.max(0, performance.now() - t0 - (g.timing.server || 0))};
        gdata = g;
        subtitle({index: g.index});
        renderGraph(g);
      })
      .catch(function (e) { if (my === gToken) showError(e.message); });
  }
  function isDark() { return root.classList.contains('dark'); }
  // the groups in colours of their own (by category: the colour that category has everywhere)
  function tintGroups(g) {
    if (!g.options.group || g.options.group === 'category') return;
    var t = CBRGraph.tints((g.groups || []).map(function (x) { return x[0]; }));
    g.nodes.forEach(function (n) { if (n.kind === 'group') n.tint = t[n.label]; });
  }
  // the dots along the lines (flow.js): off unless asked for, never for a reader who asked for less motion
  var flow = null;
  function setFlow() {
    if (flow) { flow.stop(); flow = null; }
    if (on(st.flow, false) && st.view === 'graph' && graph && window.CBRFlow && !CBRFlow.calm()) flow = CBRFlow.start($('cbr-svg'), graph);
  }
  function renderGraph(g) {
    tintGroups(g);
    showWay(null);
    // the lines above the drawing first: they decide how high it is
    renderAsAt(g.as_at);
    showNotices(g);
    showFocus(g);
    graphStatus(g);
    graph = CBRGraph.create($('cbr-svg'), g, {
      dark: isDark(),
      labelsAll: st.labels === '1',
      selectId: g.lit && g.focus ? g.focus.uid : '',       // the artifact in the whole cloud: its connections drawn
      showLinks: st.links === '1',
      onSelect: function (n) {
        if (n.kind === 'artifact') openDetail(n.id);
        else if (n.kind === 'category' && n.uid) openDetail(n.uid);
        else if (n.kind === 'group') toggleGroup(n);
        else if (n.kind === 'way') showWay(n);
      },
      onFocus: function (n) {
        if (n.kind === 'artifact') focusOn(crefOf(n.cat_uid, n.id), st.depth);
        else if (n.kind === 'group') {            // a group: the graph of that group alone, its artifacts drawn
          var key = n.by.indexOf('key:') === 0 ? n.by.slice(4) : '';
          // (the search box has no word for a sensitivity label, and for some keys of the meta)
          if (n.rest || n.key === '-' || n.by === 'sensitivity' || (key && !asWord(key))) { toggleGroup(n); return; }
          st.focus = '';
          st.open = n.key;
          if (n.by === 'category') { st.cats = n.label; pickerLabel('cats'); if (options) buildPicker('cats'); buildFavourites(); run(); }
          else if (key) addToQuery(key + ':' + quoteIf(n.label.replace(/\.\.\.$/, '')));
          else if (n.by === 'repo') { st.repos = n.label; pickerLabel('repos'); if (options) buildPicker('repos'); run(); }
          else addToQuery('tag:' + quoteIf(n.label));
        }
        else if (n.kind === 'category') {         // a category: the graph of that category alone
          st.cats = n.cat;
          st.focus = '';
          pickerLabel('cats');
          if (options) buildPicker('cats');
          buildFavourites();
          run();
        }
      },
      onZoom: function (k) { $('cbr-g-zoom').textContent = Math.round(k * 100) + '%'; },
      onBusy: function (on, n) { busy(on, 'arranging ' + num(n) + ' nodes'); },
      onSettled: function (ms) { gTimes.layout = ms; showTimes(); }
    });
    gTimes.draw = graph.buildMs() + (graph.drawMs ? graph.drawMs() : 0);
    drawLegend(g);
    showTimes();
    setFlow();
  }
  // a way in: what it is, what it reads as far as something says it, and its address
  var WAY_KIND = {page: 'a page', cli: 'the command line', python: 'a program', api: 'an API', ai: 'an AI'};
  function showWay(n) {
    var box = $('cbr-way');
    box.innerHTML = '';
    if (!n) { box.hidden = true; return; }
    box.appendChild(h('h3', {}, n.label, h('span', {class: 'cbr-muted'}, ' · ' + (WAY_KIND[n.way] || 'a way in'))));
    if (n.text) box.appendChild(h('p', {}, n.text));
    var through = (gdata.links || []).filter(function (l) { return l.k === 'reads' && (l.s.id || l.s) === n.id && (l.t.id || l.t).indexOf('__way__') === 0; })
      .map(function (l) { return gdata.nodes.filter(function (x) { return x.id === l.t; })[0].label; });
    if (through.length) box.appendChild(h('p', {}, 'It works through: ' + through.join(', ') + '.'));
    if (n.reads === '*') box.appendChild(h('p', {}, 'It reads every category (its lines show while the pointer is on it).'));
    else if (n.reads && n.reads.length) {
      var p = h('p', {}, 'It reads: ');
      n.reads.forEach(function (c, i) {
        if (i) p.appendChild(document.createTextNode(', '));
        p.appendChild(h('a', {href: pageUrl({view: 'browse', cats: c[0]}), title: 'Browse ' + c[0]}, c[0]));
      });
      box.appendChild(p);
    } else if (!through.length) {
      box.appendChild(h('p', {class: 'cbr-muted'}, n.reads ? 'None of the categories it reads is shown here.'
        : 'Which categories it reads is not said anywhere (its uses_categories, or the configuration of this page): no line is drawn.'));
    }
    var row = h('p', {});
    if (n.url) { row.appendChild(h('a', {href: n.url, class: 'cbr-btn cbr-primary'}, 'Open')); row.appendChild(document.createTextNode(' ')); }
    var x = h('button', {type: 'button', class: 'cbr-link'}, 'close');
    x.addEventListener('click', function () { showWay(null); });
    row.appendChild(x);
    box.appendChild(row);
    box.hidden = false;
  }
  function graphStatus(g) {
    var s = g.stats;
    // "7 of 68 matching" where the words light up in everything, else the matches alone
    var found = g.lit ? num(s.hits) + ' of ' + num(s.matched) : num(s.matched), reach = g.focus && !g.lit && g.options.around !== 'only';
    if (g.options.group) {                        // grouped: the groups, the opened ones, the lines between groups
      $('cbr-status').textContent = found + (reach ? ' within ' + g.focus.depth + ' hop' + (g.focus.depth === 1 ? '' : 's') : ' matching') +
        ' · ' + num(s.groups) + ' group' + (s.groups === 1 ? '' : 's') + ' by ' + (g.options.group_name || g.options.group) +
        ' · ' + num(s.opened) + ' open (' + num(s.drawn) + ' artifact' + (s.drawn === 1 ? '' : 's') + ' drawn)';
      // the lines between two groups are drawn; those of a drawn artifact to another group on hover, as connections are
      var between = 0, own = 0;
      (g.links || []).forEach(function (l) {
        if (l.k !== 'glink') return;
        if (l.s.indexOf('__grp__') === 0 && l.t.indexOf('__grp__') === 0) between++; else own++;
      });
      $('cbr-status').textContent += ' · ' + num(between) + ' line' + (between === 1 ? '' : 's') + ' between groups' +
        (own ? ' · ' + num(own) + ' from the artifacts drawn (on hover)' : '');
      return;
    }
    var t = found + (reach ? ' within ' + g.focus.depth + ' hop' + (g.focus.depth === 1 ? '' : 's')
                                      : ' matching') +
      ' · ' + num(s.drawn) + ' drawn in ' + num(s.categories) + ' categor' + (s.categories === 1 ? 'y' : 'ies') +
      ' · ' + num(s.links) + ' connection' + (s.links === 1 ? '' : 's') +
      (s.uses ? ', ' + num(s.uses) + ' uses' : '') +
      (s.ai_uses ? ', ' + num(s.ai_uses) + ' AI uses' : '') +
      (s.grown ? ' · +' + num(s.grown) + ' connected' : '') +
      (st.links === '1' || !g.options.categories || !s.links ? '' : ' (drawn on hover)');
    $('cbr-status').textContent = t;
  }
  // One line of timings, so a slow answer shows WHICH stage was slow
  function showTimes() {
    if (!gdata) return;
    var T = gdata.timing || {}, I = gdata.index || {};
    var bits = ['server <b>' + msText(T.server || 0) + '</b> (catalog ' + msText(T.catalog || 0) +
                ' · connections ' + msText(T.index || 0) + ' · selection ' + msText(T.select || 0) +
                ' · graph ' + msText(T.graph || 0) + ')'];
    if (gTimes.transfer != null) bits.push('transfer ' + msText(gTimes.transfer));
    if (gTimes.draw != null) bits.push('draw ' + msText(gTimes.draw));
    bits.push('layout ' + (gTimes.layout == null ? '...' : msText(gTimes.layout)));
    bits.push(num(gdata.nodes.length) + ' nodes / ' + num(gdata.links.length) + ' edges');
    if (I.ready) {
      var C = I.cache || {};
      bits.push('connection index: ' + num(I.total) + ' artifacts, ' + num(I.links) + ' connections, ' +
                num(I.uses) + ' uses' + (I.ai_uses ? ', ' + num(I.ai_uses) + ' AI uses' : '') + ', ' +
                num(I.descs) + ' descriptions, built in ' + msText(I.ms) + ' at ' + esc((I.built || '').slice(11, 16)) +
                (!C.artifact ? '' : I.reread >= I.descs ? ' (every _desc read, then kept in ' + esc(C.artifact) + ')'
                                  : ' (' + num(I.reread) + ' re-read, the rest from ' + esc(C.artifact) + ')') +
                (C.error ? ' · ' + esc(C.error) : ''));
    }
    $('cbr-g-time').innerHTML = bits.join(' &middot; ');
  }
  function showNotices(g) {
    var box = $('cbr-g-notices');
    box.innerHTML = '';
    (g.notices || []).forEach(function (t) { box.appendChild(h('div', {}, t)); });
  }
  function showFocus(g) {
    var el = $('cbr-g-focus');
    showWhat();
    el.innerHTML = '';
    if (!st.focus) { el.hidden = true; return; }
    el.hidden = false;
    el.appendChild(document.createTextNode('Focus: '));
    el.appendChild(h('b', {}, g.focus ? g.focus.alias : st.focus));
    var sel = depthSelect(st.depth);
    sel.addEventListener('change', function () { st.depth = sel.value === '2' ? '' : sel.value; loadGraph(); syncUrl(); });
    if (!st.around || st.around === 'linked') el.appendChild(h('label', {}, ' depth ', sel));
    var x = h('button', {type: 'button', class: 'cbr-link', title: 'Back to the graph of the query'}, 'exit');
    x.addEventListener('click', function () { st.focus = ''; st.depth = ''; syncUrl(); loadGraph(); });
    el.appendChild(x);
  }
  function drawLegend(g) {
    var legend = $('cbr-legend');
    legend.innerHTML = '';
    if (g.options.group) {                        // grouped: the groups by size, a click opens or closes one
      var groups = g.groups || [], own = {};
      g.nodes.forEach(function (n) { if (n.kind === 'group') own[n.key] = CBRGraph.nodeColour(n, isDark()); });
      groups.slice(0, 14).forEach(function (x) {
        var dot = h('i');
        dot.style.background = own[x[2]] || CBRGraph.colour(x[0], isDark());
        var b = h('button', {type: 'button', title: x[0] + ': ' + x[1] + (x[3] ? ' - open: click to close it' : ' - click to open it')},
                  dot, h('span', {class: 'nm'}, (x[3] ? '▾ ' : '▸ ') + x[0]), h('span', {class: 'n'}, num(x[1])));
        b.addEventListener('click', function () { toggleGroup({key: x[2], rest: x[2] === '~rest'}); });
        legend.appendChild(b);
      });
      if (groups.length > 14) legend.appendChild(h('div', {class: 'cbr-muted'}, '+ ' + (groups.length - 14) + ' more groups'));
      legend.hidden = !groups.length;
      return;
    }
    var cats = g.cats || [];
    if (g.stats.ways) legend.appendChild(h('div', {class: 'cbr-l-ways cbr-muted'}, h('i'), ' ' + num(g.stats.ways) + ' ways in, around'));
    cats.slice(0, 12).forEach(function (c) {
      var sw = h('i');
      sw.style.background = CBRGraph.colour(c[0], isDark());
      var row = h('button', {type: 'button', title: c[0] + ': ' + c[1] + ' drawn - click to select it'},
                  sw, h('span', {class: 'nm'}, c[0]), h('span', {class: 'n'}, num(c[1])));
      row.addEventListener('click', function () { if (graph) graph.select('__cat__' + c[2]); });
      legend.appendChild(row);
    });
    if (cats.length > 12) {
      var rest = cats.slice(12).reduce(function (s, c) { return s + c[1]; }, 0);
      legend.appendChild(h('div', {class: 'cbr-muted'}, '+ ' + (cats.length - 12) + ' more categories (' + num(rest) + ')'));
    }
    legend.hidden = !cats.length || !on(st.categories, true);
  }
  // The rarer switches stand behind "more": open when the reader opened it, or while the address has one of them on
  var rareOpen = false;
  function showRare() {
    var open = rareOpen || on(st.core, false) || on(st.isolated, false) || st.labels === '1', b = $('cbr-g-more');
    $('cbr-g-rare').hidden = !open;
    b.textContent = open ? 'less' : 'more';
    b.setAttribute('aria-expanded', open ? 'true' : 'false');
  }
  // The graph switches follow the state (the URL), and change it
  function syncGraphControls() {
    var cats = on(st.categories, true), grouped = !!st.group;
    $('cbr-g-group').value = st.group || '';
    $('cbr-g-categories').checked = cats;
    $('cbr-g-categories').disabled = grouped;      // grouped: the groups are the layout
    $('cbr-g-core').checked = on(st.core, false);
    $('cbr-g-core').disabled = !cats || grouped;
    $('cbr-g-isolated').checked = on(st.isolated, false);
    $('cbr-g-isolated').disabled = cats || grouped;
    $('cbr-g-ways').checked = on(st.ways, false);
    showRare();
    var calm = window.CBRFlow && CBRFlow.calm();
    $('cbr-g-flow').checked = on(st.flow, false) && !calm;
    $('cbr-g-flow').disabled = calm;
    if (calm) $('cbr-g-flow').parentNode.title = 'Your system asks for less motion: nothing moves here';
    $('cbr-g-around').value = st.around || (st.focus ? 'linked' : 'only');
    $('cbr-g-labels').checked = st.labels === '1';
    $('cbr-g-all').checked = st.max_nodes === 'all';
    $('cbr-g-max').disabled = st.max_nodes === 'all';
    $('cbr-g-max').value = st.max_nodes === 'all' ? '' : st.max_nodes || '';
    $('cbr-g-max').placeholder = st.around === 'all' ? 'all' : String(GCFG.max_nodes);
    $('cbr-g-max').max = String(GCFG.max);
    var lk = $('cbr-g-links');
    lk.classList.toggle('on', st.links === '1');
    lk.setAttribute('aria-pressed', st.links === '1' ? 'true' : 'false');
  }
  function initGraphControls() {
    // what this server groups by: the engine's own, then the keys of the meta its configuration names
    (CFG.group_by || []).forEach(function (x) { $('cbr-g-group').appendChild(h('option', {value: x[0]}, x[1])); });
    // "less" puts the rarer switches away; one that is on is switched off with it, so that none acts unseen
    $('cbr-g-more').addEventListener('click', function () {
      var acts = on(st.core, false) || on(st.isolated, false), names = st.labels === '1';
      rareOpen = $('cbr-g-rare').hidden;
      if (!rareOpen) st.core = st.isolated = st.labels = '';
      syncGraphControls();
      if (rareOpen || !(acts || names)) return;
      syncUrl();
      if (acts) loadGraph();
      else if (graph) graph.setLabels(false);
    });
    // what changes the server's answer reloads the graph; names and connections are redrawn on the spot
    [['categories', true], ['core', false], ['isolated', false], ['ways', false]].forEach(function (x) {
      $('cbr-g-' + x[0]).addEventListener('change', function () {
        var v = $('cbr-g-' + x[0]).checked;
        st[x[0]] = v === x[1] ? '' : (v ? '1' : '0');
        syncUrl();
        loadGraph();
      });
    });
    $('cbr-g-max').addEventListener('change', function () {
      var raw = $('cbr-g-max').value.trim(), v = parseInt(raw, 10);
      if (raw === '' || !isFinite(v)) st.max_nodes = '';
      else st.max_nodes = String(Math.max(10, Math.min(GCFG.max, v)));
      syncUrl();
      loadGraph();
    });
    $('cbr-g-around').addEventListener('change', function () {
      var v = $('cbr-g-around').value;
      st.around = v === (st.focus ? 'linked' : 'only') ? '' : v;
      syncUrl();
      loadGraph();
    });
    $('cbr-g-flow').addEventListener('change', function () {
      st.flow = $('cbr-g-flow').checked ? '1' : '';
      syncUrl();
      setFlow();
    });
    if (window.matchMedia) {
      var motion = window.matchMedia('(prefers-reduced-motion: reduce)');
      if (motion.addEventListener) motion.addEventListener('change', function () { syncGraphControls(); setFlow(); });
    }
    $('cbr-g-full').addEventListener('click', function () { if (st.full) leaveFull(); else setFull(true); });
    $('cbr-g-all').addEventListener('change', function () {
      st.max_nodes = $('cbr-g-all').checked ? 'all' : '';
      syncUrl();
      loadGraph();
    });
    $('cbr-g-group').addEventListener('change', function () {
      st.group = $('cbr-g-group').value;
      st.open = '';
      syncUrl();
      loadGraph();
    });
    $('cbr-g-labels').addEventListener('change', function () {
      st.labels = $('cbr-g-labels').checked ? '1' : '';
      syncUrl();
      if (graph) graph.setLabels(st.labels === '1');
    });
    $('cbr-g-links').addEventListener('click', function () {
      st.links = st.links === '1' ? '' : '1';
      syncUrl();
      syncGraphControls();
      if (graph) graph.setLinks(st.links === '1');
      if (gdata) graphStatus(gdata);
    });
    $('cbr-g-fit').addEventListener('click', function () { if (graph) graph.fit(); });
    $('cbr-g-one').addEventListener('click', function () { if (graph) graph.reset(); });
    $('cbr-g-relayout').addEventListener('click', function () {
      if (graph) { gTimes.layout = null; showTimes(); graph.relayout(); }
    });
    var rt = 0;
    window.addEventListener('resize', function () {
      clearTimeout(rt);
      rt = setTimeout(function () { if (graph && st.view === 'graph') graph.resize(); }, 150);
    });
  }

  /* ------------------------------------------------------------------ views */
  function setView(v) {
    haltPlay();
    st.view = v;
    root.querySelectorAll('.cbr-tab').forEach(function (b) {
      var on = b.getAttribute('data-view') === v;
      b.classList.toggle('on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    VIEWS.forEach(function (x) { $('cbr-view-' + x).hidden = x !== v; });
    syncUrl();
    if (v !== 'graph') setFlow();
    if (v === 'graph') loadGraph();
    // the Search tab starts clean - the search bar and what to type, never the Browse tab's listing - and shows a
    // result only for the words typed; the Browse tab keeps its last listing
    else if (v === 'search' && !st.q.trim()) { last = null; renderSearchHint(); }
    else if (last && lastView === v) render();
    else run();
  }

  /* ------------------------------------------------------------------ start */
  function init() {
    initTheme();
    $('cbr-q').value = st.q;
    $('cbr-after').value = st.after;
    $('cbr-before').value = st.before;
    $('cbr-table').querySelectorAll('th').forEach(function (th) {
      th.setAttribute('data-label', th.textContent);
      if (!th.getAttribute('data-sort')) return;
      th.addEventListener('click', function () {
        var s = th.getAttribute('data-sort');
        if (s === 'alias') {
          // the Artifact column cycles through three orders: by name A to Z, Z to A, then "undated first, the dated
          // ones newest first" (the order of a category that mixes routines and dated work, my.routines)
          var cur = last ? last.sort : '';
          if (cur === 'alias' && last.dir !== 'desc') { st.sort = 'alias'; st.dir = 'desc'; }
          else if (cur === 'alias') { st.sort = 'dated'; st.dir = 'asc'; }
          else { st.sort = 'alias'; st.dir = 'asc'; }
          run();
          return;
        }
        if (last && last.sort === s) st.dir = last.dir === 'desc' ? 'asc' : 'desc';
        else { st.sort = s; st.dir = (s === 'created' || s === 'updated') ? 'desc' : 'asc'; }
        st.sort = s;
        run();
      });
    });
    root.querySelectorAll('.cbr-tab').forEach(function (b) {
      b.addEventListener('click', function () { setView(b.getAttribute('data-view')); });
    });
    // a new query (or new dates) leaves a focus: the graph is of the query again; the pickers keep it (a scope)
    $('cbr-form').addEventListener('submit', function (e) {
      e.preventDefault();
      closePickers();
      st.q = $('cbr-q').value.trim();
      st.sort = '';
      st.dir = '';
      st.focus = '';
      run();
    });
    ['after', 'before'].forEach(function (k) {
      $('cbr-' + k).addEventListener('change', function () { st[k] = $('cbr-' + k).value; st.focus = ''; run(); });
    });
    root.querySelectorAll('.cbr-col-toggle input[data-col]').forEach(function (box) {
      var col = box.getAttribute('data-col');
      box.checked = colOn(col);
      box.addEventListener('click', function (e) { e.stopPropagation(); });
      box.addEventListener('change', function () {
        try { localStorage.setItem('cbr-browse-' + col, box.checked ? '1' : '0'); } catch (e) { /* ignore */ }
        $('cbr-table').classList.toggle('no-' + col, !box.checked);
      });
    });
    $('cbr-clear').addEventListener('click', function () {
      st.q = st.repos = st.cats = st.after = st.before = st.sort = st.dir = st.focus = st.depth = st.as_at = st.open = st.around = '';
      st.repos = DEFAULT_PICK.repos; st.cats = DEFAULT_PICK.cats;      // the pickers as the server opens them
      $('cbr-q').value = ''; $('cbr-after').value = ''; $('cbr-before').value = '';
      pickerLabel('repos'); pickerLabel('cats');
      if (options) { buildPicker('repos'); buildPicker('cats'); }
      buildFavourites();
      run();
    });
    // the category index: its filter box and the fold of every group
    $('cbr-toc-filter').addEventListener('input', function () { tocFilter = $('cbr-toc-filter').value.trim(); renderToc(); });
    $('cbr-toc-fold').addEventListener('click', function () {
      var groups = tocGroups((last && last.toc) || (options && options.cats) || []).filter(function (g) { return g.key; });
      var anyOpen = groups.some(function (g) { return !tocFold[g.key]; });
      groups.forEach(function (g) { tocFold[g.key] = anyOpen; });
      $('cbr-toc-fold').textContent = anyOpen ? 'unfold' : 'fold';
      renderToc();
    });
    $('cbr-help-btn').addEventListener('click', function () { $('cbr-help').hidden = !$('cbr-help').hidden; });
    // the help names the settings page of this server (none through a hosting platform: its pages are elsewhere)
    var hs = $('cbr-help-settings');
    if (hs) {
      if (CFG.url_server && !/\/project\//.test(location.pathname)) hs.href = CFG.url_server + 'settings';
      else hs.replaceWith(document.createTextNode('/settings of a cMeta server'));
    }
    $('cbr-reload').addEventListener('click', function () {
      call('reload', {}, 'reloading the index').then(function (o) {
        options = o;
        subtitle(o);
        buildPicker('repos');
        buildPicker('cats');
        buildFavourites();
        filesState(o.file_index);
        run();
      }).catch(function (e) { showError(e.message); });
    });
    initFileSearch();
    initAsAt();
    initSlides();
    initGraphControls();
    root.querySelectorAll('[data-copy-from]').forEach(function (b) {
      b.addEventListener('click', function () { copy($(b.getAttribute('data-copy-from')).textContent, b); });
    });
    document.addEventListener('click', function (e) { if (!e.target.closest('.cbr-pick')) closePickers(); });
    document.addEventListener('keydown', function (e) {
      var tag = (e.target && e.target.tagName) || '';
      if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(tag)) { e.preventDefault(); $('cbr-q').focus(); }
      if (deck && !/INPUT|TEXTAREA|SELECT/.test(tag) && !e.ctrlKey && !e.metaKey && !e.altKey) {
        var turn = {ArrowRight: 1, PageDown: 1, ArrowLeft: -1, PageUp: -1}[e.key];
        if (turn) { e.preventDefault(); turnSlide(turn); return; }
      }
      if (e.key === 'Escape') {
        closePickers();
        if (!$('cbr-detail').hidden) closeDetail();
        else if (!$('cbr-way').hidden) showWay(null);
        else if (deck) leaveSlides();
        else if (st.full && st.view === 'graph') leaveFull();
      }
    });
    pickerLabel('repos');
    pickerLabel('cats');
    buildFavourites();
    var wantUid = st.uid, wantFile = st.file;
    call('options', {}, 'loading the index').then(function (o) {
      loadWaiting();
      options = o;
      subtitle(o);
      buildPicker('repos');
      buildPicker('cats');
      buildFavourites();
      filesState(o.file_index);
      var page = '';                             // an address of the full window: back is where the reader came from
      try { page = document.referrer && new URL(document.referrer).origin === location.origin ? 'page' : ''; } catch (e) { /* none */ }
      if (st.slides) { fullFrom = page; loadSlides(st.slides, st.slide); return; }
      if (st.full && st.view === 'graph') setFull(true, page);
      else st.full = '';
      setView(st.view);
      if (wantUid) openDetail(wantUid, wantFile);
      if (CFG.notice) showError(CFG.notice);   // a cref= that names nothing this server shows
    }).catch(function (e) { showError(e.message); });
  }

  /* ------------------------------------------------------------------ the file search (2026-11-12) */
  // The switches under the pickers (remembered by this browser, carried by the address), the state of the index
  // (polled while a pass runs: the server's start, Refresh, what cMeta changed), Refresh and the Statistics dialog.
  var filesPoll = null;
  function initFileSearch() {
    var row = $('cbr-files-row');
    if (!row) return;
    if (!FS.on) { row.hidden = true; return; }
    row.hidden = false;
    ['names', 'texts'].forEach(function (k) {
      var box = $('cbr-' + k);
      box.checked = st[k] === '1';
      box.addEventListener('change', function () {
        st[k] = box.checked ? '1' : '';
        try { localStorage.setItem('cbr-files-' + k, box.checked ? '1' : '0'); } catch (e) { /* ignore */ }
        if (st.q.trim() || st.view === 'browse') run();
        else syncUrl();
      });
    });
    var refresh = $('cbr-files-refresh');
    if (FS.manage) {
      refresh.hidden = false;
      refresh.addEventListener('click', function () {
        call('file_index', {do: 'sweep'}, 'refreshing the file index').then(filesState).catch(function (e) { showError(e.message); });
      });
    }
    // the statistics name the files of every repository: for the owners of a hosted site (and this machine) only
    if (!FS.manage) $('cbr-files-stats').hidden = true;
    $('cbr-files-stats').addEventListener('click', function () {
      var box = $('cbr-files-dialog');
      if (!box.hidden && box.getAttribute('data-what') === 'stats') { box.hidden = true; return; }
      call('file_stats', {}, 'reading the statistics').then(renderFileStats).catch(function (e) { showError(e.message); });
    });
  }
  // the progress of a pass: a bar with the phase's share done, and the time left from the rate this page observed
  // since the phase began (the first poll of a phase is the anchor; "about" after two polls with progress)
  var filesPace = {phase: '', done: 0, t: 0};
  function etaText(fi) {
    var now = Date.now();
    if (fi.phase !== filesPace.phase) { filesPace = {phase: fi.phase, done: fi.done || 0, t: now}; return ''; }
    var dt = (now - filesPace.t) / 1000, dd = (fi.done || 0) - filesPace.done;
    if (dt < 3 || dd <= 0 || !fi.total) return '';
    var left = (fi.total - fi.done) / (dd / dt);
    if (left < 60) return 'under a minute left';
    if (left < 3600) return 'about ' + Math.round(left / 60) + ' min left';
    return 'about ' + (left / 3600).toFixed(1) + ' h left';
  }
  function filesState(fi) {
    var el = $('cbr-files-state'), bar = $('cbr-files-bar');
    if (!el || !FS.on) return;
    if (filesPoll) { clearTimeout(filesPoll); filesPoll = null; }
    if (!fi) { el.textContent = ''; return; }
    el.classList.toggle('busy', !!fi.building);
    if (fi.building) {
      var pct = fi.total ? Math.min(100, Math.round(100 * (fi.done || 0) / fi.total)) : 0;
      var eta = etaText(fi);
      el.textContent = (fi.notice || 'the file index is being built') + (fi.total ? ' · ' + pct + '%' : '') + (eta ? ' · ' + eta : '');
      if (bar) { bar.hidden = false; bar.firstElementChild.style.width = pct + '%'; bar.title = pct + '%'; }
      filesPoll = setTimeout(function () {
        call('file_index', {}, null).then(filesState).catch(function () { el.textContent = ''; });
      }, 2000);
      return;
    }
    if (bar) bar.hidden = true;
    filesPace = {phase: '', done: 0, t: 0};
    if (fi.error) { el.textContent = 'the file index: ' + fi.error; return; }
    if (!fi.ready) { el.textContent = fi.notice || 'the file index is not built yet'; return; }
    var s = num(fi.files) + ' files of ' + num(fi.arts) + ' artifacts, ' + num(fi.texts) + ' with their text';
    if (fi.built) s += ' · last indexed ' + fi.built;
    el.textContent = s;
    el.title = (fi.dirs ? num(fi.dirs) + ' folders · ' : '') + fmtSize(fi.size || 0) + ' on disk · ' + (fi.db || '');
  }
  function renderFileStats(x) {
    var box = $('cbr-files-dialog');
    box.innerHTML = '';
    box.setAttribute('data-what', 'stats');
    box.hidden = false;
    var close = h('button', {type: 'button', class: 'cbr-link'}, 'close');
    close.addEventListener('click', function () { box.hidden = true; });
    if (!x || !x.ready) {
      box.appendChild(h('div', {class: 'cbr-dialog-bar'}, h('b', {}, 'File statistics'), close));
      box.appendChild(h('p', {}, x && x.on ? 'The index is not built yet.' : 'The file search is off on this server.'));
      return;
    }
    box.appendChild(h('div', {class: 'cbr-dialog-bar'}, h('b', {}, 'File statistics'),
      h('span', {}, num(x.files) + ' files (' + fmtSize(x.bytes) + ') in ' + num(x.dirs) + ' folders of ' + num(x.arts) +
        ' artifacts · ' + num(x.texts) + ' with their text indexed · as of ' + (x.built || '-') + ' · ' + x.ms + ' ms'), close));
    function table(title, head, rows) {
      box.appendChild(h('h3', {}, title));
      var t = h('table');
      var tr = h('tr');
      head.forEach(function (c) { tr.appendChild(h('th', {class: c.n ? 'n' : ''}, c.t)); });
      t.appendChild(tr);
      rows.forEach(function (r) {
        var row = h('tr');
        r.forEach(function (c, i) { row.appendChild(h('td', {class: head[i].n ? 'n' : ''}, String(c))); });
        t.appendChild(row);
      });
      box.appendChild(t);
    }
    table('Categories (by files)', [{t: 'category'}, {t: 'artifacts', n: 1}, {t: 'files', n: 1}, {t: 'size', n: 1}, {t: 'texts', n: 1}],
      x.categories.slice(0, 60).map(function (c) { return [c.cat, num(c.arts), num(c.files), fmtSize(c.bytes), num(c.texts)]; }));
    table('Repositories', [{t: 'repository'}, {t: 'artifacts', n: 1}, {t: 'files', n: 1}, {t: 'size', n: 1}],
      x.repos.map(function (r) { return [r.repo || '(registry)', num(r.arts), num(r.files), fmtSize(r.bytes)]; }));
    table('Kinds of files', [{t: 'extension'}, {t: 'files', n: 1}, {t: 'size', n: 1}],
      x.exts.map(function (e) { return [e.ext, num(e.files), fmtSize(e.bytes)]; }));
    table('Folders with the most files directly inside', [{t: 'category'}, {t: 'artifact'}, {t: 'folder'}, {t: 'files', n: 1}],
      x.folders.map(function (f) { return [f.cat, f.alias, f.rel || '(top)', num(f.files)]; }));
    table('The largest files', [{t: 'category'}, {t: 'artifact'}, {t: 'file'}, {t: 'size', n: 1}],
      x.big.map(function (f) { return [f.cat, f.alias, f.rel, fmtSize(f.bytes)]; }));
    table('!AI folders', [{t: 'part'}, {t: 'files', n: 1}, {t: 'size', n: 1}],
      x.ai.map(function (a) { return [a.part, num(a.files), fmtSize(a.bytes)]; }));
    table('Depth of the files inside their artifact (0 = at the top)', [{t: 'depth', n: 1}, {t: 'files', n: 1}],
      x.depths.map(function (d) { return [d.depth, num(d.files)]; }));
    box.scrollIntoView({block: 'nearest'});
  }
  // The connections are read in the background; any answer that carries the state of that index updates this
  // line (no polling: on the engine cserver every call can land in another worker process, with its own index)
  function subtitle(o) {
    if (o && o.total != null) options = o;
    if (o && o.index) indexState = o.index;
    if (!options) return;
    $('cbr-sub').textContent = 'Browse, search and graph ' + num(options.total) + ' artifacts in ' +
      options.cats.length + ' categories of ' + options.repos.length + ' repositories' +
      (indexState && indexState.ready ? ', joined by ' + num(indexState.links) + ' connections.' : '.');
  }
  init();
})();
