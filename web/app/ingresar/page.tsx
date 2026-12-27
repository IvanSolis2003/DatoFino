"use client";

import { useRouter } from "next/navigation";
import { FormEvent } from "react";

import { Aviso } from "@/components/Aviso";
import { pedir } from "@/lib/api";
import { useAccion } from "@/lib/useAccion";

export default function Ingresar() {
  const router = useRouter();
  const { error, ocupado, ejecutar } = useAccion();

  function entrar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const clave = new FormData(evento.currentTarget).get("clave");
    ejecutar(async () => {
      await pedir("sesion", "POST", { clave });
      router.push("/cartillas/nueva");
    });
  }

  return (
    <>
      <h1>DatoFino</h1>
      <form className="tarjeta" onSubmit={entrar}>
        <label>
          Clave
          <input name="clave" type="password" autoComplete="current-password" required autoFocus />
        </label>
        <Aviso texto={error} />
        <button type="submit" disabled={ocupado}>
          Entrar
        </button>
      </form>
      <p className="suave">Herramienta de análisis. No promete ganancias.</p>
    </>
  );
}
