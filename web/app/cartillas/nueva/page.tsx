"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Aviso } from "@/components/Aviso";
import { FormularioSelecciones, SeleccionEnviada } from "@/components/FormularioSelecciones";
import { pedir } from "@/lib/api";
import type { Cartilla, Casa } from "@/lib/tipos";
import { useAccion } from "@/lib/useAccion";
import { useCarga } from "@/lib/useCarga";

export default function NuevaCartilla() {
  const router = useRouter();
  const { datos: casas, error: errorCasas } = useCarga<Casa[]>("bookmakers");
  const { error, ocupado, ejecutar } = useAccion();
  const [elegida, setElegida] = useState("");
  const casa = casas?.find((c) => String(c.id) === elegida) ?? casas?.[0];

  function guardar(selecciones: SeleccionEnviada[]) {
    ejecutar(async () => {
      const cartilla = await pedir<Cartilla>("slips", "POST", { bookmaker_id: casa?.id, selecciones });
      router.push(`/cartillas/${cartilla.id}`);
    });
  }

  return (
    <>
      <h1>Nueva cartilla</h1>
      <p className="suave">La lectura de capturas todavía no está: ingresa las cuotas a mano.</p>
      <Aviso texto={errorCasas} />
      {casas?.length === 0 && (
        <p className="aviso info">
          Primero agrega una casa en <Link href="/ajustes">Ajustes</Link>.
        </p>
      )}
      {casa && (
        <>
          <label>
            Casa
            <select value={casa.id} onChange={(e) => setElegida(e.target.value)}>
              {casas?.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nombre}
                </option>
              ))}
            </select>
          </label>
          {casa.autorizada_cl === "no" && <Aviso tipo="alerta" texto="Esta casa no está autorizada en Chile" />}
          <Aviso texto={error} />
          <FormularioSelecciones
            formato={casa.formato_cuota}
            accion="Revisar"
            ocupado={ocupado}
            alEnviar={guardar}
          />
        </>
      )}
    </>
  );
}
