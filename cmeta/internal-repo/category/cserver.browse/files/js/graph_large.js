/* Licensed under the Apache License, Version 2.0. See the COPYRIGHT and LICENSE files in the project root for details.
 *
 * cserver.browse - the graph of thousands of artifacts, on a canvas, with no third-party libraries.
 *
 * graph.js draws up to LARGE artifacts as SVG elements; beyond that a browser spends seconds on the elements alone,
 * and CBRGraph.create hands the same data and the same options to this file: the picture and the hand stay the same
 * (wheel, drag, click, double-click, hover, Connections, all names, as at a day, the matches lit), drawn on two
 * canvases laid over the SVG element, which keeps its place in the page:
 *
 *   base   every node, the lines always drawn, the names that find room. While the reader pans or zooms it is moved
 *          and scaled as one picture and drawn anew a few times a second, so the hand never waits for the drawing
 *   over   the node under the pointer (else the selected one) with its neighbours, their lines and names, over the
 *          faded base: a hover draws a few dozen things, never the whole graph
 *
 * The layout with category (or opened group) nodes needs no simulation: each hub is a disc, its artifacts on a
 * sunflower spiral around it, the best connected in the middle; the discs are packed side by side, those that connect
 * the most next to each other. Without hubs the connections are the springs, and the repulsion is summed over a
 * quadtree (Barnes and Hut): a step costs about N log N, not N * N.
 *
 * CBRGraphLarge.create(svg, {nodes, links}, opts): the arguments and the methods of CBRGraph.create.
 */
