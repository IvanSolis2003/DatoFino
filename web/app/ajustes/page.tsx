"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { Aviso } from "@/components/Aviso";
import { Clave } from "@/components/Clave";
import { FormularioCasa } from "@/components/FormularioCasa";
import { Usuarios } from "@/components/Usuarios";
import { pedir } from "@/lib/api";
import { aNumero, dinero } from "@/lib/formato";
import type { Ajustes, Casa, Usuario } from "@/lib/tipos";
import { useAccion } from "@/lib/useAccion";
import { useCarga } from "@/lib/useCarga";

const AUTORIZACION = { si: "Autorizada", no: "No autorizada", sin_confirmar: "Sin confirmar" };

export default function Configuracion() {
  const router = useRouter();
  const ajustes = useCarga<Ajustes>("settings");
  const casas = useCarga<Casa[]>("bookmakers");
  const { datos: yo } = useCarga<Usuario>("me");
  const admin = yo?.rol === "admin";
  const { error, ocupado, ejecutar } = useAccion();
  const [editando, setEditando] = useState<number | null>(null);

  function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const datos = new FormData(evento.currentTarget);
    const presupuesto = String(datos.get("presupuesto"));
    ejecutar(async () => {
      await pedir("settings", "PATCH", {
        presupuesto_mensual: presupuesto ? aNumero(presupuesto) : null,
        valor_minimo: aNumero(String(datos.get("valor"))),
        modo_papel: datos.get("papel") === "on",
      });
      await ajustes.recargar();
    });
  }

  function salir() {
    ejecutar(async () => {
      await pedir("sesion", "DELETE");
      router.push("/ingresar");
    });
  }

  return (
    <>
      <h1>Ajustes</h1>
      {yo && <p className="suave">{yo.email}</p>}
      <Aviso texto={ajustes.error ?? casas.error ?? error} />
      {ajustes.datos && (
        <form className="tarjeta" onSubmit={guardar} key={JSON.stringify(ajustes.datos)}>
          <h2>Presupuesto y valor</h2>
          <label>
            Presupuesto mensual (vacío: sin límite)
            <input
              name="presupuesto"
              inputMode="decimal"
              pattern="[0-9]+([.,][0-9]+)?"
              defaultValue={ajustes.datos.presupuesto_mensual ?? ""}
            />
          </label>
          {ajustes.datos.presupuesto_restante !== null && (
            <p className="suave">Queda este mes: {dinero(ajustes.datos.presupuesto_restante)}</p>
          )}
          <label>
            Valor mínimo
            <input
              name="valor"
              inputMode="decimal"
              pattern="[0-9]+([.,][0-9]+)?"
              required
              defaultValue={ajustes.datos.valor_minimo}
            />
          </label>
          <label className="casilla">
            <input name="papel" type="checkbox" defaultChecked={ajustes.datos.modo_papel} />
            Modo papel (sin dinero)
          </label>
          <button type="submit" disabled={ocupado}>
            Guardar
          </button>
        </form>
      )}
      {yo && admin && <Usuarios propio={yo.id} />}
      <h2>Casas</h2>
      {casas.datos?.length === 0 && !admin && <p className="suave">El administrador todavía no agrega casas.</p>}
      {casas.datos?.map((c) =>
        c.id === editando ? (
          <FormularioCasa
            key={c.id}
            casa={c}
            alGuardar={() => casas.recargar().then(() => setEditando(null))}
            alCancelar={() => setEditando(null)}
          />
        ) : (
          <div key={c.id} className="tarjeta">
            <strong>{c.nombre}</strong>
            <br />
            <span className="suave">
              {c.pais} · {c.moneda} · cuota {c.formato_cuota} · mínimo {c.minimo_selecciones} ·{" "}
              {AUTORIZACION[c.autorizada_cl]}
            </span>
            {admin && (
              <div>
                <button type="button" className="secundario" onClick={() => setEditando(c.id)}>
                  Editar
                </button>
              </div>
            )}
          </div>
        ),
      )}
      {admin && <FormularioCasa alGuardar={casas.recargar} />}
      <Clave />
      <button type="button" className="secundario" onClick={salir}>
        Cerrar sesión
      </button>
    </>
  );
}
