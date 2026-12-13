import { useId, useState } from "react";
import { methodLabel, seriesOf } from "../../methods";
import { Swatch } from "./AurocChart";

// ③ Courbes ROC sur le test (points écrits par l'évaluateur dans curves.json), diagonale du hasard, et point de
// fonctionnement réel de la plateforme : seuil fixé sur Val-OK, FPR et rappel obtenus sur le test (metrics.json).
// Le survol ne fait que lire les courbes : il ne propose aucun seuil (un seuil choisi sur le test est interdit).

const W = 560;
const H = 500;
const M = { l: 58, r: 18, t: 14, b: 50 };
const PW = W - M.l - M.r;
const PH = H - M.t - M.b;
const pct = (x, d = 1) => `${(100 * x).toLocaleString("fr-FR", { maximumFractionDigits: d })} %`;

// Rappel lu sur la courbe à un FPR donné (interpolation linéaire entre les points de la courbe ROC).
function tprAt(fpr, tpr, x) {
  let i = 0;
  while (i + 1 < fpr.length && fpr[i + 1] <= x) i += 1;
  if (i + 1 >= fpr.length || fpr[i + 1] === fpr[i]) return tpr[i];
  return tpr[i] + ((tpr[i + 1] - tpr[i]) * (x - fpr[i])) / (fpr[i + 1] - fpr[i]);
}

