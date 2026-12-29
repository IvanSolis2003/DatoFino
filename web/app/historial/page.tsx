"use client";

import Link from "next/link";
import { FormEvent, Fragment, useState } from "react";

import { Aviso } from "@/components/Aviso";
import { pedir } from "@/lib/api";
import { aNumero, cuota, dinero, fecha, porcentaje } from "@/lib/formato";
import type { Apuesta, Metricas, ResumenCartilla, Usuario } from "@/lib/tipos";
import { useAccion } from "@/lib/useAccion";
import { useCarga } from "@/lib/useCarga";

const MINIMO_PRONOSTICOS = 300;

function Pronosticos({ datos }: { datos: Metricas["pronosticos"] }) {
  return (
    <section className="tarjeta">
      <h2>Tus pronósticos</h2>
      {datos.resueltos === 0 ? (
        <p className="suave">Aparecen cuando los partidos que analizaste tengan resultado.</p>
      ) : (
        <>
          <dl className="datos">
            <dt>Con resultado</dt>
            <dd>{datos.resueltos}</dd>
            <dt>Acertaste</dt>
            <dd>{datos.acertados}</dd>
            <dt>El mercado esperaba</dt>
            <dd>{datos.esperados?.toLocaleString("es-CL", { maximumFractionDigits: 1 })}</dd>
            {datos.calibracion.map((tramo) => (
              <Fragment key={tramo.desde}>
                <dt>
                  Si el mercado daba {porcentaje(tramo.desde)} a {porcentaje(tramo.desde + 0.2)}
                </dt>
                <dd>
                  acertaste {Math.round(tramo.observada * tramo.casos)} de {tramo.casos}
                </dd>
              </Fragment>
            ))}
          </dl>
          {datos.resueltos < MINIMO_PRONOSTICOS && (
            <p className="suave">
              Con menos de {MINIMO_PRONOSTICOS} pronósticos, la diferencia puede ser solo suerte.
            </p>
          )}
        </>
      )}
    </section>
  );
}

