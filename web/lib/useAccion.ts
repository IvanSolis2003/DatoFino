"use client";

import { useState } from "react";

export function useAccion() {
  const [error, setError] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  async function ejecutar(accion: () => Promise<void>) {
    setOcupado(true);
    setError(null);
    try {
      await accion();
    } catch (fallo) {
      setError((fallo as Error).message);
    } finally {
      setOcupado(false);
    }
  }

  return { error, ocupado, ejecutar };
}
