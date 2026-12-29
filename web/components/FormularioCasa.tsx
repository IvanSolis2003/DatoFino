"use client";

import { FormEvent } from "react";

import { Aviso } from "@/components/Aviso";
import { pedir } from "@/lib/api";
import { aNumero } from "@/lib/formato";
import type { Casa } from "@/lib/tipos";
import { useAccion } from "@/lib/useAccion";

type Propiedades = { casa?: Casa; alGuardar: () => Promise<void>; alCancelar?: () => void };

export function FormularioCasa({ casa, alGuardar, alCancelar }: Propiedades) {
  const { error, ocupado, ejecutar } = useAccion();

  function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const datos = new FormData(formulario);
    const tope = String(datos.get("tope"));
    ejecutar(async () => {
      await pedir(casa ? `bookmakers/${casa.id}` : "bookmakers", casa ? "PATCH" : "POST", {
        nombre: datos.get("nombre"),
        pais: datos.get("pais"),
        moneda: datos.get("moneda"),
        formato_cuota: datos.get("formato"),
        minimo_selecciones: Number(datos.get("minimo")),
        autorizada_cl: datos.get("autorizada"),
        tope_premio: tope ? aNumero(tope) : null,
      });
      if (!casa) formulario.reset();
      await alGuardar();
    });
  }

  return (
    <form className="tarjeta" onSubmit={guardar}>
      <h2>{casa ? `Editar ${casa.nombre}` : "Agregar casa"}</h2>
      <label>
        Nombre
        <input name="nombre" required defaultValue={casa?.nombre} />
      </label>
      <label>
        País
        <input name="pais" required defaultValue={casa?.pais} />
      </label>
      <label>
        Moneda
        <input name="moneda" required defaultValue={casa?.moneda ?? "CLP"} />
      </label>
      <label>
        Formato de cuota
        <select name="formato" defaultValue={casa?.formato_cuota ?? "decimal"}>
          <option value="decimal">Decimal</option>
          <option value="americana">Americana</option>
          <option value="fraccionaria">Fraccionaria</option>
        </select>
      </label>
      <label>
        Mínimo de selecciones
        <input name="minimo" type="number" min={1} defaultValue={casa?.minimo_selecciones ?? 1} required />
      </label>
      <label>
        ¿Autorizada en Chile?
        <select name="autorizada" defaultValue={casa?.autorizada_cl ?? "sin_confirmar"}>
          <option value="sin_confirmar">Sin confirmar</option>
          <option value="si">Sí</option>
          <option value="no">No</option>
        </select>
      </label>
      <label>
        Tope de premio (opcional)
        <input name="tope" inputMode="decimal" pattern="[0-9]+([.,][0-9]+)?" defaultValue={casa?.tope_premio ?? ""} />
      </label>
      <Aviso texto={error} />
      <div className="acciones">
        <button type="submit" disabled={ocupado}>
          {casa ? "Guardar" : "Agregar"}
        </button>
        {alCancelar && (
          <button type="button" className="secundario" onClick={alCancelar}>
            Cancelar
          </button>
        )}
      </div>
    </form>
  );
}
