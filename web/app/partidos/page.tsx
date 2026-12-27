"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Aviso } from "@/components/Aviso";
import { NuevoPartido } from "@/components/NuevoPartido";
import { fecha } from "@/lib/formato";
import type { Partido } from "@/lib/tipos";
import { useCarga } from "@/lib/useCarga";

export default function Partidos() {
  const router = useRouter();
  const [busqueda, setBusqueda] = useState("");
  const { datos: partidos, error } = useCarga<Partido[]>(`matches?q=${encodeURIComponent(busqueda)}`);

  return (
    <>
      <h1>Partidos</h1>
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
