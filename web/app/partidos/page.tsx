"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Aviso } from "@/components/Aviso";
import { NuevoPartido } from "@/components/NuevoPartido";
import { pedir } from "@/lib/api";
import { fecha } from "@/lib/formato";
import type { Partido, Usuario } from "@/lib/tipos";
import { useAccion } from "@/lib/useAccion";
import { useCarga } from "@/lib/useCarga";

export default function Partidos() {
  const router = useRouter();
  const [busqueda, setBusqueda] = useState("");
  const { datos: partidos, error, recargar } = useCarga<Partido[]>(`matches?q=${encodeURIComponent(busqueda)}`);
  const { datos: yo } = useCarga<Usuario>("me");
  const { datos: cuotas, recargar: recargarCuotas } = useCarga<{ actualizado_en: string | null }>("odds");
  const accion = useAccion();
  const [resultado, setResultado] = useState<string | null>(null);

  function actualizarCuotas() {
    setResultado(null);
    accion.ejecutar(async () => {
      const datos = await pedir<{ partidos: number; creditos_restantes: number | null }>("odds/refresh", "POST");
      const restantes = datos.creditos_restantes === null ? "" : ` Quedan ${datos.creditos_restantes} créditos.`;
      setResultado(`${datos.partidos} partidos actualizados.${restantes}`);
      await Promise.all([recargar(), recargarCuotas()]);
    });
  }

  return (
    <>
      <h1>Partidos</h1>
      {cuotas?.actualizado_en && <p className="suave">Cuotas del mercado al {fecha(cuotas.actualizado_en)}</p>}
      {yo?.rol === "admin" && (
        <>
          <button type="button" className="secundario" disabled={accion.ocupado} onClick={actualizarCuotas}>
            {accion.ocupado ? "Actualizando…" : "Actualizar cuotas"}
          </button>
          <p className="suave">Cada liga con partidos gasta 2 de los 500 créditos gratis del mes.</p>
          <Aviso texto={accion.error} />
          <Aviso tipo="info" texto={resultado} />
        </>
      )}
      <label>
        Buscar por equipo
        <input type="search" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} />
      </label>
      <Aviso texto={error} />
      {partidos?.length === 0 && <p className="suave">No hay partidos.</p>}
      {partidos?.map((p) => (
        <Link key={p.id} href={`/partidos/${p.id}`} className="tarjeta">
          <strong>
            {p.local} – {p.visita}
          </strong>
          <br />
          <span className="suave">
            {fecha(p.fecha)}
            {p.competicion && ` · ${p.pais}: ${p.competicion}`}
          </span>
        </Link>
      ))}
      <NuevoPartido alCrear={(partido) => router.push(`/partidos/${partido.id}`)} />
    </>
  );
}
