// Toutes les requêtes vers l'API passent par ce fichier.
async function request(path, options) {
  const res = await fetch(`/api${path}`, options);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const err = new Error(body.detail || `Erreur ${res.status}`);
    err.status = res.status; // permet de distinguer un fichier refusé (400) d'une panne (500)
    throw err;
  }
  return res.json();
}

export const getHealth = () => request("/health");
export const getMethods = () => request("/methods");
export const getResults = () => request("/results");
export const getSystem = () => request("/system");

export function inspectImage(file) {
  const form = new FormData();
  form.append("file", file);
  return request("/inspect", { method: "POST", body: form });
}
