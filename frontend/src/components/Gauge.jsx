// Réglette de décision : le score se lit toujours contre son seuil et la distribution des pièces saines
// de validation (Val-OK), jamais comme un pourcentage. Les scores n'ont ni borne ni échelle commune entre méthodes.

// Échelle commune au score, au seuil et (si fournie) à la distribution Val-OK. Renvoie v -> position en %.
export function makeScale(score, threshold, hist) {
  const values = [score, ...(threshold == null ? [] : [threshold])];
  if (hist) {
    values.push(hist.bin_edges[0], hist.bin_edges[hist.bin_edges.length - 1]);
    const lo = Math.min(...values);
    const hi = Math.max(...values);
    const pad = (hi - lo || 1) * 0.06;
    return (v) => ((v - (lo - pad)) / (hi - lo + 2 * pad)) * 100;
  }
  const lo = Math.min(0, ...values);
  const end = Math.max(...values) + (Math.max(...values) - lo || 1) * 0.25;
  return (v) => ((v - lo) / (end - lo)) * 100;
}

export const MARK = { defective: "bg-defect", ok: "bg-ok", no_threshold: "bg-ink", error: "bg-fault" };

export default function Gauge({ score, threshold, decision, hist, size = "lg" }) {
  const scale = makeScale(score, threshold, hist);
  const s = scale(score);
  const t = threshold == null ? null : scale(threshold);
  const maxCount = hist ? Math.max(...hist.counts, 1) : 1;
  const mark = MARK[decision] ?? "bg-fault";
  const small = size === "sm";
  return (
    <div
      aria-hidden="true"
      className={`relative border-b border-ink/70 ${small ? "h-10" : hist ? "h-20" : "h-14"}`}
    >
      {hist &&
        hist.counts.map((c, i) => {
          const left = scale(hist.bin_edges[i]);
          const width = scale(hist.bin_edges[i + 1]) - left;
          return (
            <div
              key={i}
              className="absolute bottom-0 bg-graph"
              style={{ left: `${left}%`, width: `calc(${width}% - 1px)`, height: `${(c / maxCount) * 78}%` }}
            />
          );
        })}
      {t != null && (
        <>
          <div className="absolute inset-y-0 right-0 bg-defect-soft/70" style={{ left: `${t}%` }} />
          <div className="absolute -bottom-1 top-0 border-l-2 border-dashed border-ink" style={{ left: `${t}%` }} />
          {!small && (
            <span className="absolute top-0 translate-x-1.5 whitespace-nowrap font-mono text-[11px]" style={{ left: `${t}%` }}>
              seuil
            </span>
          )}
        </>
      )}
      <div className={`absolute -bottom-1.5 top-1 w-[3px] -translate-x-1/2 rounded ${mark}`} style={{ left: `${s}%` }} />
      <div
        className={`absolute -translate-x-1/2 rounded-full border-2 border-surface-2 ${mark} ${small ? "bottom-3 h-2.5 w-2.5" : "bottom-5 h-3 w-3"}`}
        style={{ left: `${s}%` }}
      />
    </div>
  );
}
