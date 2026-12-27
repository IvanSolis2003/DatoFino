"use client";

import { Aviso } from "@/components/Aviso";
import { pedir } from "@/lib/api";
import { fecha } from "@/lib/formato";
import type { Usuario } from "@/lib/tipos";
import { useAccion } from "@/lib/useAccion";
import { useCarga } from "@/lib/useCarga";

export function Usuarios({ propio }: { propio: number }) {
  const usuarios = useCarga<Usuario[]>("users");
  const { error, ocupado, ejecutar } = useAccion();

  const decidir = (id: number, estado: "aprobado" | "rechazado") =>
    ejecutar(async () => {
      await pedir(`users/${id}`, "PATCH", { estado });
      await usuarios.recargar();
    });

  const otros = usuarios.datos?.filter((u) => u.id !== propio);

  return (
    <>
      <h2>Usuarios</h2>
      <Aviso texto={usuarios.error ?? error} />
      {otros?.length === 0 && <p className="suave">Nadie más se ha registrado.</p>}
      {otros?.map((u) => (
        <div key={u.id} className="tarjeta">
          <strong>{u.email}</strong>
          <br />
          <span className="suave">
            {u.estado} · {fecha(u.creado_en)}
          </span>
          <div className="acciones">
            {u.estado !== "aprobado" && (
              <button type="button" disabled={ocupado} onClick={() => decidir(u.id, "aprobado")}>
                Aprobar
              </button>
            )}
            {u.estado !== "rechazado" && (
              <button type="button" className="secundario" disabled={ocupado} onClick={() => decidir(u.id, "rechazado")}>
                {u.estado === "aprobado" ? "Quitar acceso" : "Rechazar"}
              </button>
            )}
          </div>
        </div>
      ))}
    </>
  );
}
