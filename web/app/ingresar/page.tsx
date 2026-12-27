"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { Aviso } from "@/components/Aviso";
import { pedir } from "@/lib/api";
import { useAccion } from "@/lib/useAccion";
import { useCarga } from "@/lib/useCarga";

type Modo = "ingresar" | "registrar";

export default function Ingresar() {
  const router = useRouter();
  const { datos } = useCarga<{ sin_administrador: boolean }>("estado");
  const { error, ocupado, ejecutar } = useAccion();
  const [elegido, setElegido] = useState<Modo | null>(null);
  const [enviada, setEnviada] = useState(false);
  const modo = elegido ?? (datos?.sin_administrador ? "registrar" : "ingresar");
  const registrando = modo === "registrar";

  function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = new FormData(evento.currentTarget);
    const clave = formulario.get("clave");
    ejecutar(async () => {
      setEnviada(false);
      if (registrando && clave !== formulario.get("repetida")) throw new Error("Las contraseñas no coinciden");
      const { dentro } = await pedir<{ dentro: boolean }>("sesion", "POST", {
        accion: modo,
        email: formulario.get("email"),
        clave,
      });
      if (dentro) return router.push("/cartillas/nueva");
      setElegido("ingresar");
      setEnviada(true);
    });
  }

  return (
    <>
      <h1>DatoFino</h1>
      {datos?.sin_administrador && (
        <p className="aviso info">
          Es la primera vez: crea tu cuenta de administrador con tu correo y la contraseña que quieras.
        </p>
      )}
      {enviada && <p className="aviso info">Solicitud enviada. Podrás entrar cuando el administrador la apruebe.</p>}
      <form className="tarjeta" onSubmit={enviar} key={modo}>
        <h2>{registrando ? "Crear cuenta" : "Entrar"}</h2>
        <label>
          Correo
          <input name="email" type="email" autoComplete="username" required />
        </label>
        <label>
          Contraseña
          <input
            name="clave"
            type="password"
            autoComplete={registrando ? "new-password" : "current-password"}
            minLength={registrando ? 8 : undefined}
            required
          />
        </label>
        {registrando && (
          <label>
            Repite la contraseña
            <input name="repetida" type="password" autoComplete="new-password" required />
          </label>
        )}
        <Aviso texto={error} />
        <div className="acciones">
          <button type="submit" disabled={ocupado}>
            {registrando ? "Crear cuenta" : "Entrar"}
          </button>
          <button type="button" className="secundario" onClick={() => setElegido(registrando ? "ingresar" : "registrar")}>
            {registrando ? "Ya tengo cuenta" : "Registrarme"}
          </button>
        </div>
      </form>
      <p className="suave">Herramienta de análisis. No promete ganancias.</p>
    </>
  );
}
