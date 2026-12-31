/* cserver.browse - the values that wait for a person: two people wrote about one variable of an artifact and neither had
   seen the other's value. Both are kept, the later one is used, and here a person says which one is right or wrong. One
   box for the list of /browse and its detail panel, and for the artifact page (cserver.cref inlines this file).

     cmetaWords({api: function (action, params) -> Promise of the answer, rows: [{uid, cat, alias, record, may, used,
                 others}], link: function (row) -> address or '', done: function (answer)}) -> element

   It looks dark where the page around it does (#cbr.dark, .cxr-dark), also when that changes while it is there.

   A word is a new dated entry of the artifact (the engine's ck_mark): nothing is written over, and Undo takes it back
   the same way. No dependency. Licensed under the Apache License, Version 2.0. */

(function () {
  'use strict';

  var CSS =
    '.cwd{--fg:#14161a;--muted:#6b7280;--line:#e2c88a;--bg:#fffaf0;--row:#fff;--accent:#2a78d6;--bad:#b3261e;color:var(--fg);' +
      'font:14px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}' +
    '#cbr.dark .cwd,.cxr-dark .cwd{--fg:#e8eaee;--muted:#9aa3b2;--line:#5c4d26;--bg:#221e14;--row:#1b1f27;--accent:#3987e5;--bad:#ef6b6b}' +
    '.cwd-q{border:1px solid var(--line);background:var(--bg);border-radius:8px;padding:10px 12px;margin:0 0 10px}' +
    '.cwd-q h4{margin:0 0 6px;font-size:15px;font-weight:600;overflow-wrap:anywhere}.cwd-q h4 a{color:var(--accent);text-decoration:none}' +
    '.cwd-q h4 small{font-weight:400;color:var(--muted)}' +
    '.cwd-v{display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px;background:var(--row);border:1px solid var(--line);border-radius:6px;padding:6px 10px;margin:5px 0}' +
    '.cwd-v b{font-size:16px;overflow-wrap:anywhere}.cwd-v span{color:var(--muted);font-size:13px}.cwd-v .cwd-now{color:var(--fg);border:1px solid var(--line);border-radius:10px;padding:0 8px;font-size:12px}' +
    '.cwd-b{margin-left:auto;display:flex;gap:6px;flex-wrap:wrap}' +
    '.cwd button{font:inherit;font-size:13px;padding:3px 12px;border-radius:6px;border:1px solid var(--accent);background:none;color:var(--accent);cursor:pointer}' +
    '.cwd button.cwd-right{background:var(--accent);color:#fff}.cwd button.cwd-wrong{border-color:var(--bad);color:var(--bad)}.cwd button:disabled{opacity:.5;cursor:default}' +
    '.cwd-why{width:100%;box-sizing:border-box;font:inherit;font-size:13px;padding:4px 8px;margin-top:4px;border:1px solid var(--line);border-radius:6px;background:var(--row);color:var(--fg)}' +
    '.cwd-head{margin:0 0 8px;color:var(--fg)}.cwd-note{color:var(--muted);font-size:13px;margin:6px 0 0}.cwd-err{color:var(--bad);font-size:13px;margin:6px 0 0;overflow-wrap:anywhere}';

  function h(tag, attrs) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { if (k === 'class') e.className = attrs[k]; else e.setAttribute(k, attrs[k]); });
    for (var i = 2; i < arguments.length; i++) {
      var kid = arguments[i];
      if (kid == null || kid === false) continue;
      e.appendChild(typeof kid === 'string' ? document.createTextNode(kid) : kid);
    }
    return e;
  }

  function valueText(x) {
    if (x.gone) return x.id ? '(no longer there)' : '(no value: said to be wrong)';
    var v = 'value' in x ? x.value : x.record;
    return v !== null && typeof v === 'object' ? JSON.stringify(v) : String(v);
  }
  // when, on the reader's own clock: a moment with its zone; a day stays the day it names
  function whenText(at) {
    var s = String(at || '');
    if (s.length <= 10) return s;
    var d = new Date(s);
    if (isNaN(d)) return s;
    return d.toLocaleDateString('en-GB', {day: 'numeric', month: 'short', year: 'numeric'}) + ', ' +
      d.toLocaleTimeString('en-GB', {hour: '2-digit', minute: '2-digit'});
  }
  function whoText(x) {
    var who = String(x.by || '').split(',')[0] || (x.source ? 'an import (' + x.source + ')' : 'an entry without a name');
    return who + ' · ' + whenText(x.at);
  }

  function question(o, row) {
    var box = h('div', {class: 'cwd-q'}), at = String(row.record).indexOf(':');
    var name = at < 0 ? row.record : row.record.slice(at + 1), file = at < 0 ? '' : row.record.slice(0, at);
    var url = o.link && row.alias ? o.link(row) : '';
    var why = null;

    function draw(text) {
      box.textContent = '';
      box.appendChild(h('h4', {}, name, h('small', {}, (row.alias ? ' of ' : ' in ' + file)), row.alias ? (url ? h('a', {href: url}, row.alias) : row.alias) : null,
                        row.alias ? h('small', {}, ' (' + row.cat + ', ' + file + ')') : null));
      // the values that say the same are one line: one word is about all of them
      var lines = [], by = {};
      [row.used].concat(row.others).forEach(function (x, n) {
        var k = valueText(x);
        if (by[k]) by[k].who.push(whoText(x));
        else { by[k] = {x: x, used: n === 0, who: [whoText(x)]}; lines.push(by[k]); }
      });
      lines.forEach(function (l) {
        var v = h('div', {class: 'cwd-v'}, h('b', {}, valueText(l.x)), h('span', {}, l.who.join(' and ')), l.used ? h('span', {class: 'cwd-now'}, 'used now') : null);
        if (row.may && l.x.id) {
          var r = h('button', {type: 'button', class: 'cwd-right', title: 'Use this value, and set the others aside'}, 'This one is right');
          var w = h('button', {type: 'button', class: 'cwd-wrong', title: 'Do not use this value'}, 'This one is wrong');
          r.addEventListener('click', function () { say(l, 'right'); });
          w.addEventListener('click', function () { say(l, 'wrong'); });
          v.appendChild(h('div', {class: 'cwd-b'}, r, w));
        }
        box.appendChild(v);
      });
      if (row.may) {
        why = h('input', {type: 'text', class: 'cwd-why', maxlength: '300', placeholder: 'Why (if you like): a few words for the others', 'aria-label': 'Why'});
        box.appendChild(why);
      }
      box.appendChild(h('p', {class: text ? 'cwd-err' : 'cwd-note'}, text || (row.may ? 'Nothing is deleted, whatever you say, and you can take it back.'
        : 'Nothing is deleted. A person who may write here can say which one is right.')));
    }

    function post(what, id, reason) {
      Array.prototype.forEach.call(box.querySelectorAll('button'), function (b) { b.disabled = true; });
      return o.api('word', {uid: row.uid, id: id, say: what, reason: reason || ''});
    }
    function say(l, what) {
      var text = valueText(l.x);
      post(what, l.x.id, why && why.value.trim()).then(function (d) {
        var still = (d.waiting || []).filter(function (x) { return x.record === row.record; })[0];
        if (still) { row.used = still.used; row.others = still.others; draw(d.why ? 'Not written: ' + d.why : ''); }
        else if (d.why) {                               // somebody was faster: nothing waits here any more
          box.textContent = '';
          box.appendChild(h('div', {class: 'cwd-v'}, h('b', {}, name), h('span', {}, 'Nothing was written: ' + d.why)));
        }
        else {
          box.textContent = '';
          var undo = h('button', {type: 'button'}, 'Undo');
          undo.addEventListener('click', function () {
            post('undecided', l.x.id).then(function (u) { draw(''); if (o.done) o.done(u); }, function (e) { draw(String(e.message || e)); });
          });
          box.appendChild(h('div', {class: 'cwd-v'}, h('b', {}, name), h('span', {}, (row.alias ? 'of ' + row.alias + ': ' : '') + (what === 'right' ? text + ' is used now.' : text + ' is no longer used.')),
                            h('div', {class: 'cwd-b'}, undo)));
        }
        if (o.done) o.done(d);
      }, function (e) { draw(String(e.message || e)); });
    }
    draw('');
    return box;
  }

  window.cmetaWords = function (o) {
    if (!document.getElementById('cwd-css')) document.head.appendChild(h('style', {id: 'cwd-css'}, CSS));
    var box = h('div', {class: 'cwd'});
    if ((o.rows || []).length) box.appendChild(h('p', {class: 'cwd-head'}, 'People wrote different values for the same thing. The latest one is used until somebody decides.'));
    (o.rows || []).forEach(function (row) { box.appendChild(question(o, row)); });
    return box;
  };
})();
