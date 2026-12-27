"use client";

import { FormEvent, useState } from "react";

import { Aviso } from "@/components/Aviso";
import { pedir } from "@/lib/api";
import type { Competicion, Partido } from "@/lib/tipos";
import { useAccion } from "@/lib/useAccion";
import { useCarga } from "@/lib/useCarga";

export function NuevoPartido({ alCrear }: { alCrear: (partido: Partido) => void }) {
  const { datos: competiciones } = useCarga<Competicion[]>("competitions");
  const { error, ocupado, ejecutar } = useAccion();
  const [abierto, setAbierto] = useState(false);

  function crear(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const datos = new FormData(formulario);
    ejecutar(async () => {
      const partido = await pedir<Partido>("matches", "POST", {
        local: datos.get("local"),
        visita: datos.get("visita"),
        fecha: new Date(String(datos.get("fecha"))).toISOString(),
        competition_id: datos.get("competicion") ? Number(datos.get("competicion")) : null,
      });
      formulario.reset();
      setAbierto(false);
      alCrear(partido);
    });
  }

  if (!abierto) {
    return (
      <button type="button" className="secundario" onClick={() => setAbierto(true)}>
        Agregar partido
      </button>
    );
  }

  return (
    <form className="tarjeta" onSubmit={crear}>
      <h2>Nuevo partido</h2>
      <label>
        Local
        <input name="local" required />
      </label>
      <label>
        Visita
        <input name="visita" required />
      </label>
      <label>
        Fecha y hora
        <input name="fecha" type="datetime-local" required />
      </label>
      <label>
        Competición
        <select name="competicion" defaultValue="">
          <option value="">Sin competición</option>
          {competiciones?.map((c) => (
            <option key={c.id} value={c.id}>
              {c.pais}: {c.nombre}
            </option>
          ))}
        </select>
      </label>
      <Aviso texto={error} />
      <div className="acciones">
        <button type="submit" disabled={ocupado}>
          Guardar partido
        </button>
        <button type="button" className="secundario" onClick={() => setAbierto(false)}>
          Cancelar
        </button>
      </div>
    </form>
  );
}