export default function RocChart({ series }) {
  // series : [{ method, roc: {fpr, tpr}, op: {fpr, tpr, threshold} | null }]
  const [zoom, setZoom] = useState(false);
  const [hover, setHover] = useState(null);
  const clip = useId();
  const xmax = zoom ? 0.2 : 1;
  const sx = (v) => M.l + (Math.min(v, xmax) / xmax) * PW;
  const sy = (v) => M.t + (1 - v) * PH;
  const xticks = zoom ? [0, 0.05, 0.1, 0.15, 0.2] : [0, 0.2, 0.4, 0.6, 0.8, 1];
  const yticks = [0, 0.2, 0.4, 0.6, 0.8, 1];

  function onMove(e) {
    const box = e.currentTarget.getBoundingClientRect();
    const x = ((e.clientX - box.left) / box.width) * W;
    if (x < M.l || x > M.l + PW) return setHover(null);
    setHover(((x - M.l) / PW) * xmax);
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <ul className="m-0 flex list-none flex-wrap gap-x-5 gap-y-1 p-0 text-sm" aria-label="Légende">
          {series.map((s) => (
            <li key={s.method} className="flex items-center gap-2"><Swatch {...seriesOf(s.method)} />{methodLabel(s.method)}</li>
          ))}
          <li className="flex items-center gap-2 text-muted"><Swatch color="var(--graph)" dash="3 3" />hasard</li>
        </ul>
        <div role="group" aria-label="Étendue de l'axe des fausses alarmes" className="flex rounded-lg border border-line p-0.5 text-xs">
          {[[false, "Courbe entière"], [true, "Zone utile : FPR 0–20 %"]].map(([z, label]) => (
            <button key={label} type="button" aria-pressed={zoom === z} onClick={() => { setZoom(z); setHover(null); }}
                    className={`min-h-8 cursor-pointer rounded-md px-3 font-semibold ${zoom === z ? "bg-accent-soft text-accent" : "text-muted hover:text-ink"}`}>
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="relative w-full max-w-[640px]">
        <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full touch-none select-none" role="img"
             aria-label={`Courbes ROC sur le test${zoom ? ", zone de 0 à 20 % de fausses alarmes" : ""}`}
             onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
          <defs>
            <clipPath id={clip}><rect x={M.l} y={M.t - 6} width={PW + 6} height={PH + 12} /></clipPath>
          </defs>
          {xticks.map((t) => (
            <g key={`x${t}`}>
              <line x1={sx(t)} x2={sx(t)} y1={M.t} y2={M.t + PH} stroke="var(--line-soft)" />
              <text x={sx(t)} y={M.t + PH + 18} textAnchor="middle" fontSize="12" fill="var(--muted)">{pct(t, 0)}</text>
            </g>
          ))}
          {yticks.map((t) => (
            <g key={`y${t}`}>
              <line x1={M.l} x2={M.l + PW} y1={sy(t)} y2={sy(t)} stroke="var(--line-soft)" />
              <text x={M.l - 8} y={sy(t) + 4} textAnchor="end" fontSize="12" fill="var(--muted)">{pct(t, 0)}</text>
            </g>
          ))}
          <rect x={M.l} y={M.t} width={PW} height={PH} fill="none" stroke="var(--line)" />
          <text x={M.l + PW / 2} y={H - 8} textAnchor="middle" fontSize="13" fill="var(--ink)">
            Fausses alarmes (FPR) sur le test
          </text>
          <text transform={`translate(15 ${M.t + PH / 2}) rotate(-90)`} textAnchor="middle" fontSize="13" fill="var(--ink)">
            Défauts détectés (rappel)
          </text>

          <g clipPath={`url(#${clip})`}>
            <line x1={sx(0)} y1={sy(0)} x2={sx(xmax)} y2={sy(xmax)} stroke="var(--graph)" strokeDasharray="3 3" />
            {series.map((s) => {
              const st = seriesOf(s.method);
              const pts = [];
              for (let i = 0; i < s.roc.fpr.length; i += 1) {
                pts.push(`${sx(s.roc.fpr[i]).toFixed(1)},${sy(s.roc.tpr[i]).toFixed(1)}`);
                if (s.roc.fpr[i] > xmax) break; // le reste est hors du cadre
              }
              return <polyline key={s.method} points={pts.join(" ")} fill="none" stroke={st.color} strokeWidth="2"
                               strokeDasharray={st.dash ?? undefined} strokeLinejoin="round" />;
            })}
            {series.map((s) => s.op && s.op.fpr <= xmax && (
              <circle key={`op${s.method}`} cx={sx(s.op.fpr)} cy={sy(s.op.tpr)} r="6.5"
                      fill={seriesOf(s.method).color} stroke="var(--surface)" strokeWidth="2.5" />
            ))}
          </g>

          {hover != null && (
            <g pointerEvents="none">
              <line x1={sx(hover)} x2={sx(hover)} y1={M.t} y2={M.t + PH} stroke="var(--muted)" strokeWidth="1" />
              {series.map((s) => (
                <circle key={`h${s.method}`} cx={sx(hover)} cy={sy(tprAt(s.roc.fpr, s.roc.tpr, hover))} r="3.5"
                        fill="var(--surface)" stroke={seriesOf(s.method).color} strokeWidth="2" />
              ))}
            </g>
          )}
        </svg>

        {hover != null && (
          <div role="status"
               className="pointer-events-none absolute top-3 rounded-lg border border-line bg-surface px-3 py-2 text-xs shadow-glow"
               style={hover / xmax < 0.55 ? { left: `${((sx(hover) + 14) / W) * 100}%` } : { right: `${((W - sx(hover) + 14) / W) * 100}%` }}>
            <div className="mb-1 font-semibold">FPR {pct(hover)} <span className="font-normal text-muted">(lecture de la courbe)</span></div>
            {series.map((s) => (
              <div key={s.method} className="flex items-center gap-2 whitespace-nowrap">
                <Swatch {...seriesOf(s.method)} />
                <span className="flex-1">{methodLabel(s.method)}</span>
                <span className="font-mono tabular-nums">{pct(tprAt(s.roc.fpr, s.roc.tpr, hover))}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

// Vue tableau du bloc ③ : les points de fonctionnement réels (seuil fixé sur Val-OK), rien de choisi sur le test.
export function OperatingPoints({ series, mainFpr }) {
  return (
    <div className="flex flex-col gap-2">
      <h3 className="m-0 text-sm font-semibold">Points de fonctionnement de la plateforme</h3>
      <p className="m-0 text-xs leading-relaxed text-muted">
        Gros points sur les courbes : seuil fixé sur Val-OK pour viser {pct(mainFpr, 0)} de fausses alarmes, puis appliqué
        tel quel au test.
      </p>
      <table className="w-full border-collapse text-left text-sm">
        <thead>
          <tr className="border-b border-line text-xs uppercase tracking-wider text-muted">
            <th scope="col" className="py-1.5 pr-2 font-semibold">Méthode</th>
            <th scope="col" className="py-1.5 pr-2 font-semibold">FPR test</th>
            <th scope="col" className="py-1.5 font-semibold">Rappel</th>
          </tr>
        </thead>
        <tbody>
          {series.map((s) => (
            <tr key={s.method} className="border-b border-line-soft last:border-0">
              <td className="py-2 pr-2"><span className="flex items-center gap-2"><Swatch {...seriesOf(s.method)} />{methodLabel(s.method)}</span></td>
              <td className="py-2 pr-2 font-mono tabular-nums">{s.op ? pct(s.op.fpr) : "—"}</td>
              <td className="py-2 font-mono tabular-nums">{s.op ? pct(s.op.tpr) : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="m-0 text-xs leading-relaxed text-muted">
        Un point à droite de la zone visée signifie plus de fausses alarmes sur le test que sur Val-OK : c'est l'écart
        entre les pièces saines de validation et celles du test.
      </p>
    </div>
  );
}
