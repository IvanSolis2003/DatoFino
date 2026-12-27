export function Aviso({ texto, tipo = "error" }: { texto: string | null; tipo?: "error" | "alerta" | "info" }) {
  if (!texto) return null;
  return (
    <p className={`aviso ${tipo}`} role={tipo === "error" ? "alert" : "status"}>
      {texto}
    </p>
  );
}
