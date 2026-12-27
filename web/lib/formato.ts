import type { Seleccion } from "@/lib/tipos";

const numeros = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 0 });
const cuotas = new Intl.NumberFormat("es-CL", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const porcentajes = new Intl.NumberFormat("es-CL", { style: "percent", maximumFractionDigits: 1 });
const fechas = new Intl.DateTimeFormat("es-CL", { dateStyle: "medium", timeStyle: "short" });

export const MERCADOS: Record<string, string> = {
  ganador: "Ganador",
  total_goles: "Total de goles",
  ambos_marcan: "Ambos marcan",
  handicap: "Hándicap",
};

export const PRONOSTICOS: Record<string, string[]> = {
  ganador: ["local", "empate", "visita"],
  total_goles: ["mas", "menos"],
  ambos_marcan: ["si", "no"],
  handicap: ["local", "empate", "visita"],
};

export const ETIQUETAS: Record<string, string> = {
  local: "Local",
  empate: "Empate",
  visita: "Visita",
  mas: "Más de",
  menos: "Menos de",
  si: "Sí",
  no: "No",
};

export const dinero = (valor: number, moneda = "") => `${numeros.format(valor)} ${moneda}`.trim();
export const cuota = (valor: number | null) => (valor === null ? "Sin dato" : cuotas.format(valor));
export const porcentaje = (valor: number | null) => (valor === null ? "Sin dato" : porcentajes.format(valor));
export const fecha = (valor: string) => fechas.format(new Date(valor));
export const aNumero = (texto: string) => Number(texto.replace(",", "."));

export function describir(s: Pick<Seleccion, "mercado" | "pronostico" | "linea">) {
  const mercado = MERCADOS[s.mercado] ?? s.mercado;
  const linea = s.linea === null ? "" : ` ${String(s.linea).replace(".", ",")}`;
  return `${mercado}: ${ETIQUETAS[s.pronostico] ?? s.pronostico}${linea}`;
}

export function encuentro(s: Pick<Seleccion, "local" | "visita">) {
  return s.local && s.visita ? `${s.local} – ${s.visita}` : "Partido sin asignar";
}
