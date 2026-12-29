"use client";

import { FormEvent, useState } from "react";

import { Aviso } from "@/components/Aviso";
import { pedir } from "@/lib/api";
import { useAccion } from "@/lib/useAccion";

export function Clave() {
  const { error, ocupado, ejecutar } = useAccion();
  const [cambiada, setCambiada] = useState(false);

  function cambiar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const datos = new FormData(formulario);
    ejecutar(async () => {
      setCambiada(false);
      if (datos.get("nueva") !== datos.get("repetida")) throw new Error("Las contraseñas no coinciden");
      await pedir("sesion", "PATCH", { actual: datos.get("actual"), nueva: datos.get("nueva") });
      formulario.reset();
      setCambiada(true);
    });
  }

  return (
    <form className="tarjeta" onSubmit={cambiar}>
      <h2>Contraseña</h2>
      <label>
        Actual
        <input name="actual" type="password" autoComplete="current-password" required />
      </label>
      <label>
        Nueva
        <input name="nueva" type="password" autoComplete="new-password" minLength={8} required />
      </label>
      <label>
        Repite la nueva
        <input name="repetida" type="password" autoComplete="new-password" required />
      </label>
      <Aviso texto={error} />
      <Aviso tipo="info" texto={cambiada ? "Contraseña cambiada. Las otras sesiones se cerraron." : null} />
      <button type="submit" disabled={ocupado}>
        Cambiar contraseña
      </button>
    </form>
  );
}
