"use client";

import { FormEvent, useState } from "react";

import { Aviso } from "@/components/Aviso";
import { NuevoPartido } from "@/components/NuevoPartido";
import { ETIQUETAS, MERCADOS, PRONOSTICOS, aNumero, fecha } from "@/lib/formato";
import type { Formato, Leida, Partido, Seleccion } from "@/lib/tipos";
import { useCarga } from "@/lib/useCarga";

type Fila = {
  clave: number;
  match_id: string;
  mercado: string;
  pronostico: string;
  linea: string;
  cuota: string;
  elegida: boolean;
  confianza: number | null;
  texto?: string;
  local_leido?: string;
  visita_leida?: string;
  avisos?: string[];
};

export type SeleccionEnviada = {
  match_id: number | null;
  mercado: string;
  pronostico: string;
  linea: number | null;
  cuota: string | null;
  elegida: boolean;
  confianza_lectura: number | null;
  local_leido: string | null;
  visita_leida: string | null;
};

const CON_LINEA = ["total_goles", "handicap"];
const EJEMPLOS: Record<Formato, string> = { decimal: "1,85", americana: "-120", fraccionaria: "17/20" };

const vacia = (clave: number, match_id = ""): Fila => ({
  clave,
  match_id,
  mercado: "ganador",
  pronostico: "local",
  linea: "",
  cuota: "",
  elegida: true,
  confianza: null,
});

const desde = (s: Seleccion | Leida, clave: number): Fila => ({
  clave,
  match_id: s.match_id ? String(s.match_id) : "",
  mercado: s.mercado,
  pronostico: s.pronostico,
  linea: s.linea === null ? "" : String(s.linea),
  cuota: s.cuota === null ? "" : String(s.cuota),
  elegida: s.elegida,
  confianza: s.confianza_lectura ?? null,
  texto: "texto" in s ? s.texto : undefined,
  local_leido: "local_leido" in s ? s.local_leido : undefined,
  visita_leida: "visita_leida" in s ? s.visita_leida : undefined,
  avisos: "avisos" in s ? s.avisos : undefined,
});

type Propiedades = {
  formato: Formato | null;
  iniciales?: (Seleccion | Leida)[];
  accion: string;
  ocupado: boolean;
  alEnviar: (selecciones: SeleccionEnviada[]) => void;
};

