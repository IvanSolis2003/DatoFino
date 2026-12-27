const ANCHO_MAXIMO = 1200;

export type Imagen = { tipo: "image/jpeg"; datos: string; vista: string; ancho: number; alto: number };

export async function reducir(archivo: File): Promise<Imagen> {
  const original = await createImageBitmap(archivo).catch(() => {
    throw new Error(`${archivo.name} no se pudo abrir como imagen`);
  });
  const escala = Math.min(1, ANCHO_MAXIMO / original.width);
  const lienzo = document.createElement("canvas");
  lienzo.width = Math.round(original.width * escala);
  lienzo.height = Math.round(original.height * escala);
  lienzo.getContext("2d")?.drawImage(original, 0, 0, lienzo.width, lienzo.height);
  original.close();
  const vista = lienzo.toDataURL("image/jpeg", 0.85);
  return { tipo: "image/jpeg", datos: vista.split(",")[1], vista, ancho: lienzo.width, alto: lienzo.height };
}
