"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { Aviso } from "@/components/Aviso";
import { FormularioSelecciones, SeleccionEnviada } from "@/components/FormularioSelecciones";
import { pedir } from "@/lib/api";
import { MERCADOS, aNumero, cuota, describir, encuentro, fecha, porcentaje } from "@/lib/formato";
import type { Analisis, Cartilla, Casa, Conjunta } from "@/lib/tipos";
import { useAccion } from "@/lib/useAccion";
import { useCarga } from "@/lib/useCarga";

function Cifras({ total }: { total: Conjunta }) {
  return (
    <dl className="datos">
      <dt>Probabilidad de acertar</dt>
      <dd>{porcentaje(total.probabilidad)}</dd>
      <dt>Cuota justa</dt>
      <dd>{cuota(total.cuota_justa)}</dd>
      {total.cuota_total !== null && (
        <>
          <dt>Cuota total</dt>
          <dd>{cuota(total.cuota_total)}</dd>
          <dt>Valor</dt>
          <dd>{cuota(total.valor)}</dd>
        </>
      )}
    </dl>
  );
}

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
            {selecciones[0].marcador && <p>Resultado: {selecciones[0].marcador}</p>}
            {selecciones.some((s) => s.probabilidad !== null && !s.validada) && (
              <Aviso tipo="alerta" texto="Modelo sin validar en esta competición: no te fíes de su conclusión" />
            )}
            {selecciones.map((s) => (
              <article key={s.id}>
                <strong>{describir(s)}</strong>
                {s.elegida && <span className="suave"> · en la combinada</span>}
                {s.marcador && (
                  <p>{s.acierto === null ? "Revísala a mano" : s.acierto ? "Acertada" : "No acertada"}</p>
                )}
                <dl className="datos">
                  <dt>Probabilidad del modelo</dt>
                  <dd>{porcentaje(s.probabilidad)}</dd>
                  {s.cuota !== null && (
                    <>
                      <dt>Cuota</dt>
                      <dd>{cuota(s.cuota)}</dd>
                      <dt>Probabilidad implícita</dt>
                      <dd>{porcentaje(s.implicita)}</dd>
                      <dt>Valor del modelo</dt>
                      <dd>{cuota(s.valor)}</dd>
                      <dt>Conclusión del modelo</dt>
                      <dd>{s.conclusion}</dd>
                    </>
                  )}
                  {s.referencia && (
                    <>
                      <dt>Probabilidad según el mercado</dt>
                      <dd>{porcentaje(s.referencia.probabilidad)}</dd>
                      <dt>Cuota justa ({s.referencia.casas} casas)</dt>
                      <dd>{cuota(s.referencia.cuota_justa)}</dd>
                      {s.referencia.valor !== null && (
                        <>
                          <dt>Valor según el mercado</dt>
                          <dd>{cuota(s.referencia.valor)}</dd>
                        </>
                      )}
                    </>
                  )}
                </dl>
                <Aviso tipo="alerta" texto={s.aviso} />
                {s.referencia && s.referencia.valor !== null && s.referencia.valor < 1 && (
                  <Aviso tipo="alerta" texto="Paga menos que la cuota justa: según el mercado, a la larga pierdes" />
                )}
                {s.referencia && s.cuota === null && (
                  <p className="suave">Solo conviene si una casa paga más de {cuota(s.referencia.cuota_justa)}.</p>
                )}
                {!s.referencia && s.cuota === null && s.probabilidad === null && (
                  <p className="suave">No hay datos para esta selección.</p>
                )}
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
          <Cifras total={analisis.combinada} />
        ) : (
          <p>
            {analisis.combinada_mercado
              ? `Sin combinada del modelo: ${analisis.combinada_motivo?.toLowerCase()}.`
              : analisis.combinada_motivo}
          </p>
        )}
        {analisis.combinada && analisis.combinada.valor !== null && analisis.combinada.valor < 1 && (
          <Aviso tipo="alerta" texto="A la larga, esta combinada pierde dinero" />
        )}
        {analisis.combinada_mercado && (
          <>
            <h3>Según el mercado</h3>
            <Cifras total={analisis.combinada_mercado} />
            {analisis.combinada_mercado.valor !== null && analisis.combinada_mercado.valor < 1 && (
              <Aviso tipo="alerta" texto="Según el mercado, a la larga esta combinada pierde dinero" />
            )}
          </>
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
  const { datos: casas } = useCarga<Casa[]>("bookmakers");
  const [casaElegida, setCasaElegida] = useState("");

  if (!cartilla) return <Aviso tipo={errorCarga ? "error" : "info"} texto={errorCarga ?? "Cargando…"} />;

  const corregir = (selecciones: unknown, confirmar: boolean) =>
    ejecutar(async () => {
      await pedir(`slips/${id}`, "PATCH", { selecciones, confirmar, formato: "decimal" });
      await recargar();
    });

  const libre = cartilla.bookmaker_id === null;

  const asignarCasa = () =>
    ejecutar(async () => {
      await pedir(`slips/${id}`, "PATCH", { bookmaker_id: Number(casaElegida) });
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
        <p className="suave">
          {libre
            ? "Análisis libre: las cuotas son opcionales."
            : cartilla.selecciones.some((s) => s.cuota === null)
              ? "Anota las cuotas de tu casa en formato decimal. Nada se analiza sin tu confirmación."
              : "Las cuotas ya están en formato decimal. Nada se analiza sin tu confirmación."}
        </p>
        <Aviso texto={error} />
        <FormularioSelecciones
          formato={libre ? null : "decimal"}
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
      <h1>{libre ? "Análisis libre" : "Análisis"}</h1>
      <Aviso texto={error} />
      {cartilla.analisis && <Resultado analisis={cartilla.analisis} />}
      <div className="acciones">
        {!libre && (
          <Link className="boton" href={`/cartillas/${id}/recomendar`}>
            Recomendar combinadas
          </Link>
        )}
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
      {libre ? (
        <section className="tarjeta">
          <h2>¿Vas a apostar?</h2>
          {casas?.length ? (
            <>
              <label>
                Casa
                <select value={casaElegida} onChange={(e) => setCasaElegida(e.target.value)}>
                  <option value="">Elige…</option>
                  {casas.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.nombre}
                    </option>
                  ))}
                </select>
              </label>
              <button type="button" disabled={ocupado || !casaElegida} onClick={asignarCasa}>
                Anotar sus cuotas
              </button>
            </>
          ) : (
            <p className="suave">
              Para comparar precios y registrar la apuesta, agrega la casa en <Link href="/ajustes">Ajustes</Link>.
            </p>
          )}
        </section>
      ) : (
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
      )}
    </>
  );
}
