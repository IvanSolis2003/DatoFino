"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { Aviso } from "@/components/Aviso";
import { pedir } from "@/lib/api";
import { aNumero, cuota, describir, dinero, encuentro, porcentaje } from "@/lib/formato";
import type { Cartilla, Casa, Combinada, Recomendacion, Seleccion } from "@/lib/tipos";
import { useAccion } from "@/lib/useAccion";
import { useCarga } from "@/lib/useCarga";

type Propiedades = {
  titulo: string;
  combinada: Combinada;
  selecciones: Seleccion[];
  moneda: string;
  ocupado: boolean;
  alRegistrar: () => void;
};

function Opcion({ titulo, combinada, selecciones, moneda, ocupado, alRegistrar }: Propiedades) {
  return (
    <article>
      <h2>{titulo}</h2>
      <ul>
        {combinada.selecciones.map((id) => {
          const s = selecciones.find((una) => una.id === id);
          return <li key={id}>{s && `${encuentro(s)}. ${describir(s)} a ${cuota(s.cuota)}`}</li>;
        })}
      </ul>
      <dl className="datos">
        <dt>Cuota total</dt>
        <dd>{cuota(combinada.cuota_total)}</dd>
        <dt>Probabilidad de acertar</dt>
        <dd>{porcentaje(combinada.probabilidad)}</dd>
        <dt>Premio</dt>
        <dd>{dinero(combinada.premio, moneda)}</dd>
        <dt>Ganancia neta</dt>
        <dd>{dinero(combinada.ganancia, moneda)}</dd>
        <dt>Retorno esperado</dt>
        <dd>{dinero(combinada.retorno_esperado, moneda)}</dd>
        {combinada.monto_sugerido !== null && (
          <>
            <dt>Monto sugerido</dt>
            <dd>{dinero(combinada.monto_sugerido, moneda)}</dd>
          </>
        )}
      </dl>
      <button type="button" className="secundario" disabled={ocupado} onClick={alRegistrar}>
        Registrar con este monto
      </button>
    </article>
  );
}

export default function Recomendador() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { datos: cartilla, error: errorCarga } = useCarga<Cartilla>(`slips/${id}`);
  const { datos: casas } = useCarga<Casa[]>("bookmakers");
  const { error, ocupado, ejecutar } = useAccion();
  const [resultado, setResultado] = useState<(Recomendacion & { monto: number }) | null>(null);
  const moneda = casas?.find((c) => c.id === cartilla?.bookmaker_id)?.moneda ?? "";
  const selecciones = cartilla?.selecciones ?? [];

  function calcular(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const datos = new FormData(evento.currentTarget);
    const monto = aNumero(String(datos.get("monto")));
    const tamano = datos.get("tamano");
    ejecutar(async () => {
      setResultado(null);
      const respuesta = await pedir<Recomendacion>(`slips/${id}/recommend`, "POST", {
        monto,
        tamano: tamano ? Number(tamano) : null,
      });
      setResultado({ ...respuesta, monto });
    });
  }

  const registrar = (combinada: Combinada, monto: number) =>
    ejecutar(async () => {
      await pedir("bets", "POST", { slip_id: Number(id), monto, selecciones: combinada.selecciones });
      router.push("/historial");
    });

  return (
    <>
      <h1>Recomendador</h1>
      <p>
        <Link href={`/cartillas/${id}`}>Volver al análisis</Link>
      </p>
      <form className="tarjeta" onSubmit={calcular}>
        <label>
          Monto {moneda && `(${moneda})`}
          <input name="monto" inputMode="decimal" pattern="[0-9]+([.,][0-9]+)?" required />
        </label>
        <label>
          Cantidad exacta de selecciones (opcional)
          <input name="tamano" type="number" min={1} />
        </label>
        <button type="submit" disabled={ocupado}>
          Calcular
        </button>
      </form>
      <Aviso texto={errorCarga ?? error} />
      {resultado && (
        <>
          <Aviso tipo="alerta" texto={resultado.advertencia} />
          <Aviso tipo="info" texto={resultado.mensaje} />
          {!resultado.recomendada && resultado.propuestas.length > 0 && (
            <Aviso tipo="alerta" texto="Armada por tamaño: no es una recomendación" />
          )}
          {resultado.propuestas.map((p) => (
            <section key={p.tamano} className="tarjeta">
              <h2>
                {p.tamano} {p.tamano === 1 ? "selección" : "selecciones"}
                {p.tamano === resultado.tamano_destacado && " · la más corta"}
              </h2>
              {[
                { titulo: "Mayor valor", combinada: p.mayor_valor },
                { titulo: "Mayor probabilidad", combinada: p.mayor_probabilidad },
              ].map((opcion) => (
                <Opcion
                  key={opcion.titulo}
                  {...opcion}
                  selecciones={selecciones}
                  moneda={moneda}
                  ocupado={ocupado}
                  alRegistrar={() => registrar(opcion.combinada, resultado.monto)}
                />
              ))}
            </section>
          ))}
          {resultado.excluidas.length > 0 && (
            <section className="tarjeta">
              <h2>Fuera del recomendador</h2>
              <ul>
                {resultado.excluidas.map((e) => {
                  const s = selecciones.find((una) => una.id === e.selection_id);
                  return (
                    <li key={e.selection_id}>
                      {s && `${encuentro(s)}. ${describir(s)}: `}
                      {e.motivo}
                    </li>
                  );
                })}
              </ul>
            </section>
          )}
        </>
      )}
    </>
  );
}
