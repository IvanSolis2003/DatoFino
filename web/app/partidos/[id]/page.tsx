"use client";

import { useParams } from "next/navigation";

import { Aviso } from "@/components/Aviso";
import { Comparacion } from "@/components/Comparacion";
import { cuota, describir, fecha, porcentaje } from "@/lib/formato";
import type { Comparada, Partido } from "@/lib/tipos";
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
  referencia: {
    mercado: string;
    linea: number | null;
    resultado: string;
    probabilidad: number;
    cuota_justa: number;
    mejor_cuota: number;
    casas: number;
  }[];
  referencia_capturada_en: string | null;
  comparacion: Comparada;
};

export default function FichaPartido() {
  const { id } = useParams<{ id: string }>();
  const { datos, error } = useCarga<Ficha>(`matches/${id}/analyze`, "POST");

  if (!datos) return <Aviso tipo={error ? "error" : "info"} texto={error ?? "Cargando…"} />;

  const { partido, probabilidades, mensaje, referencia, referencia_capturada_en, comparacion } = datos;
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
      <Aviso tipo="info" texto={mensaje && referencia.length > 0 ? `Sin pronóstico del modelo: ${mensaje.toLowerCase()}.` : mensaje} />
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
      {referencia.length > 0 && referencia_capturada_en && (
        <section className="tarjeta">
          <h2>Referencia del mercado</h2>
          <dl className="datos">
            {referencia.map((r) => (
              <div key={`${r.mercado}-${r.linea}-${r.resultado}`} style={{ display: "contents" }}>
                <dt>{describir({ mercado: r.mercado, pronostico: r.resultado, linea: r.linea })}</dt>
                <dd>
                  {porcentaje(r.probabilidad)}
                  <br />
                  <span className="suave">
                    justa {cuota(r.cuota_justa)} · mejor {cuota(r.mejor_cuota)} · {r.casas} casas
                  </span>
                </dd>
              </div>
            ))}
          </dl>
          <p className="suave">
            Promedio de las casas sin su margen. No es un pronóstico del modelo. Una cuota menor que la justa pierde a
            la larga según el mercado. Tomado el {fecha(referencia_capturada_en)}
          </p>
        </section>
      )}
      <Comparacion {...comparacion} />
      <p className="suave">La ficha de factores (forma, lesiones, clima) todavía no está disponible.</p>
    </>
  );
}
