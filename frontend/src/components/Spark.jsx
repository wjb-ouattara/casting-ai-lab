// Petite courbe lumineuse, toujours tracée à partir de vraies valeurs (jamais décorative).
// values : suite de nombres ; marker : position (0–1) d'un repère vertical facultatif.
import { useId } from "react";

export default function Spark({ values, className = "", marker = null, dashed = false, label }) {
  const id = `spark${useId().replace(/:/g, "")}`;
  if (!values || values.length < 2) return null;
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const pts = values.map((v, i) => [(i / (values.length - 1)) * 100, 28 - ((v - lo) / (hi - lo || 1)) * 24]);
  const line = pts.map(([x, y]) => `${x},${y}`).join(" ");
  return (
    <svg viewBox="0 0 100 32" preserveAspectRatio="none" className={className} role={label ? "img" : undefined}
         aria-label={label} aria-hidden={label ? undefined : true}>
      <defs>
        <linearGradient id={id} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stopColor="currentColor" stopOpacity="0.35" />
          <stop offset="1" stopColor="currentColor" stopOpacity="0" />
        </linearGradient>
      </defs>
      {!dashed && <polygon points={`0,32 ${line} 100,32`} fill={`url(#${id})`} />}
      <polyline points={line} fill="none" stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke"
                strokeDasharray={dashed ? "4 4" : undefined} style={{ filter: dashed ? undefined : "drop-shadow(0 0 4px currentColor)" }} />
      {marker != null && (
        <line x1={marker * 100} x2={marker * 100} y1="0" y2="32" stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke" />
      )}
    </svg>
  );
}
