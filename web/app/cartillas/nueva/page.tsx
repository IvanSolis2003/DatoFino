"use client";

import Image from "next/image";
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
  const casa = casas?.find((c) => String(c.id) === elegida);
  const casaId = casa?.id ?? null;
  const { datos: captura } = useCarga<{ disponible: boolean }>("captures");
  const [leida, setLeida] = useState<(Lectura & { imagenes: Imagen[]; casaId: number | null; numero: number }) | null>(null);
  const lectura = leida && leida.casaId === casaId ? leida : null;

  function guardar(selecciones: SeleccionEnviada[]) {
    ejecutar(async () => {
      const cartilla = await pedir<Cartilla>("slips", "POST", { bookmaker_id: casaId, selecciones });
      if (!casa) await pedir(`slips/${cartilla.id}`, "PATCH", { confirmar: true });
      router.push(`/cartillas/${cartilla.id}`);
    });
  }

  return (
    <>
      <h1>Nuevo análisis</h1>
      <p className="suave">
        Elige partidos para ver sus probabilidades. La casa y las cuotas son opcionales: agrégalas cuando quieras
        comparar precios.
      </p>
      {captura && !captura.disponible && (
        <p className="suave">Para leer capturas falta la clave de Gemini en el .env: ingresa las selecciones a mano.</p>
      )}
      <Aviso texto={errorCasas} />
      <label>
        Casa
        <select value={casa?.id ?? ""} onChange={(e) => setElegida(e.target.value)}>
          <option value="">Sin casa: análisis libre</option>
          {casas?.map((c) => (
            <option key={c.id} value={c.id}>
              {c.nombre}
            </option>
          ))}
        </select>
      </label>
      {casa?.autorizada_cl === "no" && <Aviso tipo="alerta" texto="Esta casa no está autorizada en Chile" />}
      {captura?.disponible && (
        <LecturaCaptura
          key={casaId ?? "libre"}
          casaId={casaId}
          alLeer={(nueva, imagenes) => setLeida({ ...nueva, imagenes, casaId, numero: (leida?.numero ?? 0) + 1 })}
        />
      )}
      {lectura && (
        <>
          <Aviso
            tipo="info"
            texto={lectura.casa_leida && `La captura parece de ${lectura.casa_leida}. Revisa la casa elegida.`}
          />
          {lectura.imagenes.map((imagen, indice) =>
            imagen.tipo === "application/pdf" ? (
              <a key={indice} href={imagen.vista} target="_blank" rel="noreferrer">
                Abrir el PDF {indice + 1}
              </a>
            ) : (
              <Image
                key={indice}
                src={imagen.vista}
                alt={`Captura ${indice + 1}`}
                width={imagen.ancho}
                height={imagen.alto}
                unoptimized
                style={{ width: "100%", height: "auto" }}
              />
            ),
          )}
          <p className="suave">
            Corrige lo necesario y marca las que van en tu combinada.
            {casa && " Los nombres de los equipos quedan recordados para esta casa."}
          </p>
        </>
      )}
      <Aviso texto={error} />
      <FormularioSelecciones
        key={`${casaId ?? "libre"}-${lectura?.numero ?? 0}`}
        iniciales={lectura?.selecciones}
        formato={casa?.formato_cuota ?? null}
        accion={casa ? "Revisar" : "Analizar"}
        ocupado={ocupado}
        alEnviar={guardar}
      />
    </>
  );
}