export default function Historial() {
  const cartillas = useCarga<ResumenCartilla[]>("slips");
  const apuestas = useCarga<Apuesta[]>("bets");
  const metricas = useCarga<Metricas>("metrics");
  const { error, ocupado, ejecutar } = useAccion();
  const [casa, setCasa] = useState("");
  const { datos: yo } = useCarga<Usuario>("me");
  const [aviso, setAviso] = useState<string | null>(null);

  const casas = [...new Set(cartillas.datos?.map((c) => c.casa))];
  const visibles = cartillas.datos?.filter((c) => !casa || c.casa === casa) ?? [];
  const casaDe = (cartilla: number) => cartillas.datos?.find((c) => c.id === cartilla)?.casa;

  function cerrar(evento: FormEvent<HTMLFormElement>, apuesta: number) {
    evento.preventDefault();
    const datos = new FormData(evento.currentTarget);
    const cierre = String(datos.get("cierre"));
    ejecutar(async () => {
      await pedir(`bets/${apuesta}`, "PATCH", {
        resultado: datos.get("resultado"),
        cuota_cierre: cierre ? aNumero(cierre) : null,
      });
      await Promise.all([apuestas.recargar(), metricas.recargar()]);
    });
  }

  function buscarResultados() {
    setAviso(null);
    ejecutar(async () => {
      const datos = await pedir<{ partidos: number; apuestas_cerradas: number; creditos_restantes: number | null }>(
        "results/refresh",
        "POST",
      );
      const restantes = datos.creditos_restantes === null ? "" : ` Quedan ${datos.creditos_restantes} créditos.`;
      setAviso(`Partidos con resultado: ${datos.partidos}. Apuestas cerradas: ${datos.apuestas_cerradas}.${restantes}`);
      await Promise.all([apuestas.recargar(), metricas.recargar()]);
    });
  }

  return (
    <>
      <h1>Historial</h1>
      <Aviso texto={cartillas.error ?? apuestas.error ?? metricas.error ?? error} />
      {yo?.rol === "admin" && (
        <>
          <button type="button" className="secundario" disabled={ocupado} onClick={buscarResultados}>
            Buscar resultados
          </button>
          <p className="suave">Ligas, partidos de los últimos 3 días. Cada liga consultada gasta 2 créditos.</p>
          <Aviso tipo="info" texto={aviso} />
        </>
      )}
      {metricas.datos &&
        (["papel", "real"] as const).map((tipo) => {
          const m = metricas.datos![tipo];
          return (
            <section key={tipo} className="tarjeta">
              <h2>{tipo === "papel" ? "En papel" : "Con dinero real"}</h2>
              <dl className="datos">
                <dt>Apuestas resueltas</dt>
                <dd>
                  {m.resueltas} de {m.apuestas}
                </dd>
                <dt>Apostado</dt>
                <dd>{dinero(m.apostado)}</dd>
                <dt>Ganancia</dt>
                <dd>{dinero(m.ganancia)}</dd>
                <dt>Retorno</dt>
                <dd>{porcentaje(m.retorno)}</dd>
                <dt>CLV promedio</dt>
                <dd>{porcentaje(m.clv_promedio)}</dd>
              </dl>
            </section>
          );
        })}
      {metricas.datos && <Pronosticos datos={metricas.datos.pronosticos} />}
      <label>
        Casa
        <select value={casa} onChange={(e) => setCasa(e.target.value)}>
          <option value="">Todas</option>
          {casas.map((nombre) => (
            <option key={nombre} value={nombre}>
              {nombre}
            </option>
          ))}
        </select>
      </label>
      <h2>Apuestas</h2>
      <p className="suave">
        La cuota de cierre automática es la del mercado sin margen poco antes del partido. Se puede corregir a mano.
      </p>
      {apuestas.datos
        ?.filter((a) => !casa || casaDe(a.slip_id) === casa)
        .map((a) => (
          <form key={a.id} className="tarjeta" onSubmit={(e) => cerrar(e, a.id)}>
            <p>
              <Link href={`/cartillas/${a.slip_id}`}>{casaDe(a.slip_id) ?? "Cartilla"}</Link> ·{" "}
              {a.tipo === "papel" ? "En papel" : "Real"} · {fecha(a.creado_en)}
            </p>
            <dl className="datos">
              <dt>Monto</dt>
              <dd>{dinero(a.monto, a.moneda)}</dd>
              <dt>Cuota tomada</dt>
              <dd>{cuota(a.cuota_tomada)}</dd>
              <dt>Ganancia</dt>
              <dd>{a.ganancia === null ? "Pendiente" : dinero(a.ganancia, a.moneda)}</dd>
              <dt>CLV</dt>
              <dd>{porcentaje(a.clv)}</dd>
            </dl>
            <label>
              Resultado
              <select name="resultado" defaultValue={a.resultado} key={a.resultado}>
                <option value="pendiente">Pendiente</option>
                <option value="ganada">Ganada</option>
                <option value="perdida">Perdida</option>
                <option value="anulada">Anulada</option>
              </select>
            </label>
            <label>
              Cuota de cierre (decimal)
              <input
                name="cierre"
                inputMode="decimal"
                pattern="[0-9]+([.,][0-9]+)?"
                defaultValue={a.cuota_cierre ?? ""}
              />
            </label>
            <button type="submit" className="secundario" disabled={ocupado}>
              Guardar
            </button>
          </form>
        ))}
      {apuestas.datos?.length === 0 && <p className="suave">Todavía no registras apuestas.</p>}
      <h2>Cartillas</h2>
      {visibles.map((c) => (
        <Link key={c.id} href={`/cartillas/${c.id}`} className="tarjeta">
          <strong>{c.casa}</strong>
          <br />
          <span className="suave">
            {fecha(c.creado_en)} · {c.selecciones} selecciones · {c.estado}
          </span>
        </Link>
      ))}
      {cartillas.datos?.length === 0 && <p className="suave">Todavía no hay cartillas.</p>}
    </>
  );
}
