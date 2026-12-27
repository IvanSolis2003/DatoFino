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
      if (archivos.length > 5) throw new Error("Sube 5 imágenes como máximo");
      const imagenes = await Promise.all(archivos.map(reducir));
      const lectura = await pedir<Lectura>("captures/read", "POST", {
        bookmaker_id: casaId,
        imagenes: imagenes.map(({ tipo, datos }) => ({ tipo, datos })),
      });
      if (!lectura.selecciones.length) throw new Error("No se encontraron cuotas en las imágenes");
      alLeer(lectura, imagenes);
    });
  }

  return (
    <section className="tarjeta">
      <h2>Leer desde captura</h2>
      <p className="suave">
        La imagen se envía a Google (Gemini). En el plan gratis puede usarla para mejorar sus productos y la pueden
        revisar personas: recorta antes tu nombre y tu saldo.
      </p>
      <label>
        Capturas (hasta 5)
        <input
          type="file"
          accept="image/png,image/jpeg,image/webp"
          multiple
          onChange={(e) => setArchivos(Array.from(e.target.files ?? []))}
        />
      </label>
      <Aviso texto={error} />
      <button type="button" disabled={ocupado || !archivos.length} onClick={leer}>
        {ocupado ? "Leyendo…" : "Leer capturas"}
      </button>
      {ocupado && <p className="suave">Puede tardar hasta un par de minutos. No cierres la pantalla.</p>}
    </section>
  );
}
