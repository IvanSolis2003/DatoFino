type Fallo = { detail?: string | { loc: (string | number)[]; msg: string }[] };

function mensajeDe(cuerpo: Fallo | null) {
  if (typeof cuerpo?.detail === "string") return cuerpo.detail;
  if (cuerpo?.detail) return cuerpo.detail.map((e) => `${e.loc.at(-1)}: ${e.msg}`).join(". ");
  return "No se pudo completar la operación";
}

export async function pedir<T>(ruta: string, metodo = "GET", datos?: unknown): Promise<T> {
  const respuesta = await fetch(`/api/${ruta}`, {
    method: metodo,
    headers: datos ? { "Content-Type": "application/json" } : undefined,
    body: datos ? JSON.stringify(datos) : undefined,
    cache: "no-store",
  });
  const cuerpo = await respuesta.json().catch(() => null);
  if (respuesta.status === 401 && ruta !== "sesion") {
    window.location.replace("/ingresar");
    return new Promise<never>(() => {});
  }
  if (!respuesta.ok) throw new Error(mensajeDe(cuerpo));
  return cuerpo as T;
}
