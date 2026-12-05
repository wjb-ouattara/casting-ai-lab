import { useEffect, useRef, useState } from "react";
import { inspectImage } from "../api/client";
import ResultCard from "./ResultCard";
import { UploadIcon } from "./icons";

// Module A — Inspection : une image, analysée par toutes les méthodes chargées.
export default function InspectionPage({ methods, apiUp }) {
  const [preview, setPreview] = useState(null);
  const [report, setReport] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const previewRef = useRef(null);

  // Libère l'URL locale de l'aperçu quand on quitte la page.
  useEffect(() => () => previewRef.current && URL.revokeObjectURL(previewRef.current), []);

  async function analyse(file) {
    if (!file) return;
    const previous = previewRef.current;
    const url = URL.createObjectURL(file);
    previewRef.current = url;
    setPreview(url);
    setError(null);
    setLoading(true);
    try {
      setReport(await inspectImage(file));
      if (previous) URL.revokeObjectURL(previous);
    } catch (err) {
      setError({ message: err.message, rejected: err.status === 400, filename: file.name });
      if (err.status === 400) {
        // Fichier refusé : on garde l'aperçu et le résultat précédents.
        URL.revokeObjectURL(url);
        previewRef.current = previous;
        setPreview(previous);
      } else {
        setReport(null);
        if (previous) URL.revokeObjectURL(previous);
      }
    } finally {
      setLoading(false);
    }
  }

  function onDrop(e) {
    e.preventDefault();
    setDragOver(false);
    analyse(e.dataTransfer.files?.[0]);
  }

  const byName = Object.fromEntries(methods.map((m) => [m.name, m]));

  return (
    <>
      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
        <h1 className="m-0 text-3xl font-bold">A · Inspection d'une pièce</h1>
        {report && (
          <span className="font-mono text-sm text-muted">
            fichier : {report.filename} · {report.width} × {report.height}
          </span>
        )}
      </div>

      <div className="flex flex-wrap items-start gap-5">
        <section aria-label="Image analysée" className="flex min-w-0 flex-[1_1_340px] flex-col gap-3">
          <div className="flex flex-col gap-3 rounded-md border border-line bg-surface p-3.5">
            <div className="flex aspect-square w-full items-center justify-center overflow-hidden rounded bg-[#2a2e33]">
              {preview ? (
                <img src={preview} alt="Pièce analysée" className="h-full w-full object-contain" />
              ) : (
                <span className="px-6 text-center font-mono text-sm text-app">Aucune image sélectionnée</span>
              )}
            </div>
            <span className="text-[13px] leading-snug text-muted">
              Cartes d'anomalie : pas encore renvoyées par l'API. Elles seront affichées comme{" "}
              <strong className="text-ink">qualitatives</strong> (le dataset n'a pas de masques).
            </span>
          </div>

          <label
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={onDrop}
            className={
              "flex min-h-24 cursor-pointer flex-col items-center justify-center gap-1.5 rounded-md border-2 border-dashed p-4 text-center focus-within:outline-2 focus-within:outline-accent " +
              (dragOver ? "border-accent bg-accent-soft" : "border-muted bg-surface hover:border-accent")
            }
          >
            <span className="inline-flex items-center gap-2 text-[15px] font-semibold">
              <UploadIcon />
              Déposer une image ou cliquer pour choisir
            </span>
            <span className="text-[13px] text-muted">PNG ou JPEG, une image à la fois</span>
            <input
              type="file"
              accept="image/*"
              className="sr-only"
              disabled={loading}
              onChange={(e) => {
                analyse(e.target.files?.[0]);
                e.target.value = ""; // permet de renvoyer le même fichier
              }}
            />
          </label>

          {error?.rejected && (
            <div role="alert" className="flex flex-col gap-1 rounded-md border-2 border-dashed border-fault bg-fault-soft p-4 text-fault-ink">
              <span className="text-[15px] font-semibold">Fichier refusé</span>
              <span className="text-[13px] leading-snug">
                « {error.filename} » : {error.message} L'aperçu et le résultat précédents sont conservés.
              </span>
            </div>
          )}
        </section>

        <section aria-label="Résultats par méthode" aria-busy={loading} className="flex min-w-0 flex-[2_1_520px] flex-col gap-3.5">
          {error && !error.rejected && (
            <div role="alert" className="rounded-md border border-fault bg-fault-soft p-4 text-sm leading-snug text-fault-ink">
              <strong>L'analyse a échoué.</strong> {error.message}
              {apiUp === false ? " L'API est injoignable." : " Détail technique dans le journal de l'API."}
            </div>
          )}

          {loading && <LoadingCards methods={methods} />}

          {!loading && report && report.results.length > 0 && (
            <>
              <Synthesis results={report.results} />
              {report.results.map((r) => (
                <ResultCard key={r.method} result={r} method={byName[r.method]} />
              ))}
            </>
          )}

          {!loading && ((report && report.results.length === 0) || (!report && !error && methods.length === 0)) && (
            <NoMethods imageReceived={Boolean(report)} />
          )}

          {!loading && !report && !error && methods.length > 0 && <Ready methods={methods} />}
        </section>
      </div>
    </>
  );
}

function Synthesis({ results }) {
  const calibrated = results.filter((r) => r.decision === "defective" || r.decision === "ok");
  const defective = calibrated.filter((r) => r.decision === "defective").length;
  const failed = results.filter((r) => r.decision === "error").length;
  const uncalibrated = results.length - calibrated.length - failed;
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-5 gap-y-2 rounded-md border border-line bg-surface px-4.5 py-3.5">
      <div className="flex flex-col gap-0.5">
        <span className="font-mono text-[11px] tracking-widest text-muted">SYNTHÈSE</span>
        <span className="text-[17px] font-semibold">
          {calibrated.length === 0
            ? "Aucune méthode n'a de seuil calibré"
            : `${defective} méthode${defective > 1 ? "s" : ""} sur ${calibrated.length} calibrée${
                calibrated.length > 1 ? "s" : ""
              } juge${defective > 1 ? "nt" : ""} la pièce défectueuse`}
          {uncalibrated > 0 && calibrated.length > 0 && (
            <span className="font-normal text-muted"> · {uncalibrated} sans seuil</span>
          )}
          {failed > 0 && <span className="font-normal text-fault"> · {failed} en erreur</span>}
        </span>
      </div>
      <span className="max-w-sm text-[13px] leading-snug text-muted">
        Pas de décision agrégée : la règle de vote n'est pas encore décidée. Chaque méthode est affichée séparément.
      </span>
    </div>
  );
}

