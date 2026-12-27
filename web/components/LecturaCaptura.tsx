"use client";

import { useState } from "react";

import { Aviso } from "@/components/Aviso";
import { pedir } from "@/lib/api";
import { Imagen, reducir } from "@/lib/imagenes";
import type { Lectura } from "@/lib/tipos";
import { useAccion } from "@/lib/useAccion";

type Propiedades = { casaId: number | null; alLeer: (lectura: Lectura, imagenes: Imagen[]) => void };

export function LecturaCaptura({ casaId, alLeer }: Propiedades) {
  const { error, ocupado, ejecutar } = useAccion();
  const [archivos, setArchivos] = useState<File[]>([]);

  function leer() {
    ejecutar(async () => {
      if (archivos.length > 5) throw new Error("Sube 5 archivos como máximo");
      const imagenes = await Promise.all(archivos.map(reducir));
      const lectura = await pedir<Lectura>("captures/read", "POST", {
        bookmaker_id: casaId,
        imagenes: imagenes.map(({ tipo, datos }) => ({ tipo, datos })),
      });
      if (!lectura.selecciones.length) throw new Error("No se encontraron cuotas en los archivos");
      alLeer(lectura, imagenes);
    });
  }

  return (
    <section className="tarjeta">
      <h2>Leer desde captura</h2>
      <p className="suave">
        El archivo se envía a Google (Gemini). En el plan gratis puede usarlo para mejorar sus productos y lo pueden
        revisar personas: quita antes tu nombre y tu saldo. Un PDF de la página completa suele incluirlos.
      </p>
      <label>
        Capturas o PDF (hasta 5)
        <input
          type="file"
          accept="image/png,image/jpeg,image/webp,application/pdf"
          multiple
          onChange={(e) => setArchivos(Array.from(e.target.files ?? []))}
        />
      </label>
      <Aviso texto={error} />
      <button type="button" disabled={ocupado || !archivos.length} onClick={leer}>
        {ocupado ? "Leyendo…" : "Leer"}
      </button>
      {ocupado && <p className="suave">Puede tardar hasta un par de minutos. No cierres la pantalla.</p>}
    </section>
  );
}
