import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

import { API, COOKIE } from "@/lib/servidor";

const SOLO_POR_SESION = ["login", "register", "me/password"];

async function reenviar(pedido: NextRequest, contexto: { params: Promise<{ ruta: string[] }> }) {
  const { ruta } = await contexto.params;
  const simple = ruta.every((parte) => parte && parte !== "." && parte !== ".." && !parte.includes("/"));
  if (!simple || SOLO_POR_SESION.includes(ruta.join("/"))) {
    return NextResponse.json({ detail: "No existe" }, { status: 404 });
  }
  const token = (await cookies()).get(COOKIE)?.value;
  const cabeceras = new Headers();
  if (token) cabeceras.set("Authorization", `Bearer ${token}`);
  const cuerpo = pedido.method === "GET" ? undefined : await pedido.text();
  if (cuerpo) cabeceras.set("Content-Type", "application/json");
  const destino = `${API}/${ruta.map(encodeURIComponent).join("/")}${pedido.nextUrl.search}`;
  const respuesta = await fetch(destino, {
    method: pedido.method,
    headers: cabeceras,
    body: cuerpo || undefined,
    cache: "no-store",
  }).catch(() => null);
  if (!respuesta) return NextResponse.json({ detail: "La API no responde" }, { status: 502 });
  return new NextResponse(await respuesta.text(), {
    status: respuesta.status,
    headers: { "Content-Type": respuesta.headers.get("Content-Type") ?? "application/json" },
  });
}

export { reenviar as GET, reenviar as POST, reenviar as PATCH };
