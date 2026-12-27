"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Aviso } from "@/components/Aviso";
import { FormularioSelecciones, SeleccionEnviada } from "@/components/FormularioSelecciones";
import { LecturaCaptura } from "@/components/LecturaCaptura";
import { pedir } from "@/lib/api";
import type { Imagen } from "@/lib/imagenes";
import type { Cartilla, Casa, Lectura } from "@/lib/tipos";
import { useAccion } from "@/lib/useAccion";
import { useCarga } from "@/lib/useCarga";

export default function NuevaCartilla() {
  const router = useRouter();
  const { datos: casas, error: errorCasas } = useCarga<Casa[]>("bookmakers");
  const { error, ocupado, ejecutar } = useAccion();
  const [elegida, setElegida] = useState("");
  const casa = casas?.find((c) => String(c.id) === elegida) ?? casas?.[0];
  const { datos: captura } = useCarga<{ disponible: boolean }>("captures");
  const [leida, setLeida] = useState<(Lectura & { imagenes: Imagen[]; casaId: number; numero: number }) | null>(null);
  const lectura = leida && leida.casaId === casa?.id ? leida : null;

  function guardar(selecciones: SeleccionEnviada[]) {
    ejecutar(async () => {
      const cartilla = await pedir<Cartilla>("slips", "POST", { bookmaker_id: casa?.id, selecciones });
      router.push(`/cartillas/${cartilla.id}`);
    });
  }

  return (
    <>
      <h1>Nueva cartilla</h1>
      {captura && !captura.disponible && (
        <p className="suave">Para leer capturas falta la clave de Gemini en el .env: ingresa las cuotas a mano.</p>
      )}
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
          {captura?.disponible && (
            <LecturaCaptura
              key={casa.id}
              casaId={casa.id}
              alLeer={(nueva, imagenes) =>
                setLeida({ ...nueva, imagenes, casaId: casa.id, numero: (leida?.numero ?? 0) + 1 })
              }
            />
          )}
          {lectura && (
            <>
              <Aviso
                tipo="info"
                texto={lectura.casa_leida && `La captura parece de ${lectura.casa_leida}. Revisa la casa elegida.`}
              />
              {lectura.imagenes.map((imagen, indice) => (
                <Image
                  key={indice}
                  src={imagen.vista}
                  alt={`Captura ${indice + 1}`}
                  width={imagen.ancho}
                  height={imagen.alto}
                  unoptimized
                  style={{ width: "100%", height: "auto" }}
                />
              ))}
              <p className="suave">Corrige lo necesario y marca las que van en tu combinada.</p>
            </>
          )}
          <Aviso texto={error} />
          <FormularioSelecciones
            key={`${casa.id}-${lectura?.numero ?? 0}`}
            iniciales={lectura?.selecciones}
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
