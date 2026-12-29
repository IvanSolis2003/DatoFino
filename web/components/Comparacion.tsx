import Link from "next/link";

import { Aviso } from "@/components/Aviso";
import { cuota, describir, fecha, MERCADOS, porcentaje } from "@/lib/formato";
import type { Comparada } from "@/lib/tipos";

export function Comparacion({ opciones, margenes }: Comparada) {
  const noAutorizadas = new Set(
    opciones.flatMap((o) => o.cuotas.filter((c) => c.autorizada_cl === "no").map((c) => c.casa)),
  );
  return (
    <section className="tarjeta comparacion">
      <h2>Comparación entre casas</h2>
      {opciones.map((o) => (
        <div key={`${o.mercado}-${o.linea}-${o.resultado}`}>
          <h3>{describir({ mercado: o.mercado, pronostico: o.resultado, linea: o.linea })}</h3>
          <dl className="datos">
            {o.cuotas.map((c) => (
              <div key={c.casa} style={{ display: "contents" }}>
                <dt>
                  {c.casa} <span className="suave">{fecha(c.creado_en)}</span>
                </dt>
                <dd>{cuota(c.cuota)}</dd>
              </div>
            ))}
            {o.cuota_justa !== null && (
              <>
                <dt>Justa según el mercado</dt>
                <dd>{cuota(o.cuota_justa)}</dd>
              </>
            )}
          </dl>
        </div>
      ))}
      {margenes.length > 0 && (
        <>
          <h3>Margen de cada casa</h3>
          <dl className="datos">
            {margenes.map((m) => (
              <div key={`${m.casa}-${m.mercado}-${m.linea}`} style={{ display: "contents" }}>
                <dt>
                  {m.casa} · {MERCADOS[m.mercado] ?? m.mercado} {m.linea?.toLocaleString("es-CL")}
                </dt>
                <dd>
                  {porcentaje(m.margen)}
                  {m.dudoso && " (dudoso)"}
                </dd>
              </div>
            ))}
          </dl>
        </>
      )}
      <p className="suave">
        {opciones.length > 0 ? (
          "Tus cuotas confirmadas, la última de cada casa, de mayor a menor."
        ) : (
          <>
            Para comparar, arma y confirma una <Link href="/cartillas/nueva">cartilla</Link> de este partido en cada
            casa.
          </>
        )}
      </p>
      {noAutorizadas.size > 0 && (
        <Aviso tipo="alerta" texto={`No autorizadas en Chile: ${[...noAutorizadas].join(", ")}`} />
      )}
    </section>
  );
}
