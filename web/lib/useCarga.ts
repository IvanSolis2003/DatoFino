"use client";

import { useCallback, useEffect, useState } from "react";

import { pedir } from "@/lib/api";

export function useCarga<T>(ruta: string, metodo = "GET") {
  const [datos, setDatos] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);

  const recargar = useCallback(
    () =>
      pedir<T>(ruta, metodo)
        .then((nuevos) => {
          setDatos(nuevos);
          setError(null);
        })
        .catch((fallo: Error) => setError(fallo.message)),
    [ruta, metodo],
  );

  useEffect(() => {
    recargar();
  }, [recargar]);

  return { datos, error, recargar };
}
