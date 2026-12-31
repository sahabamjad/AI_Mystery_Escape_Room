/* light.js - light and shadow. A light shines along many rays; every ray stops
   at a wall or a shut door. The end points form the lit polygon. */
"use strict";
const Light = {
  see: null,                       // rows of booleans: does light pass this tile?

  polygon(x, y, radius, rays) {
    const pts = [];
    for (let i = 0; i < rays; i++) {
      const a = (i / rays) * Math.PI * 2;
      const d = this.ray(x, y, Math.cos(a), Math.sin(a), radius);
      pts.push(x + Math.cos(a) * d, y + Math.sin(a) * d);
    }
    return pts;
  },
  ray(x, y, dx, dy, max) {
    let tx = Math.floor(x), ty = Math.floor(y);
    const sx = dx > 0 ? 1 : -1, sy = dy > 0 ? 1 : -1;
    const ix = Math.abs(1 / dx), iy = Math.abs(1 / dy);
    let nx = (dx > 0 ? tx + 1 - x : x - tx) * ix, ny = (dy > 0 ? ty + 1 - y : y - ty) * iy, d = 0;
    while (d < max) {
      const vertical = nx > ny;
      if (vertical) { d = ny; ny += iy; ty += sy; } else { d = nx; nx += ix; tx += sx; }
      const row = this.see[ty];
      if (!row || !row[tx]) {
        // let light climb the wall that faces the viewer, so walls are visible
        return Math.min(max, d + (vertical && sy < 0 ? 1.0 / Math.max(0.35, Math.abs(dy)) : 0.22));
      }
    }
    return max;
  },
  clear(ax, ay, bx, by) {          // line of sight between two points
    const n = Math.max(1, Math.ceil(Math.hypot(bx - ax, by - ay) * 5));
    for (let i = 0; i <= n; i++) {
      const row = this.see[Math.floor(ay + ((by - ay) * i) / n)];
      if (!row || !row[Math.floor(ax + ((bx - ax) * i) / n)]) return false;
    }
    return true;
  },
};