function LoadingCards({ methods }) {
  const n = Math.max(methods.length, 1);
  return Array.from({ length: n }, (_, i) => (
    <div key={i} className="flex flex-col gap-3 rounded-md border border-line bg-surface p-4">
      <div className="flex items-center justify-between gap-3">
        <span className="text-[15px] font-semibold">{methods[i]?.display_name ?? "Analyse"}</span>
        <span className="font-mono text-xs text-accent">calcul en cours…</span>
      </div>
      <div
        aria-hidden="true"
        className="h-14 animate-pulse rounded bg-[repeating-linear-gradient(90deg,#d5d9de_0px,#d5d9de_14px,#e3e6e9_14px,#e3e6e9_28px)]"
      />
      <span className="text-[13px] text-muted">Aucun chiffre provisoire n'est affiché pendant le calcul.</span>
    </div>
  ));
}

function NoMethods({ imageReceived }) {
  return (
    <div className="flex flex-col gap-3 rounded-md border border-line bg-surface p-5">
      <span className="font-mono text-[11px] tracking-widest text-muted">AUCUNE MÉTHODE CHARGÉE</span>
      <span className="text-lg font-semibold">Aucune méthode n'est chargée côté API</span>
      <span className="text-sm leading-relaxed text-muted">
        {imageReceived ? "L'image a bien été reçue, mais aucun modèle n'est disponible pour l'analyser. " : ""}
        Une méthode apparaît dès que son dossier est déposé dans <code className="font-mono">artifacts/</code> avec un{" "}
        <code className="font-mono">method.json</code>, puis l'API redémarrée.
      </span>
      <pre className="m-0 rounded border border-line-soft bg-white px-3 py-2.5 font-mono text-xs leading-relaxed">
{`artifacts/
  cutpaste-3way/
    method.json   ← classe + seuil
    weights.pt`}
      </pre>
    </div>
  );
}

function Ready({ methods }) {
  return (
    <div className="flex flex-col gap-3 rounded-md border border-line bg-surface p-5">
      <span className="font-mono text-[11px] tracking-widest text-muted">PRÊT</span>
      <span className="text-lg font-semibold">Choisissez une image pour l'analyser</span>
      <ul className="m-0 flex list-none flex-col gap-2 p-0">
        {methods.map((m) => (
          <li key={m.name} className="flex flex-wrap items-center justify-between gap-2 border-t border-line-soft pt-2 text-sm">
            <span className="font-semibold">{m.display_name}</span>
            <span className="font-mono text-xs text-muted">
              {m.threshold == null ? "seuil non calibré" : `seuil ${m.threshold}`}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
