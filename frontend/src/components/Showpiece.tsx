// The animated centrepieces: calm dots along the pointed-at Sankey band and the
// orbit of recurring payments. All drawn on canvas with useCanvasLoop, so they pause off
// screen and in background tabs, do less on slow devices and hold still with reduced motion.

import { useMemo, useRef, useState } from "react";
import { t } from "../i18n";
import { dateShort, eur, eur0, intervalName } from "../lib/format";
import { motionTier, useCanvasLoop } from "./Motion";

// --- colour helpers ------------------------------------------------------------------------

// Canvas can't read CSS variables, so a colour like var(--good) is resolved through a hidden probe.
export function resolveColor(css: string): [number, number, number] {
  if (typeof document === "undefined") return [128, 128, 128];
  const probe = document.createElement("span");
  probe.style.color = css;
  probe.style.display = "none";
  document.body.appendChild(probe);
  const m = getComputedStyle(probe).color.match(/[\d.]+/g) ?? ["128", "128", "128"];
  probe.remove();
  return [Number(m[0]), Number(m[1]), Number(m[2])];
}

export const rgba = ([r, g, b]: [number, number, number], a: number) => `rgba(${r},${g},${b},${a.toFixed(3)})`;

function roundRect(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

// A small seeded random so the same data always draws the same particles.
function seeded(seed: number) {
  let s = seed | 0;
  return () => {
    s = (s + 0x6d2b79f5) | 0;
    let x = Math.imul(s ^ (s >>> 15), 1 | s);
    x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x;
    return ((x ^ (x >>> 14)) >>> 0) / 4294967296;
  };
}

// --- money flowing through the Sankey ---------------------------------------------------------

// from/to: the colour where a band starts and where it ends; nw: the width of the node it runs into;
// delay: when the band starts pouring in (ms). share and nw are kept for callers but not needed here.
export type Band = { key: string; x0: number; a0: number; a1: number; x1: number; b0: number; b1: number; from: string; to: string; share: number; nw: number; delay: number };

type Rgb = [number, number, number];

const bez = (p0: number, p1: number, p2: number, p3: number, u: number) => {
  const v = 1 - u;
  return v * v * v * p0 + 3 * v * v * u * p1 + 3 * v * u * u * p2 + u * u * u * p3;
};
const mix = (a: Rgb, b: Rgb, u: number): Rgb => [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u];

// How many dots drift along a band, how long one takes to cross it (ms) and how far each one
// glows (px).
const DOTS = 7;
const CROSS = 9000;
const DOT_R = 5;

// Calm by design: at rest nothing moves (the bands only pour in once, in styles.css). Only the band
// under the pointer gets a few slow, soft dots drifting along it, which fade in when you point at it
// and fade out when you leave. Once they have faded the loop stops, so a chart nobody points at costs
// nothing. Reduced motion and the "off" setting draw no dots at all.
export function FlowParticles({ bands, W, hot }: { bands: Band[]; W: number; hot: string | null }) {
  const tier = motionTier();
  const colors = useMemo(() => {
    const known = new Map<string, Rgb>();
    const rc = (c: string) => known.get(c) ?? known.set(c, resolveColor(c)).get(c)!;
    return bands.map((b) => [rc(b.from), rc(b.to)] as [Rgb, Rgb]);
  }, [bands]);
  // How visible each band's dots are, easing toward 1 on the pointed-at band and 0 elsewhere.
  const lit = useRef(new Float64Array(0));
  if (lit.current.length !== bands.length) lit.current = new Float64Array(bands.length);
  const ref = useCanvasLoop(
    ({ ctx, w, t: now, dt, still }) => {
      if (still || tier === 0) return false;
      const k = w / W;
      const ease = 1 - Math.exp(-dt / 220);
      const hj = hot ? bands.findIndex((b) => b.key === hot) : -1;
      let busy = false;
      ctx.globalCompositeOperation = "lighter";
      bands.forEach((b, j) => {
        const l = (lit.current[j] += ((j === hj ? 1 : 0) - lit.current[j]) * ease);
        if (l < 0.01) {
          lit.current[j] = 0;
          return;
        }
        busy = true;
        const xm = (b.x0 + b.x1) / 2;
        for (let i = 0; i < DOTS; i++) {
          const lane = (((i * 0.618) % 1) - 0.5) * 0.7;
          const u = (now / CROSS + i / DOTS + ((i * 0.37) % 0.1)) % 1;
          const x = bez(b.x0, xm, xm, b.x1, u) * k;
          const top = bez(b.a0, b.a0, b.b0, b.b0, u), bot = bez(b.a1, b.a1, b.b1, b.b1, u);
          const y = (top + (bot - top) * (0.5 + lane)) * k;
          const a = 0.55 * Math.sin(Math.PI * u) * l;
          if (a < 0.01) continue;
          const c = mix(colors[j][0], colors[j][1], u);
          const g = ctx.createRadialGradient(x, y, 0, x, y, DOT_R);
          g.addColorStop(0, rgba(mix(c, [255, 255, 255], 0.4), a));
          g.addColorStop(1, rgba(c, 0));
          ctx.fillStyle = g;
          ctx.beginPath();
          ctx.arc(x, y, DOT_R, 0, Math.PI * 2);
          ctx.fill();
        }
      });
      ctx.globalCompositeOperation = "source-over";
      // Keep going while a band is pointed at or its dots are still fading out.
      return busy || hj >= 0;
    },
    // A new pointed-at band restarts the loop, which stops by itself once the dots have faded.
    [bands, colors, W, tier, hot],
  );
  return <canvas ref={ref} className="overlay-canvas" aria-hidden="true" />;
}

// --- the orbit of recurring payments ---------------------------------------------------------------

export type OrbitItem = { key: string; name: string; interval: string; next_date: string; amount: number; monthly_cost: number; color: string };

// Every rhythm Groschen knows, with the days one round of its orbit takes. Only the rhythms that
// occur get a ring; they spread out evenly between the sun and the edge.
export const ORBITS: [string, number][] = [
  ["weekly", 7],
  ["biweekly", 14],
  ["4-weekly", 28],
  ["monthly", 30.44],
  ["bimonthly", 60.88],
  ["quarterly", 91.31],
  ["half-yearly", 182.62],
  ["yearly", 365.25],
];

function ringsFor(items: OrbitItem[]): [string, number, number][] {
  const used = ORBITS.filter(([k]) => items.some((i) => i.interval === k));
  const list = used.length ? used : [ORBITS[3]];
  return list.map(([k, days], i) => [k, list.length === 1 ? 0.55 : 0.3 + (0.51 * i) / (list.length - 1), days]);
}

type Placed = { item: OrbitItem; x: number; y: number; r: number; depth: number };

// Every recurring payment circles the month on the ring of its interval. It travels toward
// the front as its next payment gets closer and reaches the marker on the day it is due.
// Moving the pointer tilts the whole system a little.
export function OrbitView({ items, monthly, onPick }: { items: OrbitItem[]; monthly: number; onPick: (item: OrbitItem) => void }) {
  const tier = motionTier();
  const tilt = useRef({ x: 0, y: 0, tx: 0, ty: 0 });
  const placed = useRef<Placed[]>([]);
  const [hover, setHover] = useState<Placed | null>(null);
  const hoverKey = hover?.item.key ?? null;
  const colors = useMemo(
    () => ({
      items: items.map((i) => resolveColor(i.color)),
      accent: resolveColor("var(--accent)"),
      line: resolveColor("var(--muted)"),
      ink: resolveColor("var(--ink)"),
      surface: resolveColor("var(--surface)"),
    }),
    [items],
  );
  const today = useMemo(() => {
    const d = new Date();
    return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());
  }, []);
  const stars = useMemo(() => {
    const rand = seeded(7);
    return Array.from({ length: 60 }, () => ({ x: rand(), y: rand(), r: rand() * 1.2 + 0.3, p: rand() * 6 }));
  }, []);
  const top = useMemo(() => new Set([...items].sort((a, b) => b.monthly_cost - a.monthly_cost).slice(0, 5).map((i) => i.key)), [items]);
  const rings = useMemo(() => ringsFor(items), [items]);

  const ref = useCanvasLoop(
    ({ ctx, w, h, t: now, dt, still }) => {
      const tl = tilt.current;
      const ease = still ? 1 : Math.min(1, dt / 220);
      tl.x += (tl.tx - tl.x) * ease;
      tl.y += (tl.ty - tl.y) * ease;
      const sway = still || tier < 2 ? 0 : Math.sin(now / 9000) * 0.05;
      const yaw = sway + tl.x * 0.18;
      const squash = 0.36 + tl.y * 0.08;
      const cx = w / 2, cy = h / 2 + 6;
      const R = Math.min(w / 2 - 20, (h / 2 - 26) / squash);
      // stars
      for (const s of stars) {
        const tw = still ? 0.5 : 0.5 + 0.5 * Math.sin(now / 1400 + s.p);
        ctx.fillStyle = rgba(colors.line, 0.12 + 0.18 * tw);
        ctx.beginPath();
        ctx.arc(s.x * w, s.y * h, s.r, 0, Math.PI * 2);
        ctx.fill();
      }
      const ring = (f: number, front: boolean) => {
        ctx.beginPath();
        ctx.ellipse(cx, cy, R * f, R * f * squash, 0, front ? 0 : Math.PI, front ? Math.PI : Math.PI * 2);
        ctx.strokeStyle = rgba(colors.line, front ? 0.45 : 0.2);
        ctx.lineWidth = front ? 1.3 : 1;
        ctx.setLineDash(front ? [] : [3, 5]);
        ctx.stroke();
        ctx.setLineDash([]);
      };
      // where each payment is right now
      const list: Placed[] = items.map((it) => {
        const ringDef = rings.find(([k]) => k === it.interval) ?? rings[0];
        const next = Date.parse(`${it.next_date}T00:00:00Z`);
        const until = Math.max(0, (next - today) / 86400000);
        const theta = Math.PI / 2 - 2 * Math.PI * Math.min(1, until / ringDef[2]) + yaw;
        const rr = R * ringDef[1];
        const depth = Math.sin(theta);
        const size = Math.max(4.5, Math.min(20, 4 + Math.sqrt(it.monthly_cost) * 1.5)) * (0.78 + 0.22 * (depth + 1));
        return { item: it, x: cx + rr * Math.cos(theta), y: cy + rr * squash * depth, r: size, depth };
      });
      placed.current = list;
      for (const [, f] of rings) ring(f, false);
      const planet = (p: Placed, idx: number) => {
        const c = colors.items[idx];
        const hot = hoverKey === p.item.key;
        const dim = hoverKey && !hot ? 0.45 : 1;
        if (hot) {
          const glow = ctx.createRadialGradient(p.x, p.y, p.r * 0.5, p.x, p.y, p.r * 2.6);
          glow.addColorStop(0, rgba(c, 0.45));
          glow.addColorStop(1, rgba(c, 0));
          ctx.fillStyle = glow;
          ctx.beginPath();
          ctx.arc(p.x, p.y, p.r * 2.6, 0, Math.PI * 2);
          ctx.fill();
        }
        const g = ctx.createRadialGradient(p.x - p.r * 0.35, p.y - p.r * 0.4, p.r * 0.1, p.x, p.y, p.r);
        g.addColorStop(0, `rgba(255,255,255,${0.85 * dim})`);
        g.addColorStop(0.25, rgba(c, dim));
        g.addColorStop(1, rgba(c.map((v) => v * 0.55) as [number, number, number], dim));
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r * (hot ? 1.15 : 1), 0, Math.PI * 2);
        ctx.fill();
      };
      // Names for the biggest payments (and the one under the pointer), front ones first,
      // skipping any that would overlap a name already placed.
      const labels = () => {
        const taken: [number, number, number, number][] = [];
        const wanted = list.filter((p) => hoverKey === p.item.key || top.has(p.item.key));
        wanted.sort((a, b) => Number(hoverKey === b.item.key) - Number(hoverKey === a.item.key) || b.depth - a.depth);
        for (const p of wanted) {
          const hot = hoverKey === p.item.key;
          const text = p.item.name.length > 18 ? `${p.item.name.slice(0, 17)}…` : p.item.name;
          ctx.font = `${hot ? 600 : 500} 11.5px Figtree Variable, system-ui, sans-serif`;
          const box: [number, number, number, number] = [p.x + p.r + 5, p.y - 8, ctx.measureText(text).width, 16];
          if (!hot && taken.some((t) => box[0] < t[0] + t[2] && t[0] < box[0] + box[2] && box[1] < t[1] + t[3] && t[1] < box[1] + box[3])) continue;
          taken.push(box);
          // A soft plate under the name keeps it readable where it crosses another payment.
          roundRect(ctx, box[0] - 4, box[1] - 1, box[2] + 8, box[3] + 2, 6);
          ctx.fillStyle = rgba(colors.surface, hot ? 0.92 : 0.72);
          ctx.fill();
          ctx.textAlign = "left";
          ctx.fillStyle = rgba(colors.ink, hot ? 1 : 0.75);
          ctx.fillText(text, box[0], p.y + 4);
        }
      };
      const order = list.map((p, i) => [p, i] as const).sort((a, b) => a[0].depth - b[0].depth);
      for (const [p, i] of order) if (p.depth < 0) planet(p, i);
      // the month in the middle
      const pulse = still ? 1 : 1 + Math.sin(now / 900) * 0.04;
      const sun = ctx.createRadialGradient(cx, cy, 2, cx, cy, 46 * pulse);
      sun.addColorStop(0, rgba(colors.accent, 0.95));
      sun.addColorStop(0.35, rgba(colors.accent, 0.55));
      sun.addColorStop(1, rgba(colors.accent, 0));
      ctx.fillStyle = sun;
      ctx.beginPath();
      ctx.arc(cx, cy, 46 * pulse, 0, Math.PI * 2);
      ctx.fill();
      for (const [, f] of rings) ring(f, true);
      for (const [p, i] of order) if (p.depth >= 0) planet(p, i);
      labels();
      // the "due" marker at the front
      const my = cy + R * rings[rings.length - 1][1] * squash + 14;
      ctx.fillStyle = rgba(colors.accent, 0.9);
      ctx.beginPath();
      ctx.moveTo(cx, my - 8);
      ctx.lineTo(cx - 5, my);
      ctx.lineTo(cx + 5, my);
      ctx.closePath();
      ctx.fill();
      ctx.font = "600 11px Figtree Variable, system-ui, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(t("orbit.due"), cx, my + 13);
    },
    [items, colors, hoverKey, today, tier, rings],
  );

  const find = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - r.left, y = e.clientY - r.top;
    let best: Placed | null = null;
    for (const p of placed.current) {
      const d = Math.hypot(p.x - x, p.y - y);
      if (d <= p.r + 6 && (!best || p.depth > best.depth)) best = p;
    }
    return { best, x, y, r };
  };

  return (
    <div className="orbit">
      <canvas
        ref={ref}
        role="img"
        aria-label={t("orbit.label", { n: items.length, amount: eur(monthly) })}
        className={hover ? "picking" : undefined}
        onPointerMove={(e) => {
          const { best, x, y, r } = find(e);
          tilt.current.tx = (x / r.width - 0.5) * 2;
          tilt.current.ty = (y / r.height - 0.5) * 2;
          if ((best?.item.key ?? null) !== hoverKey) setHover(best);
        }}
        onPointerLeave={() => {
          tilt.current.tx = 0;
          tilt.current.ty = 0;
          setHover(null);
        }}
        onClick={(e) => {
          const { best } = find(e as unknown as React.PointerEvent<HTMLCanvasElement>);
          if (best) onPick(best.item);
        }}
      />
      <div className="orbit-center" aria-hidden="true">
        <b>{eur0(monthly)}</b>
        <small>{t("orbit.perMonth")}</small>
      </div>
      {hover && (
        <div className="orbit-tip" style={{ left: hover.x, top: hover.y - hover.r - 10 }}>
          <b>{hover.item.name}</b>
          <span>
            {eur(hover.item.amount)} · {intervalName(hover.item.interval)}
          </span>
          <small>{t("orbit.next", { date: dateShort(hover.item.next_date) })}</small>
        </div>
      )}
    </div>
  );
}
