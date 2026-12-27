"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const ENLACES = [
  { ruta: "/cartillas/nueva", texto: "Nueva" },
  { ruta: "/partidos", texto: "Partidos" },
  { ruta: "/historial", texto: "Historial" },
  { ruta: "/ajustes", texto: "Ajustes" },
];

export function Navegacion() {
  const actual = usePathname();
  if (actual === "/ingresar") return null;
  return (
    <nav aria-label="Principal">
      {ENLACES.map((enlace) => (
        <Link key={enlace.ruta} href={enlace.ruta} aria-current={actual.startsWith(enlace.ruta) ? "page" : undefined}>
          {enlace.texto}
        </Link>
      ))}
    </nav>
  );
}
