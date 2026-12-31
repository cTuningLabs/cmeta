/* Licensed under the Apache License, Version 2.0. See the COPYRIGHT and LICENSE files in the project root for details.
 *
 * cserver.browse - the Graph's "flow": small dots that move along what the graph draws, with no third-party libraries.
 *
 * From the artifacts to their category (or group), from there to the ways in that read it, and along the connections
 * that have a direction (uses: from a task to what it runs; ai_uses: from an artifact to the one whose memory its AI
 * sessions read). A connection without a direction carries nothing: the engine knows none for it.
 *
 * One canvas over the drawing, of its own: the graph is never drawn again for it. A dot goes to the end of its line and
 * on along a next one, else it starts anew elsewhere; there are DOTS_MAX at most, whatever the size of the graph. It
 * stops while the tab is hidden, and a reader who asked the system for less motion is never shown it.
 *
 * CBRFlow.start(svg, graph) -> {stop}. graph.flowLines(): the lines as they are drawn now, [[x1, y1, x2, y2, colour, id of
 * the end, id of the start], ...] in the units of the drawing; graph.flowView(): {x, y, k}, where it stands.
 */
(function () {
  'use strict';

  var DOTS_MAX = 240, DOTS_PER_LINE = 1.2;
  var SPEED = 90;          // px a second on screen, whatever the zoom
  var LINES_MS = 1000;     // how often the lines are asked for again (a node moved, a day of Play)

  function calm() { return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches); }

  // The lines by where they start: a dot at the end of one goes on along one of these
  function byStart(lines) {
    var out = {};
    lines.forEach(function (l, i) { (out[l[6]] = out[l[6]] || []).push(i); });
    return out;
  }
  // The next place of a dot, t along line i (0..1), after `far` px at the zoom k: [line, t] - on along a next line when
  // it reached the end, anywhere when there is none (pick: a random number below n)
  function advance(lines, next, i, t, far, k, pick) {
    var l = lines[i], long = Math.max(1, Math.hypot(l[2] - l[0], l[3] - l[1]) * k);
    t += far / long;
    if (t < 1) return [i, t];
    var on = next[l[5]];
    return on && on.length ? [on[pick(on.length)], 0] : [pick(lines.length), 0];
  }

  function start(svg, graph) {
    var wrap = svg.parentNode, c = document.createElement('canvas'), g = c.getContext('2d');
    var lines = [], next = {}, dots = [], raf = 0, last = 0, asked = 0, W = 0, H = 0, ratio = Math.min(2, window.devicePixelRatio || 1);
    c.className = 'cbr-canvas flow';
    c.setAttribute('aria-hidden', 'true');
    var top = wrap.querySelectorAll('.cbr-canvas');      // over the drawing, under the legend and the tools
    wrap.insertBefore(c, (top.length ? top[top.length - 1] : svg).nextSibling);
    function pick(n) { return Math.floor(Math.random() * n); }
    function ask(now) {
      asked = now;
      lines = graph.flowLines();
      next = byStart(lines);
      var n = Math.min(DOTS_MAX, Math.ceil(lines.length * DOTS_PER_LINE));
      dots = dots.filter(function (d) { return d[0] < lines.length; }).slice(0, n);
      while (dots.length < n) dots.push([pick(lines.length), Math.random()]);
    }
    function size() {
      if (svg.clientWidth === W && svg.clientHeight === H) return;
      W = svg.clientWidth; H = svg.clientHeight;
      c.width = Math.round(W * ratio); c.height = Math.round(H * ratio);
      c.style.width = W + 'px'; c.style.height = H + 'px';
    }
    function frame(now) {
      raf = 0;
      if (document.hidden) return;             // (visibilitychange starts it again)
      if (!last || now - asked > LINES_MS) ask(now);
      size();
      var v = graph.flowView(), far = last ? Math.min(50, now - last) / 1000 * SPEED : 0, by = {};
      last = now;
      g.setTransform(ratio, 0, 0, ratio, 0, 0);
      g.clearRect(0, 0, W, H);
      if (v) {
        dots.forEach(function (d) {
          var to = advance(lines, next, d[0], d[1], far, v.k, pick), l = lines[to[0]];
          d[0] = to[0]; d[1] = to[1];
          var x = (l[0] + (l[2] - l[0]) * d[1]) * v.k + v.x, y = (l[1] + (l[3] - l[1]) * d[1]) * v.k + v.y;
          if (x > -4 && y > -4 && x < W + 4 && y < H + 4) (by[l[4]] = by[l[4]] || []).push(x, y);
        });
        Object.keys(by).forEach(function (colour) {
          g.fillStyle = colour;
          g.beginPath();
          for (var i = 0; i < by[colour].length; i += 2) {
            g.moveTo(by[colour][i] + 2.2, by[colour][i + 1]);
            g.arc(by[colour][i], by[colour][i + 1], 2.2, 0, 6.2832);
          }
          g.fill();
        });
      }
      raf = requestAnimationFrame(frame);
    }
    function seen() { if (!document.hidden && !raf) { last = 0; raf = requestAnimationFrame(frame); } }
    document.addEventListener('visibilitychange', seen);
    raf = requestAnimationFrame(frame);
    return {
      stop: function () {
        document.removeEventListener('visibilitychange', seen);
        if (raf) cancelAnimationFrame(raf);
        raf = -1;
        if (c.parentNode) c.parentNode.removeChild(c);
      },
      dots: function () { return dots.length; }
    };
  }

  window.CBRFlow = {start: start, calm: calm, advance: advance, byStart: byStart};
})();
