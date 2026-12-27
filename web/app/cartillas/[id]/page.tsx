"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { FormEvent } from "react";

import { Aviso } from "@/components/Aviso";
import { FormularioSelecciones, SeleccionEnviada } from "@/components/FormularioSelecciones";
import { pedir } from "@/lib/api";
import { MERCADOS, aNumero, cuota, describir, encuentro, fecha, porcentaje } from "@/lib/formato";
import type { Analisis, Cartilla } from "@/lib/tipos";
import { useAccion } from "@/lib/useAccion";
import { useCarga } from "@/lib/useCarga";

function Resultado({ analisis }: { analisis: Analisis }) {
  const partidos = [...new Set(analisis.selecciones.map((s) => s.match_id))];
  return (
    <>
      <Aviso tipo="alerta" texto={analisis.advertencia} />
      {partidos.map((partido) => {
        const selecciones = analisis.selecciones.filter((s) => s.match_id === partido);
        return (
          <section key={partido ?? "sin-partido"} className="tarjeta">
            <h2>{encuentro(selecciones[0])}</h2>
            {selecciones[0].fecha && <p className="suave">{fecha(selecciones[0].fecha)}</p>}
            {selecciones.map((s) => (
              <article key={s.id}>
                <strong>{describir(s)}</strong>
                {s.elegida && <span className="suave"> · en la combinada</span>}
                <dl className="datos">
                  <dt>Cuota</dt>
                  <dd>{cuota(s.cuota)}</dd>
                  <dt>Probabilidad del modelo</dt>
                  <dd>{porcentaje(s.probabilidad)}</dd>
                  <dt>Probabilidad implícita</dt>
                  <dd>{porcentaje(s.implicita)}</dd>
                  <dt>Valor</dt>
                  <dd>{s.valor === null ? "Sin dato" : cuota(s.valor)}</dd>
                  <dt>Conclusión</dt>
                  <dd>{s.conclusion}</dd>
                </dl>
                <Aviso tipo="alerta" texto={s.aviso} />
              </article>
            ))}
            {analisis.margenes
              .filter((m) => m.match_id === partido)
              .map((m) => (
                <p key={`${m.mercado}-${m.linea}`} className="suave">
                  Margen de {MERCADOS[m.mercado]?.toLowerCase()} {m.linea}: {porcentaje(m.margen)}
                  {m.dudoso && " (dudoso: revisa las cuotas)"}
                </p>
              ))}
          </section>
        );
      })}
      <section className="tarjeta">
        <h2>Combinada</h2>
        {analisis.combinada ? (
          <dl className="datos">
            <dt>Cuota total</dt>
            <dd>{cuota(analisis.combinada.cuota_total)}</dd>
            <dt>Probabilidad de acertar</dt>
            <dd>{porcentaje(analisis.combinada.probabilidad)}</dd>
            <dt>Valor</dt>
            <dd>{cuota(analisis.combinada.valor)}</dd>
          </dl>
        ) : (
          <p>{analisis.combinada_motivo}</p>
        )}
        {analisis.combinada && analisis.combinada.valor < 1 && (
          <Aviso tipo="alerta" texto="A la larga, esta combinada pierde dinero" />
        )}
      </section>
    </>
  );
}

export default function DetalleCartilla() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { datos: cartilla, error: errorCarga, recargar } = useCarga<Cartilla>(`slips/${id}`);
  const { error, ocupado, ejecutar } = useAccion();

  if (!cartilla) return <Aviso tipo={errorCarga ? "error" : "info"} texto={errorCarga ?? "Cargando…"} />;

  const corregir = (selecciones: unknown, confirmar: boolean) =>
    ejecutar(async () => {
      await pedir(`slips/${id}`, "PATCH", { selecciones, confirmar, formato: "decimal" });
      await recargar();
    });

  function apostar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const datos = new FormData(evento.currentTarget);
    ejecutar(async () => {
      await pedir("bets", "POST", {
        slip_id: Number(id),
        monto: aNumero(String(datos.get("monto"))),
        tipo: datos.get("tipo") || null,
      });
      router.push("/historial");
    });
  }

  if (cartilla.estado === "borrador") {
    return (
      <>
        <h1>Revisar cartilla</h1>
        <p className="suave">Las cuotas ya están en formato decimal. Nada se analiza sin tu confirmación.</p>
        <Aviso texto={error} />
        <FormularioSelecciones
          formato="decimal"
          iniciales={cartilla.selecciones}
          accion="Confirmar"
          ocupado={ocupado}
          alEnviar={(selecciones: SeleccionEnviada[]) => corregir(selecciones, true)}
        />
      </>
    );
  }

  return (
    <>
      <h1>Análisis</h1>
      <Aviso texto={error} />
      {cartilla.analisis && <Resultado analisis={cartilla.analisis} />}
      <div className="acciones">
        <Link className="boton" href={`/cartillas/${id}/recomendar`}>
          Recomendar combinadas
        </Link>
        <button
          type="button"
          className="secundario"
          disabled={ocupado}
          onClick={() =>
            corregir(
              cartilla.selecciones.map((s) => ({
                match_id: s.match_id,
                mercado: s.mercado,
                pronostico: s.pronostico,
                linea: s.linea,
                cuota: s.cuota,
                elegida: s.elegida,
              })),
              false,
            )
          }
        >
          Corregir
        </button>
      </div>
      <form className="tarjeta" onSubmit={apostar}>
        <h2>Registrar apuesta</h2>
        <label>
          Monto
          <input name="monto" inputMode="decimal" pattern="[0-9]+([.,][0-9]+)?" required />
        </label>
        <label>
          Tipo
          <select name="tipo" defaultValue="">
            <option value="">Según el modo de Ajustes</option>
            <option value="papel">En papel</option>
            <option value="real">Real</option>
          </select>
        </label>
        <button type="submit" disabled={ocupado}>
          Registrar
        </button>
      </form>
    </>
  );
}