export function FormularioSelecciones({ formato, iniciales, accion, ocupado, alEnviar }: Propiedades) {
  const { datos: partidos, recargar } = useCarga<Partido[]>("matches?limite=500");
  const [filas, setFilas] = useState<Fila[]>(() => iniciales?.map(desde) ?? [vacia(0)]);

  const grupos = new Map<string, Partido[]>();
  for (const p of partidos ?? []) {
    const nombre = p.competicion ? `${p.pais}: ${p.competicion}` : "Sin competición";
    grupos.set(nombre, [...(grupos.get(nombre) ?? []), p]);
  }

  const siguiente = () => Math.max(0, ...filas.map((f) => f.clave)) + 1;
  const cambiar = (clave: number, cambios: Partial<Fila>) =>
    setFilas((actuales) => actuales.map((f) => (f.clave === clave ? { ...f, ...cambios } : f)));

  function partidoCreado(partido: Partido) {
    recargar();
    setFilas((actuales) => {
      const libre = actuales.find((f) => !f.match_id);
      if (!libre) return [...actuales, vacia(siguiente(), String(partido.id))];
      return actuales.map((f) => (f === libre ? { ...f, match_id: String(partido.id) } : f));
    });
  }

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    alEnviar(
      filas.map((f) => ({
        match_id: f.match_id ? Number(f.match_id) : null,
        mercado: f.mercado.trim(),
        pronostico: f.pronostico.trim(),
        linea: CON_LINEA.includes(f.mercado) ? aNumero(f.linea) : null,
        cuota: f.cuota.trim() || null,
        elegida: f.elegida,
        confianza_lectura: f.confianza,
        local_leido: f.local_leido ?? null,
        visita_leida: f.visita_leida ?? null,
      })),
    );
  }

  return (
    <>
      <NuevoPartido alCrear={partidoCreado} />
      <form onSubmit={enviar}>
        {filas.map((fila, indice) => {
          const opciones = PRONOSTICOS[fila.mercado];
          return (
            <fieldset key={fila.clave} className="tarjeta">
              <legend>Selección {indice + 1}</legend>
              {fila.texto && <p className="suave">Leído: {fila.texto}</p>}
              {fila.avisos?.map((aviso) => (
                <Aviso key={aviso} tipo="alerta" texto={aviso} />
              ))}
              <label>
                Partido
                <select value={fila.match_id} onChange={(e) => cambiar(fila.clave, { match_id: e.target.value })}>
                  <option value="">Sin asignar</option>
                  {[...grupos].map(([nombre, delGrupo]) => (
                    <optgroup key={nombre} label={nombre}>
                      {delGrupo.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.local} – {p.visita} ({fecha(p.fecha)})
                        </option>
                      ))}
                    </optgroup>
                  ))}
                </select>
              </label>
              <label>
                Mercado
                <select
                  value={opciones ? fila.mercado : "otro"}
                  onChange={(e) => {
                    const mercado = e.target.value === "otro" ? "" : e.target.value;
                    cambiar(fila.clave, { mercado, pronostico: PRONOSTICOS[mercado]?.[0] ?? "" });
                  }}
                >
                  {Object.entries(MERCADOS).map(([valor, texto]) => (
                    <option key={valor} value={valor}>
                      {texto}
                    </option>
                  ))}
                  <option value="otro">Otro (sin modelo)</option>
                </select>
              </label>
              {!opciones && (
                <label>
                  Nombre del mercado
                  <input required value={fila.mercado} onChange={(e) => cambiar(fila.clave, { mercado: e.target.value })} />
                </label>
              )}
              <label>
                Pronóstico
                {opciones ? (
                  <select
                    required
                    value={fila.pronostico}
                    onChange={(e) => cambiar(fila.clave, { pronostico: e.target.value })}
                  >
                    {!fila.pronostico && <option value="">Elige…</option>}
                    {opciones.map((o) => (
                      <option key={o} value={o}>
                        {ETIQUETAS[o]}
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    required
                    value={fila.pronostico}
                    onChange={(e) => cambiar(fila.clave, { pronostico: e.target.value })}
                  />
                )}
              </label>
              {CON_LINEA.includes(fila.mercado) && (
                <label>
                  Línea
                  <input
                    required
                    inputMode="text"
                    pattern="-?[0-9]+([.,][0-9]+)?"
                    placeholder="2,5"
                    value={fila.linea}
                    onChange={(e) => cambiar(fila.clave, { linea: e.target.value })}
                  />
                </label>
              )}
              <label>
                {formato ? `Cuota (${formato})` : "Cuota (opcional, decimal)"}
                <input
                  required={formato !== null}
                  inputMode={formato === null || formato === "decimal" ? "decimal" : "text"}
                  placeholder={EJEMPLOS[formato ?? "decimal"]}
                  value={fila.cuota}
                  onChange={(e) => cambiar(fila.clave, { cuota: e.target.value })}
                />
              </label>
              <label className="casilla">
                <input
                  type="checkbox"
                  checked={fila.elegida}
                  onChange={(e) => cambiar(fila.clave, { elegida: e.target.checked })}
                />
                Va en mi combinada
              </label>
              {filas.length > 1 && (
                <button type="button" className="secundario" onClick={() => setFilas(filas.filter((f) => f !== fila))}>
                  Quitar
                </button>
              )}
            </fieldset>
          );
        })}
        <div className="acciones">
          <button type="button" className="secundario" onClick={() => setFilas([...filas, vacia(siguiente())])}>
            Otra selección
          </button>
          <button type="submit" disabled={ocupado}>
            {accion}
          </button>
        </div>
      </form>
    </>
  );
}
