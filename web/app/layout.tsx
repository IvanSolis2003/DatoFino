import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import { Navegacion } from "@/components/Navegacion";

import "./globals.css";

export const metadata: Metadata = {
  title: "DatoFino",
  description: "Análisis de apuestas deportivas de uso personal",
  robots: { index: false, follow: false },
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function Plantilla({ children }: { children: ReactNode }) {
  return (
    <html lang="es-CL">
      <body>
        <main>
          {children}
          <p className="suave">Resultados para el modelo: Football data provided by the Football-Data.org API</p>
        </main>
        <Navegacion />
      </body>
    </html>
  );
}
