import { methodLabel, seriesOf } from "../../methods";

// ② AUROC observée (point) et intervalle de confiance à 95 % (trait), une ligne par méthode, ordre fixe du tableau ①.
// Axe de 0,5 (hasard) à 1 (parfait). Valeurs écrites sur chaque ligne : la couleur ne fait que repérer la méthode.
const LO = 0.5;
const HI = 1;
const TICKS = [0.5, 0.6, 0.7, 0.8, 0.9, 1];
const X = (v) => `${(100 * (Math.min(HI, Math.max(LO, v)) - LO)) / (HI - LO)}%`;
const fmt = (x) => x.toLocaleString("fr-FR", { minimumFractionDigits: 3, maximumFractionDigits: 3 });
const GRID = "grid grid-cols-[minmax(150px,200px)_minmax(240px,1fr)_minmax(150px,180px)] items-center gap-4";

export default function AurocChart({ rows }) {
  return (
    <div role="table" aria-label="AUROC par méthode, avec intervalle de confiance à 95 %">
      {rows.map((r) => {
        const s = seriesOf(r.method);
        return (
          <div role="row" key={r.method}
               title={`${methodLabel(r.method)} : AUROC ${fmt(r.auroc)}${r.ci ? `, IC 95 % [${fmt(r.ci[0])} ; ${fmt(r.ci[1])}]` : ""}`}
               className={`${GRID} rounded-md py-2.5 hover:bg-surface-2/60`}>
            <span role="cell" className="flex items-center gap-2 text-sm font-semibold">
              <Swatch {...s} />{methodLabel(r.method)}
            </span>
            <span role="cell" className="relative h-7">
              <svg className="absolute inset-0 h-full w-full overflow-visible" aria-hidden="true">
                {TICKS.map((t) => <line key={t} x1={X(t)} x2={X(t)} y1="0" y2="100%" stroke="var(--line-soft)" />)}
                <line x1={X(LO)} x2={X(LO)} y1="0" y2="100%" stroke="var(--graph)" strokeDasharray="3 3" />
                {r.ci && <>
                  <line x1={X(r.ci[0])} x2={X(r.ci[1])} y1="50%" y2="50%" stroke={s.color} strokeWidth="2" strokeLinecap="round" />
                  <line x1={X(r.ci[0])} x2={X(r.ci[0])} y1="28%" y2="72%" stroke={s.color} strokeWidth="2" />
                  <line x1={X(r.ci[1])} x2={X(r.ci[1])} y1="28%" y2="72%" stroke={s.color} strokeWidth="2" />
                </>}
                <circle cx={X(r.auroc)} cy="50%" r="6" fill={s.color} stroke="var(--surface)" strokeWidth="2" />
              </svg>
            </span>
            <span role="cell" className="font-mono text-sm tabular-nums">
              <span className="font-semibold">{fmt(r.auroc)}</span>
              {r.ci && <span className="block text-xs text-muted">[{fmt(r.ci[0])} – {fmt(r.ci[1])}]</span>}
            </span>
          </div>
        );
      })}
      <div className={GRID} aria-hidden="true">
        <span />
        <span className="relative h-5 border-t border-line text-xs text-muted">
          {TICKS.map((t) => (
            <span key={t} className="absolute top-1 -translate-x-1/2 font-mono tabular-nums" style={{ left: X(t) }}>
              {t.toLocaleString("fr-FR", { minimumFractionDigits: 1 })}
            </span>
          ))}
        </span>
        <span />
      </div>
      <div className={GRID} aria-hidden="true">
        <span />
        <span className="flex justify-between text-xs text-muted"><span>hasard</span><span>parfait</span></span>
        <span />
      </div>
    </div>
  );
}

// Petit échantillon de trait (couleur + style) pour la légende et les étiquettes.
export function Swatch({ color, dash }) {
  return (
    <svg width="26" height="10" aria-hidden="true" className="shrink-0">
      <line x1="1" x2="25" y1="5" y2="5" stroke={color} strokeWidth="2.5" strokeDasharray={dash ?? undefined} strokeLinecap="round" />
    </svg>
  );
}