(function () {
  'use strict';

  var GOLDEN = Math.PI * (3 - Math.sqrt(5));
  var STEP = 12;          // the pitch of the spiral, in world units: about 20 between two neighbours
  var DISC_GAP = 34;      // the room between two discs, at least; NAME_PX of the fitted picture (their names stand there)
  var NAME_PX = 20;
  var MIN_DOT = 1.3;      // a dot is never smaller than this on screen, in px
  var HIT_PX = 9;         // how far outside a dot the pointer still counts
  var LABELS_MAX = 420;   // more artifacts than this in view: the names of the hubs alone (unless all are asked for)
  var REDRAW_MS = 140;    // while the picture is moved as one, it is drawn anew this often
  var CHUNK = 800;        // the lines of one stroke: one path of ten thousand lines draws many times slower
  var PALE = 0.16;        // what is known later than the day, or does not match the words, on a graph that shows them

  function now() { return (window.performance && performance.now) ? performance.now() : Date.now(); }

  // The discs side by side: the biggest in the middle, each next one where it touches two placed ones (or one), as
  // near as it gets to those it connects to and to the middle; wide rather than high, as a screen is.
  // d: [{r, x, y}], sorted by r, the biggest first; pull(i, j): how strongly two of them connect; high: the height of
  // the screen in px
  function packDiscs(d, pull, high) {
    var area = 0;
    d.forEach(function (c) { area += c.r * c.r; });
    var gap = Math.max(DISC_GAP, NAME_PX * 2.3 * Math.sqrt(area) / (high || 600));
    for (var i = 0; i < d.length; i++) {
      if (!i) { d[0].x = d[0].y = 0; continue; }
      var a = d[i], best = null, bestS = Infinity, near = [], sum = 0, j, p, q;
      for (j = 0; j < i; j++) { var w = pull(i, j); if (w) { near.push([d[j], w]); sum += w; } }
      var consider = function (x, y) {
        for (var k = 0; k < i; k++) {
          var c = d[k], ox = c.x - x, oy = c.y - y, need = c.r + a.r + gap - 0.01;
          if (ox * ox + oy * oy < need * need) return;
        }
        var s = Math.sqrt(x * x / 2.4 + y * y) * (sum ? 0.6 : 1);
        for (k = 0; k < near.length; k++) {
          s += Math.sqrt(Math.pow(near[k][0].x - x, 2) + Math.pow(near[k][0].y - y, 2)) * near[k][1] / sum * 0.4;
        }
        if (s < bestS) { bestS = s; best = [x, y]; }
      };
      for (j = 0; j < i; j++) {
        p = d[j];
        var rp = p.r + a.r + gap;
        for (var t = 0; t < 12; t++) consider(p.x + Math.cos(t * Math.PI / 6) * rp, p.y + Math.sin(t * Math.PI / 6) * rp);
        for (var m = j + 1; m < i; m++) {
          q = d[m];
          var rq = q.r + a.r + gap, dx = q.x - p.x, dy = q.y - p.y, dd = Math.sqrt(dx * dx + dy * dy);
          if (dd > rp + rq || !dd) continue;
          var u = (rp * rp - rq * rq + dd * dd) / (2 * dd), h2 = rp * rp - u * u;
          if (h2 < 0) continue;
          var h = Math.sqrt(h2), mx = p.x + dx / dd * u, my = p.y + dy / dd * u;
          consider(mx - dy / dd * h, my + dx / dd * h);
          consider(mx + dy / dd * h, my - dx / dd * h);
        }
      }
      a.x = best[0]; a.y = best[1];
    }
  }

  // The repulsion of every node on every other one, summed over a quadtree of the plane: a square far away enough
  // for its size counts as one body in its middle. The arrays are kept from step to step.
  function Tree(n) {
    var cap = n * 6 + 64;
    var kid = new Int32Array(cap * 4), body = new Int32Array(cap), next = new Int32Array(n);
    var mx = new Float64Array(cap), my = new Float64Array(cap), mass = new Float64Array(cap), half = new Float64Array(cap);
    var stack = new Int32Array(4096), used = 0;
    function cell(h) {
      var c = used++;
      if (c >= cap) return -1;
      kid[4 * c] = kid[4 * c + 1] = kid[4 * c + 2] = kid[4 * c + 3] = -1;
      body[c] = -1; mx[c] = my[c] = mass[c] = 0; half[c] = h;
      return c;
    }
    this.build = function (X, Y) {
      var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, i;
      for (i = 0; i < n; i++) {
        if (X[i] < x0) x0 = X[i]; if (X[i] > x1) x1 = X[i];
        if (Y[i] < y0) y0 = Y[i]; if (Y[i] > y1) y1 = Y[i];
      }
      var size = Math.max(x1 - x0, y1 - y0, 1) / 2 + 1, rx = (x0 + x1) / 2, ry = (y0 + y1) / 2;
      used = 0;
      cell(size);
      for (i = 0; i < n; i++) {
        var c = 0, cx = rx, cy = ry, h = size, x = X[i], y = Y[i], put = i;
        next[i] = -1;
        for (;;) {
          mass[c]++; mx[c] += x; my[c] += y;
          h = half[c] / 2;
          var leaf = kid[4 * c] < 0 && kid[4 * c + 1] < 0 && kid[4 * c + 2] < 0 && kid[4 * c + 3] < 0;
          if (leaf && body[c] < 0 && mass[c] === 1) { body[c] = put; break; }
          if (h < 1e-3 || used + 2 >= cap) { next[put] = body[c]; body[c] = put; break; }     // on top of each other: one chain
          if (leaf && body[c] >= 0) {                  // the one that was alone here goes one square down
            var o = body[c], oq = (X[o] > cx ? 1 : 0) + (Y[o] > cy ? 2 : 0), oc = cell(h);
            kid[4 * c + oq] = oc;
            body[oc] = o; body[c] = -1; mass[oc] = 1; mx[oc] = X[o]; my[oc] = Y[o];
            for (var z = next[o]; z >= 0; z = next[z]) { mass[oc]++; mx[oc] += X[z]; my[oc] += Y[z]; }
          }
          var qd = (x > cx ? 1 : 0) + (y > cy ? 2 : 0), k = kid[4 * c + qd];
          if (k < 0) { k = cell(h); kid[4 * c + qd] = k; }
          cx += (qd & 1 ? h : -h); cy += (qd & 2 ? h : -h);
          c = k;
        }
      }
      for (i = 0; i < used; i++) if (mass[i]) { mx[i] /= mass[i]; my[i] /= mass[i]; }
    };
    this.push = function (X, Y, VX, VY, force) {
      for (var i = 0; i < n; i++) {
        var top = 0, x = X[i], y = Y[i], fx = 0, fy = 0;
        stack[top++] = 0;
        while (top) {
          var c = stack[--top], m = mass[c];
          if (!m) continue;
          var dx = x - mx[c], dy = y - my[c], d2 = dx * dx + dy * dy, w = half[c] * 2;
          var leaf = kid[4 * c] < 0 && kid[4 * c + 1] < 0 && kid[4 * c + 2] < 0 && kid[4 * c + 3] < 0;
          if (leaf || w * w < d2 * 1.2) {
            if (body[c] === i && next[i] < 0) continue;
            if (d2 < 1) { d2 = 1; dx = ((i * 7919) % 13 - 6) / 6 || 0.3; dy = ((i * 104729) % 13 - 6) / 6 || -0.3; }
            if (d2 < 60) d2 = Math.sqrt(60 * d2);      // two dots side by side: no explosion
            fx += dx * m / d2; fy += dy * m / d2;
            continue;
          }
          for (var q = 0; q < 4; q++) { var k = kid[4 * c + q]; if (k >= 0) stack[top++] = k; }
        }
        VX[i] += fx * force; VY[i] += fy * force;
      }
    };
  }

  function create(svg, data, opts) {
    var tStart = now();
    opts = opts || {};
    if (svg._cbrStop) svg._cbrStop();
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    var wrap = svg.parentNode, W = svg.clientWidth || 900, H = svg.clientHeight || 600;
    var ratio = Math.min(2, window.devicePixelRatio || 1);

    function isWay(n) { return n.kind === 'way'; }
    var nodes = (data.nodes || []).filter(function (n) { return !isWay(n); }), P = nodes.length;      // the nodes of the layout,
    nodes = nodes.concat((data.nodes || []).filter(isWay));                                          // then the ways in
    var N = nodes.length, byId = {};
    nodes.forEach(function (n, i) { n.i = i; byId[n.id] = n; });
    var links = (data.links || []).filter(function (l) { return byId[l.s] && byId[l.t] && l.s !== l.t; });
    var M = links.length, i, j;
    var A = new Int32Array(M), B = new Int32Array(M);
    var X = new Float64Array(N), Y = new Float64Array(N), R = new Float64Array(N);
    // who is next to whom: the lines of node i are row[at[i]] ... row[at[i + 1] - 1]
    var at = new Int32Array(N + 1), row = new Int32Array(2 * M);
    for (j = 0; j < M; j++) { A[j] = byId[links[j].s].i; B[j] = byId[links[j].t].i; at[A[j] + 1]++; at[B[j] + 1]++; }
    for (i = 0; i < N; i++) at[i + 1] += at[i];
    var fill = at.slice();
    for (j = 0; j < M; j++) { row[fill[A[j]]++] = j; row[fill[B[j]]++] = j; }

    var dark = !!opts.dark, namesAll = !!opts.labelsAll, showLinks = !!opts.showLinks, lit = !!data.lit;
    var hubs = nodes.filter(function (n) { return n.kind === 'category' || n.kind === 'group'; });
    var linksShape = !hubs.length;
    var hubOf = new Int32Array(N).fill(-1), members = {};
    links.forEach(function (l, k) {
      if (l.k !== 'member') return;
      hubOf[B[k]] = A[k];
      (members[A[k]] = members[A[k]] || []).push(B[k]);
    });
    function isHub(n) { return n.kind === 'category' || n.kind === 'group'; }
    function radius(n) {
      if (n.kind === 'core') return 15;
      if (n.kind === 'way') return 12;
      if (n.kind === 'category' || n.open) return 9 + Math.min(9, Math.sqrt(n.n || 1) / 3);
      if (n.kind === 'group') return Math.max(16, 5 * Math.sqrt(n.n || 1));
      return 3 + Math.min(5.5, Math.sqrt(n.deg || 0)) + (n.hop === 0 ? 3 : 0);
    }
    for (i = 0; i < N; i++) R[i] = radius(nodes[i]);

    /* -------------------------------------------------------------- the layout */
    var discR = new Float64Array(N);           // the disc of a hub, its artifacts in it (0: none)
    function layoutDiscs() {
      hubs.forEach(function (h) {
        var mine = (members[h.i] || []).slice().sort(function (a, b) {
          return (nodes[b].deg || 0) - (nodes[a].deg || 0) || a - b;
        });
        var start = Math.pow((R[h.i] + 12) / STEP, 2);
        mine.forEach(function (k, n) {
          var r = STEP * Math.sqrt(start + n), t = n * GOLDEN;
          X[k] = Math.cos(t) * r; Y[k] = Math.sin(t) * r;      // around its hub, which finds its place next
        });
        discR[h.i] = mine.length ? STEP * Math.sqrt(start + mine.length) + 10 : R[h.i];
      });
      var K = hubs.length, order = hubs.slice().sort(function (a, b) { return discR[b.i] - discR[a.i] || a.i - b.i; });
      var place = {}, tie = {};
      order.forEach(function (h, k) { place[h.i] = k; });
      function hubAt(k) { return isHub(nodes[k]) ? k : hubOf[k]; }
      links.forEach(function (l, k) {
        if (l.k === 'member' || l.k === 'core' || l.k === 'reads') return;
        var a = place[hubAt(A[k])], b = place[hubAt(B[k])];
        if (a === undefined || b === undefined || a === b) return;
        var key = Math.max(a, b) * K + Math.min(a, b);
        tie[key] = (tie[key] || 0) + (l.w || 1);
      });
      var core = nodes.filter(function (n) { return n.kind === 'core'; })[0];
      var d = order.map(function (h) { return {r: discR[h.i], h: h}; });
      packDiscs(d, function (a, b) { return tie[a * K + b] || 0; }, H);
      d.forEach(function (c) {
        (members[c.h.i] || []).forEach(function (k) { X[k] += c.x; Y[k] += c.y; });
        X[c.h.i] = c.x; Y[c.h.i] = c.y;
      });
      if (core) {                              // the cMeta node above the discs, in the middle
        var top = Infinity, l = Infinity, r = -Infinity;
        d.forEach(function (c) { top = Math.min(top, c.y - c.r); l = Math.min(l, c.x - c.r); r = Math.max(r, c.x + c.r); });
        X[core.i] = (l + r) / 2; Y[core.i] = top - 120;
      }
    }

    // Without hubs: springs along the lines (one of a node with many lines is weak), the repulsion of the quadtree, a
    // little pull to the middle; it cools down in STEPS steps
    var STEPS = 220, tree = null, VX, VY, weak, share, stepNo = 0, springs = [];
    function seedSprings() {
      VX = new Float64Array(N); VY = new Float64Array(N); weak = new Float64Array(M); share = new Float64Array(M);
      tree = new Tree(P);
      stepNo = 0;
      springs = [];
      for (var e = 0; e < M; e++) if (A[e] < P && B[e] < P) springs.push(e);
      // the start: one spiral, the nodes in the order a walk along the lines finds them, from the best connected one
      var seen = new Uint8Array(N), q = [], n = 0, k, order = nodes.slice(0, P).map(function (x, k2) { return k2; }).sort(function (a, b) {
        return (at[b + 1] - at[b]) - (at[a + 1] - at[a]) || a - b;
      });
      order.forEach(function (s) {
        if (seen[s]) return;
        seen[s] = 1; q.push(s);
        for (; n < q.length; n++) {
          var u = q[n], r = 14 * Math.sqrt(n + 0.5), t = n * GOLDEN;
          X[u] = Math.cos(t) * r; Y[u] = Math.sin(t) * r;
          for (k = at[u]; k < at[u + 1]; k++) {
            var v = A[row[k]] === u ? B[row[k]] : A[row[k]];
            if (v < P && !seen[v]) { seen[v] = 1; q.push(v); }
          }
        }
      });
      for (k = 0; k < M; k++) {
        var da = at[A[k] + 1] - at[A[k]], db = at[B[k] + 1] - at[B[k]];
        weak[k] = 1 / Math.min(da, db);
        share[k] = da / (da + db);
      }
    }
    function step() {
      var alpha = Math.pow(0.004, stepNo / STEPS), k, a, b;
      stepNo++;
      for (var s = 0; s < springs.length; s++) {
        k = springs[s]; a = A[k]; b = B[k];
        var dx = X[b] + VX[b] - X[a] - VX[a] || 0.01, dy = Y[b] + VY[b] - Y[a] - VY[a] || 0.01;
        var d = Math.sqrt(dx * dx + dy * dy), f = (d - 46) / d * alpha * weak[k] * 0.9;
        dx *= f; dy *= f;
        VX[b] -= dx * share[k]; VY[b] -= dy * share[k];
        VX[a] += dx * (1 - share[k]); VY[a] += dy * (1 - share[k]);
      }
      tree.build(X, Y);
      tree.push(X, Y, VX, VY, 95 * alpha);
      for (k = 0; k < P; k++) {
        VX[k] -= X[k] * 0.035 * alpha; VY[k] -= Y[k] * 0.055 * alpha;       // wide rather than high
        VX[k] *= 0.6; VY[k] *= 0.6;
        X[k] += VX[k]; Y[k] += VY[k];
      }
    }

    // the ways in, on a ring around everything (graph.js)
    function placeWays() {
      var ways = nodes.filter(function (n) { return n.kind === 'way'; });
      if (!ways.length) return;
      var b = bounds(true), wants = ways.map(function (n) {
        var x = 0, y = 0, c = 0, k;
        for (k = at[n.i]; k < at[n.i + 1]; k++) {
          var l = links[row[k]], v = B[row[k]];
          if (l.k === 'reads' && !l.all && A[row[k]] === n.i && nodes[v].kind !== 'way') { x += X[v]; y += Y[v]; c++; }
        }
        return c ? Math.atan2(y / c - (b.y0 + b.y1) / 2, x / c - (b.x0 + b.x1) / 2) : null;
      });
      links.forEach(function (l, e) {          // one that works through another stands beside it
        if (l.k === 'reads' && B[e] >= P && wants[A[e] - P] === null) wants[A[e] - P] = wants[B[e] - P];
      });
      window.CBRGraph.ringOf(b, wants).forEach(function (p, k) { X[ways[k].i] = p.x; Y[ways[k].i] = p.y; });
    }

    /* -------------------------------------------------------------- the canvases */
    function layer(name) {
      var c = document.createElement('canvas');
      c.className = 'cbr-canvas ' + name;
      c.style.transformOrigin = '0 0';
      wrap.insertBefore(c, svg.nextSibling);
      return c;
    }
    var over = layer('over'), base = layer('base');         // (each goes in right after the SVG: the base below)
    var gb = base.getContext('2d'), go = over.getContext('2d');
    base.setAttribute('role', 'img');
    base.setAttribute('aria-label', svg.getAttribute('aria-label') || 'The results and their connections');
    svg.style.visibility = 'hidden';
    var hand = over;                           // what the pointer talks to: the layer on top

    var ink = {};
    function readInk() {                       // the page's own colours (dark and light)
      var s = getComputedStyle(svg);
      ['fg', 'muted', 'surface', 'edge', 'edge-hi', 'uses', 'accent'].forEach(function (k) {
        ink[k] = s.getPropertyValue('--cbr-' + k).trim() || '#888';
      });
      ink.font = getComputedStyle(wrap).fontFamily || 'sans-serif';
      nodes.forEach(function (n) { n.c = n.kind === 'core' || n.kind === 'way' ? ink.fg : (n.rest ? ink.muted : window.CBRGraph.nodeColour(n, dark)); });
    }
    function sizeCanvas() {
      W = svg.clientWidth || W; H = svg.clientHeight || H;
      [base, over].forEach(function (c) {
        c.width = Math.round(W * ratio); c.height = Math.round(H * ratio);
        c.style.width = W + 'px'; c.style.height = H + 'px';
      });
    }

    // the state of each node on the screen: 0 as it is, 1 pale (known later than the day, or not one of the words'),
    // 2 not there (known later, while the view grows day by day)
    var state = new Uint8Array(N), asAt = '', growing = false, size = new Float64Array(N), known = 0;
    function readState() {
      for (var k = 0; k < N; k++) {
        var n = nodes[k], late = !!asAt && !!n.d && n.d > asAt;
        size[k] = n.n || 0;
        if (asAt && growing && n.ds) { size[k] = window.CBRGraph.countAt(n.ds, asAt); late = !size[k]; }
        else if (asAt && growing && n.kind === 'category') { size[k] = 0; late = true; }   // (its artifacts bring it, below)
        state[k] = late ? (growing ? 2 : 1) : (lit && !n.m && n.kind !== 'core' && n.kind !== 'way' ? 1 : 0);
      }
      if (asAt && growing) {
        for (k = 0; k < N; k++) {
          var h = hubOf[k];
          if (h < 0 || state[k] === 2 || nodes[h].kind !== 'category') continue;
          size[h]++;
          state[h] = lit && !nodes[h].m ? 1 : 0;
        }
      }
      known = 0;                               // how many artifacts are known that day
      for (k = 0; k < N; k++) {
        if (nodes[k].kind === 'group') known += size[k];
        else if (nodes[k].kind === 'artifact' && !(asAt && nodes[k].d > asAt) && !(hubOf[k] >= 0 && nodes[hubOf[k]].kind === 'group')) known++;
      }
    }

    var view = {x: 0, y: 0, k: 1}, drawnView = {x: 0, y: 0, k: 1};
    // the dot of a node on the screen, in px: zoomed in it grows less than the drawing, so that the names find room
    function dot(k, z) {
      var r = R[k] * (z > 1 && nodes[k].kind === 'artifact' ? Math.pow(z, 0.55) : z);
      return Math.max(r, isHub(nodes[k]) ? 4 : (lit && !state[k] ? 3 : MIN_DOT));
    }

    function strokeLines(g, list, z, style, width, alpha, dash) {
      if (!list.length) return;
      g.strokeStyle = style; g.lineWidth = width; g.globalAlpha = alpha;
      g.setLineDash(dash || []);
      for (var c = 0; c < list.length; c += CHUNK) {
        g.beginPath();
        for (var e = c, end = Math.min(c + CHUNK, list.length); e < end; e++) {
          var a = A[list[e]], b = B[list[e]];
          g.moveTo(X[a] * z + view.x, Y[a] * z + view.y);
          g.lineTo(X[b] * z + view.x, Y[b] * z + view.y);
        }
        g.stroke();
      }
      g.setLineDash([]);
      g.globalAlpha = 1;
    }
    function arrows(g, list, z, style, alpha) {                   // where a one-way line ends
      if (z < 0.35) return;
      g.fillStyle = style; g.globalAlpha = alpha;
      g.beginPath();
      list.forEach(function (e) {
        var a = A[e], b = B[e], dx = X[b] - X[a], dy = Y[b] - Y[a], d = Math.sqrt(dx * dx + dy * dy) || 1;
        dx /= d; dy /= d;
        var x = X[b] * z + view.x - dx * (dot(b, z) + 2), y = Y[b] * z + view.y - dy * (dot(b, z) + 2), s = 6;
        g.moveTo(x, y); g.lineTo(x - dx * s - dy * s / 2, y - dy * s + dx * s / 2); g.lineTo(x - dx * s + dy * s / 2, y - dy * s - dx * s / 2);
        g.closePath();
      });
      g.fill();
      g.globalAlpha = 1;
    }
    function seen(k, z, pad) {
      var x = X[k] * z + view.x, y = Y[k] * z + view.y;
      return x > -pad && y > -pad && x < W + pad && y < H + pad;
    }
    // the dots of a list of nodes, one path per colour
    function dots(g, list, z, alpha) {
      var by = {};
      list.forEach(function (k) { var c = nodes[k].c; (by[c] = by[c] || []).push(k); });
      g.globalAlpha = alpha;
      Object.keys(by).forEach(function (c) {
        g.fillStyle = c;
        g.beginPath();
        by[c].forEach(function (k) {
          var r = dot(k, z), x = X[k] * z + view.x, y = Y[k] * z + view.y;
          if (r < 1.8) g.rect(x - r, y - r, 2 * r, 2 * r);       // a speck: a square costs a tenth of a circle
          else { g.moveTo(x + r, y); g.arc(x, y, r, 0, 6.2832); }
        });
        g.fill();
      });
      g.globalAlpha = 1;
    }
    function ring(g, k, z, style, width) {
      g.strokeStyle = style; g.lineWidth = width;
      g.beginPath();
      g.arc(X[k] * z + view.x, Y[k] * z + view.y, dot(k, z) + width / 2 + 0.5, 0, 6.2832);
      g.stroke();
    }

    function square(g, k, z, style, width) {                      // a way in
      var r = Math.max(6, dot(k, z)), x = X[k] * z + view.x - r, y = Y[k] * z + view.y - r;
      g.fillStyle = ink.surface; g.fillRect(x, y, 2 * r, 2 * r);
      g.strokeStyle = style; g.lineWidth = width; g.strokeRect(x, y, 2 * r, 2 * r);
    }

    /* the names: on a grid of the screen, so that none covers another */
    var wide = new Float64Array(N);            // the width of a name at its nominal size (0: not measured yet)
    function nameOf(n) {
      var s = n.label.length > 48 ? n.label.slice(0, 46) + '…' : n.label;
      return isHub(n) ? s + ' (' + (lit && !asAt ? Number(n.m || 0).toLocaleString('en-US') + ' of ' : '') + Number(size[n.i]).toLocaleString('en-US') + ')' : s;
    }
    function fontOf(n) { return isHub(n) || n.kind === 'core' || n.kind === 'way' ? '600 12px ' : (n.hop === 0 ? '700 11px ' : '10.5px '); }
    function cellsOf(r, fn) {
      for (var cx = Math.floor(r.x0 / 64); cx <= Math.floor(r.x1 / 64); cx++) {
        for (var cy = Math.floor(r.y0 / 64); cy <= Math.floor(r.y1 / 64); cy++) if (fn(cx + ',' + cy)) return true;
      }
      return false;
    }
    function Names() {
      var grid = {}, list = this.list = [];
      this.add = function (g, k, z, force) {
        var n = nodes[k], hub = isHub(n), x = X[k] * z + view.x, y = Y[k] * z + view.y, w;
        if (hub || !wide[k]) { g.font = fontOf(n) + ink.font; wide[k] = g.measureText(nameOf(n)).width; }
        w = wide[k];
        var r = hub ? {x0: x - w / 2, y0: y - Math.max(discR[k] * z, dot(k, z)) - 17} : {x0: x + (isWay(n) ? Math.max(6, dot(k, z)) + 3 : dot(k, z)) + 4, y0: y - 7};
        r.x1 = r.x0 + w; r.y1 = r.y0 + 14; r.k = k;
        if (r.x1 < 0 || r.y1 < 0 || r.x0 > W || r.y0 > H) return false;
        if (!force && cellsOf(r, function (c) {
          return (grid[c] || []).some(function (o) { return r.x0 < o.x1 + 3 && o.x0 < r.x1 + 3 && r.y0 < o.y1 && o.y0 < r.y1; });
        })) return false;
        cellsOf(r, function (c) { (grid[c] = grid[c] || []).push(r); return false; });
        list.push(r);
        return true;
      };
      this.draw = function (g, alphaOf) {
        g.lineJoin = 'round'; g.lineWidth = 3; g.strokeStyle = ink.surface; g.fillStyle = ink.fg; g.textBaseline = 'middle';
        list.forEach(function (r) {
          var n = nodes[r.k], s = nameOf(n);
          g.font = fontOf(n) + ink.font;
          g.globalAlpha = alphaOf ? alphaOf(r.k) : 1;
          g.strokeText(s, r.x0, (r.y0 + r.y1) / 2);
          g.fillText(s, r.x0, (r.y0 + r.y1) / 2);
        });
        g.globalAlpha = 1;
      };
    }

    // which lines are always drawn, by kind: worked out once per change of the state, not per frame
    var always = null, names = new Names();
    function readLines() {
      always = {link: [], uses: [], ai: [], glink: [], core: [], reads: [], paleLink: []};
      var between = 0, k;
      for (k = 0; k < M; k++) if (links[k].k === 'glink' && isHub(nodes[A[k]]) && isHub(nodes[B[k]])) between++;
      for (k = 0; k < M; k++) {
        var l = links[k], kind = l.k, a = state[A[k]], b = state[B[k]];
        if (kind === 'member' || a === 2 || b === 2) continue;
        if (kind === 'glink') {
          if (!(isHub(nodes[A[k]]) && isHub(nodes[B[k]]) && between <= 150) && !showLinks) continue;
          if (asAt && growing && l.ws && !window.CBRGraph.countAt(l.ws, asAt)) continue;
        }
        if (kind === 'link' && !linksShape && !showLinks) continue;
        if (kind === 'reads' && l.all) continue;
        always[a || b ? 'paleLink' : kind].push(k);
      }
      if (always.paleLink.length) {                 // the uses and the links between groups that fade fade as they are
        always.paleLink = always.paleLink.filter(function (e) { return links[e].k !== 'core'; });
      }
    }
    var lastDraw = 0;
    function drawBase() {
      var t = now(), g = gb, z = view.k, k, list = [[], [], []], lits = [], inView = 0, ways = [];
      if (!always) readLines();
      g.setTransform(ratio, 0, 0, ratio, 0, 0);
      g.clearRect(0, 0, W, H);
      base.style.transform = over.style.transform = '';
      drawnView = {x: view.x, y: view.y, k: view.k};
      // the lines between groups lie under everything, each by its share of the thickest
      var top = 1;
      always.glink.forEach(function (e) { top = Math.max(top, links[e].w || 1); });
      always.glink.forEach(function (e) { strokeLines(g, [e], z, ink['edge-hi'], 0.8 + 5 * Math.sqrt((links[e].w || 1) / top), 0.3); });
      // the disc of a hub: its artifacts belong to it, no line needed
      hubs.forEach(function (h) {
        if (!(discR[h.i] > R[h.i]) || state[h.i] === 2) return;
        g.beginPath();
        g.arc(X[h.i] * z + view.x, Y[h.i] * z + view.y, discR[h.i] * z, 0, 6.2832);
        g.globalAlpha = 1; g.fillStyle = ink.surface; g.fill();
        g.fillStyle = h.c; g.globalAlpha = dark ? 0.09 : 0.06; g.fill();
        g.strokeStyle = h.c; g.lineWidth = 1; g.globalAlpha = 0.35; g.stroke();
      });
      g.globalAlpha = 1;
      var many = always.link.length + always.paleLink.length, thin = many > 4000 ? 0.6 : 0.9;
      strokeLines(g, always.paleLink, z, ink.edge, thin, lit || asAt ? 0.18 : 0.3);
      if (linksShape) strokeLines(g, always.link, z, ink.edge, thin, many > 4000 ? 0.3 : 0.7);
      else if (always.link.length) {               // every connection asked for: in the colour of where each comes from
        var by = {};
        always.link.forEach(function (e) { var c = nodes[A[e]].c; (by[c] = by[c] || []).push(e); });
        Object.keys(by).forEach(function (c) { strokeLines(g, by[c], z, c, 0.8, many > 4000 ? 0.16 : 0.4); });
      }
      strokeLines(g, always.core, z, ink.edge, 1.4, 0.8, [5, 4]);
      strokeLines(g, always.reads, z, ink.muted, 1, 0.8, [2, 4]);
      strokeLines(g, always.uses, z, ink.uses, 1.1, 0.6);
      strokeLines(g, always.ai, z, ink.uses, 1.1, 0.6, [6, 3]);
      arrows(g, always.uses.concat(always.ai), z, ink.uses, 0.8);
      for (k = 0; k < N; k++) {
        if (state[k] === 2 || !seen(k, z, 40)) { if (!isHub(nodes[k]) || state[k] === 2) continue; }
        if (nodes[k].kind === 'way') { ways.push(k); continue; }
        if (isHub(nodes[k]) || nodes[k].kind === 'core') { list[2].push(k); continue; }
        inView++;
        if (lit && !state[k]) lits.push(k); else list[state[k]].push(k);
      }
      dots(g, list[1], z, PALE);
      dots(g, list[0], z, 1);
      dots(g, lits, z, 1);
      if (lits.length) lits.forEach(function (k2) { ring(g, k2, z, ink.accent, 1.2); });
      list[2].forEach(function (k2) {              // the hubs last, on a rim of the surface; a closed group is a bubble
        dots(g, [k2], z, state[k2] === 1 ? PALE * 1.6 : (nodes[k2].kind === 'group' && !nodes[k2].open ? 0.85 : 1));
        ring(g, k2, z, ink.surface, 2);
      });
      ways.forEach(function (k2) { square(g, k2, z, ink.fg, 2); });
      names = new Names();
      ways.forEach(function (k2) { names.add(g, k2, z, true); });
      list[2].sort(function (a, b) { return state[a] - state[b] || (nodes[b].n || 0) - (nodes[a].n || 0); })
        .forEach(function (k2) { names.add(g, k2, z, nodes[k2].kind === 'core'); });
      var called = lit && !namesAll ? lits : list[0].concat(lits);
      if (namesAll || (lit ? lits.length : inView) <= LABELS_MAX || z > 1.6) {
        called.filter(function (k2) { return seen(k2, z, 0); })
          .sort(function (a, b) { return (nodes[b].deg || 0) - (nodes[a].deg || 0) || a - b; })
          .slice(0, 3000)
          .forEach(function (k2) { names.add(g, k2, z, false); });
      }
      names.draw(g, function (k2) { return state[k2] === 1 ? 0.45 : 1; });
      lastDraw = now() - t;
      drawOver();
    }

    /* -------------------------------------------------------------- the node under the pointer, and the selected one */
    var hover = null, pinned = null;
    function drawOver() {
      var g = go, z = view.k, n = hover || pinned;
      if (n && state[n.i] === 2) n = null;
      g.setTransform(ratio, 0, 0, ratio, 0, 0);
      g.clearRect(0, 0, W, H);
      base.style.opacity = n ? '0.28' : '';
      if (!n) return;
      var mine = {link: [], uses: [], ai: []}, near = [], done = {}, k, e;
      done[n.i] = 1;
      for (k = at[n.i]; k < at[n.i + 1]; k++) {
        e = row[k];
        var v = A[e] === n.i ? B[e] : A[e];
        if (state[v] === 2) continue;
        if (!done[v]) { done[v] = 1; near.push(v); }
        if (links[e].k !== 'member') (mine[links[e].k] || mine.link).push(e);
      }
      if (discR[n.i] > R[n.i]) {
        g.beginPath();
        g.arc(X[n.i] * z + view.x, Y[n.i] * z + view.y, discR[n.i] * z, 0, 6.2832);
        g.strokeStyle = n.c; g.lineWidth = 1.5; g.stroke();
      }
      strokeLines(g, mine.link, z, ink['edge-hi'], 1.2, near.length > 200 ? 0.35 : 0.75);
      strokeLines(g, mine.uses, z, ink.uses, 1.8, 1);
      strokeLines(g, mine.ai, z, ink.uses, 1.8, 1, [6, 3]);
      arrows(g, mine.uses.concat(mine.ai), z, ink.uses, 1);
      dots(g, near.filter(function (v3) { return nodes[v3].kind !== 'way'; }), z, 1);
      near.forEach(function (v3) { if (nodes[v3].kind === 'way') square(g, v3, z, ink.fg, 2); });
      if (n.kind === 'way') square(g, n.i, z, ink.accent, 2.5);
      else { dots(g, [n.i], z, 1); ring(g, n.i, z, ink.accent, 2.5); }
      var mark = new Names();
      mark.add(g, n.i, z, true);
      near.sort(function (a, b) { return (isHub(nodes[b]) ? 1 : 0) - (isHub(nodes[a]) ? 1 : 0) || (nodes[b].deg || 0) - (nodes[a].deg || 0); })
        .slice(0, 400).forEach(function (v2) { mark.add(g, v2, z, false); });
      mark.draw(g);
    }
    function setHover(n) {
      if (n === hover) return;
      hover = n;
      drawOver();
      hand.classList.toggle('over-node', !!n);
    }

    // The node under the pointer: a grid of the plane, looked up around the point. Of the dots in reach the one whose
    // rim is nearest; a hub's name counts as the hub
    var CELL = 60, places = null;
    function readPlaces() {
      places = {};
      for (var k = 0; k < N; k++) {
        var key = Math.floor(X[k] / CELL) + ',' + Math.floor(Y[k] / CELL);
        (places[key] = places[key] || []).push(k);
      }
    }
    function nodeAt(wx, wy, reach) {
      if (!places) readPlaces();
      var z = view.k, tol = reach / z, best = null, bestS = Infinity, k, r;
      for (k = 0; k < hubs.length; k++) {          // a bubble may be wider than the cells around the point
        if (state[hubs[k].i] === 2) continue;
        r = Math.sqrt(Math.pow(X[hubs[k].i] - wx, 2) + Math.pow(Y[hubs[k].i] - wy, 2)) - dot(hubs[k].i, z) / z;
        if (r < 0 && r < bestS) { best = hubs[k]; bestS = r; }
      }
      var far = tol + 10;
      for (var cx = Math.floor((wx - far) / CELL); cx <= Math.floor((wx + far) / CELL); cx++) {
        for (var cy = Math.floor((wy - far) / CELL); cy <= Math.floor((wy + far) / CELL); cy++) {
          (places[cx + ',' + cy] || []).forEach(function (i2) {
            if (state[i2] === 2) return;
            var s = Math.sqrt(Math.pow(X[i2] - wx, 2) + Math.pow(Y[i2] - wy, 2)) - dot(i2, z) / z;
            if (s <= tol && s < bestS) { best = nodes[i2]; bestS = s; }
          });
        }
      }
      if (best && bestS <= 0) return best;
      var px = wx * z + view.x, py = wy * z + view.y;
      names.list.some(function (o) {
        if (px < o.x0 || px > o.x1 || py < o.y0 || py > o.y1) return false;
        best = nodes[o.k];
        return true;
      });
      return best;
    }

    /* -------------------------------------------------------------- pan, zoom, drag */
    // A gesture moves the drawn picture as one; it is drawn anew every REDRAW_MS and when the hand rests. A graph that
    // draws in no time is simply drawn (what a script spends on it is the smaller part: the browser paints it after).
    var raf = 0, rest = 0, lastBase = 0;
    function show() {
      raf = 0;
      if (hidden) return;
      if (lastDraw < 1.5 || now() - lastBase > REDRAW_MS) { drawBase(); lastBase = now(); }
      else {
        var s = view.k / drawnView.k, tr = 'translate(' + (view.x - drawnView.x * s) + 'px,' + (view.y - drawnView.y * s) + 'px) scale(' + s + ')';
        base.style.transform = over.style.transform = tr;
        clearTimeout(rest);
        rest = setTimeout(function () { drawBase(); lastBase = now(); }, 90);
      }
      if (opts.onZoom) opts.onZoom(view.k);
    }
    function ask() { if (!raf) raf = requestAnimationFrame(show); }
    function again() { always = null; if (!hidden) { drawBase(); lastBase = now(); } }

    function toWorld(ev) {
      var r = svg.getBoundingClientRect();
      return {x: (ev.clientX - r.left - view.x) / view.k, y: (ev.clientY - r.top - view.y) / view.k};
    }
    var drag = null, pan = null, moved = false, userView = false, hidden = false;
    hand.onpointerdown = function (ev) {
      if (hidden || (ev.button !== undefined && ev.button !== 0)) return;
      var w = toWorld(ev), n = nodeAt(w.x, w.y, 3);
      moved = false;
      if (n && !isHub(n) && n.kind !== 'core') { drag = {node: n, x: ev.clientX, y: ev.clientY}; hand.classList.add('dragging'); }
      else { pan = {x: ev.clientX, y: ev.clientY, vx: view.x, vy: view.y}; hand.classList.add('panning'); }
      try { hand.setPointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
    };
    hand.onpointermove = function (ev) {
      var w;
      if (drag) {
        if (Math.abs(ev.clientX - drag.x) + Math.abs(ev.clientY - drag.y) > 3) moved = true;
        if (!moved) return;
        w = toWorld(ev);
        X[drag.node.i] = w.x; Y[drag.node.i] = w.y;
        places = null; lastBase = 0;
        ask();
      } else if (pan) {
        if (Math.abs(ev.clientX - pan.x) + Math.abs(ev.clientY - pan.y) > 3) moved = true;
        view.x = pan.vx + (ev.clientX - pan.x);
        view.y = pan.vy + (ev.clientY - pan.y);
        userView = true;
        ask();
      } else if (!hidden) {
        w = toWorld(ev);
        setHover(nodeAt(w.x, w.y, HIT_PX));
      }
    };
    hand.onpointerup = hand.onpointercancel = function () {
      drag = null; pan = null;
      hand.classList.remove('dragging'); hand.classList.remove('panning');
    };
    hand.onpointerleave = function () { if (!drag && !pan) setHover(null); };
    // a click selects at once, its detail waits for the double-click interval (as graph.js)
    var selectTimer = 0;
    hand.onclick = function (ev) {
      if (hidden) return;
      if (moved) { moved = false; return; }
      var w = toWorld(ev), n = nodeAt(w.x, w.y, HIT_PX);
      pinned = n;
      drawOver();
      clearTimeout(selectTimer);
      if (n && opts.onSelect && ev.detail < 2) selectTimer = setTimeout(function () { opts.onSelect(n); }, 300);
    };
    hand.ondblclick = function (ev) {
      clearTimeout(selectTimer);
      if (hidden) return;
      var w = toWorld(ev), n = nodeAt(w.x, w.y, HIT_PX);
      if (!n) { userView = false; fit(); return; }
      if (opts.onFocus) opts.onFocus(n);
    };
    var wheelDy = 0, wheelX = 0, wheelY = 0, wheelRaf = 0;
    function zoomTo(k2, mx, my) {
      k2 = Math.max(0.02, Math.min(20, k2));
      view.x = mx - (mx - view.x) * (k2 / view.k);
      view.y = my - (my - view.y) * (k2 / view.k);
      view.k = k2;
    }
    hand.onwheel = function (ev) {
      ev.preventDefault();
      if (hidden) return;
      var dy = ev.deltaY * (ev.deltaMode === 1 ? 16 : (ev.deltaMode === 2 ? H : 1));
      if (Math.abs(dy) < 0.5) return;
      var r = svg.getBoundingClientRect();
      wheelX = ev.clientX - r.left; wheelY = ev.clientY - r.top;
      wheelDy += dy;
      userView = true;
      if (!wheelRaf) {
        wheelRaf = requestAnimationFrame(function () {
          wheelRaf = 0;
          zoomTo(view.k * Math.exp(-Math.max(-300, Math.min(300, wheelDy)) * 0.0015), wheelX, wheelY);
          wheelDy = 0;
          show();
        });
      }
    };

    function bounds(noWays) {
      var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (var k = 0; k < N; k++) {
        if (noWays && nodes[k].kind === 'way') continue;
        var r = Math.max(discR[k], R[k]);
        x0 = Math.min(x0, X[k] - r); x1 = Math.max(x1, X[k] + r); y0 = Math.min(y0, Y[k] - r); y1 = Math.max(y1, Y[k] + r);
      }
      return {x0: x0, y0: y0, x1: x1, y1: y1};
    }
    function fit() {
      if (!N) return;
      var b = bounds();
      view.k = Math.max(0.02, Math.min(1.4, (W - 40) / Math.max(b.x1 - b.x0, 1), (H - 60) / Math.max(b.y1 - b.y0, 1)));
      view.x = W / 2 - (b.x0 + b.x1) / 2 * view.k;
      view.y = H / 2 + 6 - (b.y0 + b.y1) / 2 * view.k;
      if (!hidden) { drawBase(); lastBase = now(); }
      if (opts.onZoom) opts.onZoom(view.k);
    }

    /* -------------------------------------------------------------- the start */
    var tLayout = null, tBuild = 0, t0 = now(), frameNo = 0, stopped = false;
    function conceal(on) {
      if (on === hidden) return;
      hidden = on;
      base.style.visibility = over.style.visibility = on ? 'hidden' : '';
      if (opts.onBusy) opts.onBusy(on, N);
    }
    function settle() {
      placeWays();
      tLayout = now() - t0;
      places = null;
      conceal(false);
      if (!userView) fit(); else again();
      if (opts.onSettled) opts.onSettled(tLayout);
    }
    function arrange() {
      var until = now() + 24;
      frameNo = 0;
      while (stepNo < STEPS && now() < until) step();
      if (stopped) return;
      if (stepNo < STEPS) { frameNo = requestAnimationFrame(arrange); return; }
      settle();
    }
    function layout() {
      t0 = now();
      tLayout = null;
      if (!linksShape) { layoutDiscs(); settle(); return; }
      seedSprings();
      conceal(true);
      frameNo = requestAnimationFrame(arrange);
    }
    readInk();
    sizeCanvas();
    readState();
    if (opts.selectId && byId[opts.selectId]) pinned = byId[opts.selectId];
    tBuild = now() - tStart;
    layout();

    function stop() {
      stopped = true;
      clearTimeout(selectTimer); clearTimeout(rest);
      if (raf) cancelAnimationFrame(raf);
      if (wheelRaf) cancelAnimationFrame(wheelRaf);
      if (frameNo) cancelAnimationFrame(frameNo);
      conceal(false);
      [base, over].forEach(function (c) { if (c.parentNode) c.parentNode.removeChild(c); });
      svg.style.visibility = '';
      svg._cbrStop = null;
    }
    svg._cbrStop = stop;

    return {
      large: true,
      stop: stop,
      fit: function () { userView = false; fit(); },
      reset: function () {
        var b = bounds();
        view.k = 1; view.x = W / 2 - (b.x0 + b.x1) / 2; view.y = H / 2 - (b.y0 + b.y1) / 2;
        userView = true;
        again();
        if (opts.onZoom) opts.onZoom(1);
      },
      relayout: function () { userView = false; layout(); },
      setLabels: function (on) { namesAll = !!on; again(); },
      setLinks: function (on) { showLinks = !!on; again(); },
      setDark: function (on) { dark = !!on; readInk(); again(); },
      select: function (id) { pinned = byId[id] || null; drawOver(); },
      setAsAt: function (day, grow) { asAt = day || ''; growing = !!grow; readState(); again(); return known; },
      resize: function () { sizeCanvas(); if (userView) again(); else fit(); },
      flowLines: function () {                 // for flow.js, as graph.js says them
        var out = [];
        links.forEach(function (l, e) {
          if (l.k !== 'member' && l.k !== 'uses' && l.k !== 'ai' && (l.k !== 'reads' || l.all)) return;
          var f = l.k === 'uses' || l.k === 'ai' ? A[e] : B[e], t = f === A[e] ? B[e] : A[e];
          if (!state[f] && state[t] !== 2) out.push([X[f], Y[f], X[t], Y[t], ink.fg, nodes[t].id, nodes[f].id]);      // (ink: among thousands of dots)
        });
        return out;
      },
      flowView: function () { return hidden ? null : view; },
      layoutMs: function () { return tLayout; },
      buildMs: function () { return tBuild; },
      drawMs: function () { return lastDraw; }
    };
  }

  window.CBRGraphLarge = {create: create, packDiscs: packDiscs, Tree: Tree};
})();
