import { useState } from "react";
import { Swatch } from "./AurocChart";

// ⑤ Distribution des scores d'une méthode (histogrammes de curves.json, mêmes intervalles pour les trois séries).
// Hauteur = part de la série dans l'intervalle (les effectifs diffèrent). Couleur = VRAIE classe de la pièce ;
// la décision se lit à la position par rapport au seuil, jamais à la couleur.

const W = 760;
const H = 330;
const M = { l: 52, r: 16, t: 34, b: 46 };
const PW = W - M.l - M.r;
const PH = H - M.t - M.b;
const pct = (x, d = 1) => `${(100 * x).toLocaleString("fr-FR", { maximumFractionDigits: d })} %`;
const num = (x) => x.toLocaleString("fr-FR", { maximumFractionDigits: x >= 100 ? 0 : 1 });

export const SERIES = [
  { k: "val_ok", label: "Val-OK (référence du seuil)", color: "var(--muted)", fill: "none", dash: "4 3" },
  { k: "test_ok", label: "Test : pièces saines", color: "var(--ok)", fill: "var(--ok)" },
  { k: "test_def", label: "Test : pièces défectueuses", color: "var(--defect)", fill: "var(--defect)" },
];

function ticksFor(lo, hi, log) {
  if (log) {
    const out = [];
    for (let e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e += 1) {
      for (const m of [1, 2, 5]) {
        const v = m * 10 ** e;
        if (v >= lo && v <= hi) out.push(v);
      }
    }
    return out;
  }
  const step = 10 ** Math.floor(Math.log10((hi - lo) / 4));
  const nice = [1, 2, 5, 10].map((m) => m * step).find((s) => (hi - lo) / s <= 6);
  const out = [];
  for (let v = Math.ceil(lo / nice) * nice; v <= hi; v += nice) out.push(+v.toFixed(10));
  return out;
}

