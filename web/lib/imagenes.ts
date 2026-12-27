const ANCHO_MAXIMO = 1200;
const PESO_MAXIMO_PDF = 4_000_000;
const PDF = "application/pdf";

export type Imagen = { datos: string; vista: string } & (
  | { tipo: "image/jpeg"; ancho: number; alto: number }
  | { tipo: typeof PDF }
);

function enBase64(archivo: File): Promise<string> {
  return new Promise((resolver, rechazar) => {
    const lector = new FileReader();
    lector.onload = () => resolver(String(lector.result).split(",")[1]);
    lector.onerror = () => rechazar(new Error(`${archivo.name} no se pudo leer`));
    lector.readAsDataURL(archivo);
  });
}

export async function reducir(archivo: File): Promise<Imagen> {
  if (archivo.type === PDF) {
    if (archivo.size > PESO_MAXIMO_PDF) throw new Error(`${archivo.name} pesa demasiado: máximo 4 MB`);
    return { tipo: PDF, datos: await enBase64(archivo), vista: URL.createObjectURL(archivo) };
  }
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
