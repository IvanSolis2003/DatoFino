import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

import { API, COOKIE } from "@/lib/servidor";

const DURACION = 30 * 24 * 60 * 60;

export async function POST(pedido: NextRequest) {
  const respuesta = await fetch(`${API}/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: await pedido.text(),
  }).catch(() => null);
  if (!respuesta) return NextResponse.json({ detail: "La API no responde" }, { status: 502 });
  const cuerpo = await respuesta.json();
  if (!respuesta.ok) return NextResponse.json(cuerpo, { status: respuesta.status });
  const protocolo = pedido.headers.get("x-forwarded-proto") ?? pedido.nextUrl.protocol.replace(":", "");
  (await cookies()).set(COOKIE, cuerpo.token, {
    httpOnly: true,
    sameSite: "strict",
    secure: protocolo === "https",
    maxAge: DURACION,
    path: "/",
  });
  return NextResponse.json({ estado: "ok" });
}

export async function DELETE() {
  (await cookies()).delete(COOKIE);
  return NextResponse.json({ estado: "ok" });
}
