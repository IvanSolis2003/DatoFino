"use client";

import { useParams } from "next/navigation";

import { Aviso } from "@/components/Aviso";
import { describir, fecha, porcentaje } from "@/lib/formato";
import type { Partido } from "@/lib/tipos";
import { useCarga } from "@/lib/useCarga";

type Ficha = {
  partido: Partido;
  mensaje: string | null;
  probabilidades: {
    mercado: string;
    linea: number | null;
    resultado: string;
    probabilidad: number;
    version_modelo: string;
    creado_en: string;
  }[];
};

export default function FichaPartido() {
  const { id } = useParams<{ id: string }>();
  const { datos, error } = useCarga<Ficha>(`matches/${id}/analyze`, "POST");

  if (!datos) return <Aviso tipo={error ? "error" : "info"} texto={error ?? "Cargando…"} />;

  const { partido, probabilidades, mensaje } = datos;
  return (
    <>
      <h1>
        {partido.local} – {partido.visita}
      </h1>
      <p className="suave">
        {fecha(partido.fecha)}
        {partido.competicion && ` · ${partido.pais}: ${partido.competicion}`}
      </p>
      {!partido.validada && <Aviso tipo="alerta" texto="Competición sin validar" />}
      <Aviso tipo="info" texto={mensaje} />
      {probabilidades.length > 0 && (
        <section className="tarjeta">
          <h2>Probabilidades</h2>
          <dl className="datos">
            {probabilidades.map((p) => (
              <div key={`${p.mercado}-${p.linea}-${p.resultado}`} style={{ display: "contents" }}>
                <dt>{describir({ mercado: p.mercado, pronostico: p.resultado, linea: p.linea })}</dt>
                <dd>{porcentaje(p.probabilidad)}</dd>
              </div>
            ))}
          </dl>
          <p className="suave">
            Modelo {probabilidades[0].version_modelo}, calculado el {fecha(probabilidades[0].creado_en)}.
          </p>
        </section>
      )}
      <p className="suave">La ficha de factores (forma, lesiones, clima) todavía no está disponible.</p>
    </>
  );
}