export default function ScoreHistogram({ hist, threshold, thresholdLabel }) {
  const [hover, setHover] = useState(null);
  const { edges } = hist;
  const log = hist.scale === "log";
  const f = log ? Math.log10 : (v) => v;
  const lo = edges[0];
  const hi = edges[edges.length - 1];
  const sx = (v) => M.l + ((f(Math.min(hi, Math.max(lo, v))) - f(lo)) / (f(hi) - f(lo))) * PW;
  const dens = Object.fromEntries(SERIES.map((s) => {
    const n = hist[s.k].reduce((a, b) => a + b, 0) || 1;
    return [s.k, hist[s.k].map((c) => c / n)];
  }));
  const ymax = Math.max(...SERIES.flatMap((s) => dens[s.k])) * 1.08 || 1;
  const sy = (v) => M.t + (1 - v / ymax) * PH;
  const yticks = ticksFor(0, ymax, false).filter((t) => t > 0);
  const tx = sx(threshold);
  const inRange = threshold >= lo && threshold <= hi;

  function onMove(e) {
    const box = e.currentTarget.getBoundingClientRect();
    const x = ((e.clientX - box.left) / box.width) * W;
    if (x < M.l || x > M.l + PW) return setHover(null);
    let i = 0;
    while (i < edges.length - 2 && sx(edges[i + 1]) < x) i += 1;
    setHover(i);
  }

  const step = (k) => {
    let d = `M${sx(edges[0])},${sy(0)}`;
    dens[k].forEach((v, i) => { d += ` L${sx(edges[i])},${sy(v)} L${sx(edges[i + 1])},${sy(v)}`; });
    return `${d} L${sx(edges[edges.length - 1])},${sy(0)}`;
  };

  return (
    <div className="flex flex-col gap-2">
      <ul className="m-0 flex list-none flex-wrap gap-x-5 gap-y-1 p-0 text-sm" aria-label="Légende (couleur = vraie classe)">
        {SERIES.map((s) => <li key={s.k} className="flex items-center gap-2"><Swatch color={s.color} dash={s.dash} />{s.label}</li>)}
        <li className="flex items-center gap-2"><Swatch color="var(--ink)" />{thresholdLabel}</li>
      </ul>
      <div className="relative">
        <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full select-none" role="img"
             aria-label={`Distribution des scores, échelle ${log ? "logarithmique" : "linéaire"}`}
             onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
          {yticks.map((t) => (
            <g key={`y${t}`}>
              <line x1={M.l} x2={M.l + PW} y1={sy(t)} y2={sy(t)} stroke="var(--line-soft)" />
              <text x={M.l - 6} y={sy(t) + 4} textAnchor="end" fontSize="11" fill="var(--muted)">{pct(t, 0)}</text>
            </g>
          ))}
          {ticksFor(lo, hi, log).map((t) => (
            <g key={`x${t}`}>
              <line x1={sx(t)} x2={sx(t)} y1={M.t + PH} y2={M.t + PH + 5} stroke="var(--line)" />
              <text x={sx(t)} y={M.t + PH + 18} textAnchor="middle" fontSize="11" fill="var(--muted)">{num(t)}</text>
            </g>
          ))}
          <line x1={M.l} x2={M.l + PW} y1={M.t + PH} y2={M.t + PH} stroke="var(--line)" />
          <text x={M.l + PW / 2} y={H - 6} textAnchor="middle" fontSize="12" fill="var(--ink)">
            Score d'anomalie (plus élevé = plus anormal){log ? " · échelle logarithmique" : ""}
          </text>
          <text transform={`translate(13 ${M.t + PH / 2}) rotate(-90)`} textAnchor="middle" fontSize="12" fill="var(--ink)">
            Part de la série
          </text>

          {hover != null && (
            <rect x={sx(edges[hover])} y={M.t} width={Math.max(1, sx(edges[hover + 1]) - sx(edges[hover]))} height={PH}
                  fill="var(--accent)" opacity="0.1" />
          )}
          {SERIES.slice(1).map((s) => (
            <path key={`f${s.k}`} d={step(s.k)} fill={s.fill} fillOpacity="0.18" stroke="none" />
          ))}
          {SERIES.map((s) => (
            <path key={s.k} d={step(s.k)} fill="none" stroke={s.color} strokeWidth="2" strokeDasharray={s.dash} strokeLinejoin="round" />
          ))}

          {inRange && (
            <g>
              <line x1={tx} x2={tx} y1={M.t - 22} y2={M.t + PH} stroke="var(--ink)" strokeWidth="2" />
              <text x={tx - 8} y={M.t - 10} textAnchor="end" fontSize="12" fill="var(--ink)">← décision : saine</text>
              <text x={tx + 8} y={M.t - 10} fontSize="12" fill="var(--ink)">décision : défectueuse →</text>
            </g>
          )}
        </svg>

        {hover != null && (
          <div role="status"
               className="pointer-events-none absolute top-8 rounded-lg border border-line bg-surface px-3 py-2 text-xs shadow-glow"
               style={sx(edges[hover]) < W * 0.55 ? { left: `${((sx(edges[hover + 1]) + 12) / W) * 100}%` } : { right: `${((W - sx(edges[hover]) + 12) / W) * 100}%` }}>
            <div className="mb-1 font-semibold">Scores de {num(edges[hover])} à {num(edges[hover + 1])}</div>
            {SERIES.map((s) => (
              <div key={s.k} className="flex items-center gap-2 whitespace-nowrap">
                <Swatch color={s.color} dash={s.dash} />
                <span className="flex-1">{s.label}</span>
                <span className="font-mono tabular-nums">{hist[s.k][hover]} · {pct(dens[s.k][hover])}</span>
              </div>
            ))}
          </div>
        )}
      </div>
      {!inRange && <p className="m-0 text-xs text-muted">Le seuil ({num(threshold)}) est hors de l'étendue des scores affichés.</p>}
    </div>
  );
}
