import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

import { API, COOKIE } from "@/lib/servidor";

const DURACION = 30 * 24 * 60 * 60;

export async function POST(pedido: NextRequest) {
  const { accion, email, clave } = await pedido.json();
  const origen = process.env.DETRAS_DE_PROXY && pedido.headers.get("x-forwarded-for")?.split(",").pop()?.trim();
  const respuesta = await fetch(`${API}/${accion === "registrar" ? "register" : "login"}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(origen ? { "X-Cliente-IP": origen } : {}) },
    body: JSON.stringify({ email, clave }),
  }).catch(() => null);
  if (!respuesta) return NextResponse.json({ detail: "La API no responde" }, { status: 502 });
  const cuerpo = await respuesta.json();
  if (!respuesta.ok) return NextResponse.json(cuerpo, { status: respuesta.status });
  if (cuerpo.token) {
    const protocolo = pedido.headers.get("x-forwarded-proto") ?? pedido.nextUrl.protocol.replace(":", "");
    (await cookies()).set(COOKIE, cuerpo.token, {
      httpOnly: true,
      sameSite: "strict",
      secure: protocolo === "https",
      maxAge: DURACION,
      path: "/",
    });
  }
  return NextResponse.json({ dentro: Boolean(cuerpo.token) });
}

export async function DELETE() {
  (await cookies()).delete(COOKIE);
  return NextResponse.json({ dentro: false });
}
