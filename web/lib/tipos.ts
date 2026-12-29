export type Usuario = {
  id: number;
  email: string;
  rol: "admin" | "usuario";
  estado: "pendiente" | "aprobado" | "rechazado";
  creado_en: string;
};

export type Formato = "decimal" | "americana" | "fraccionaria";

export type Casa = {
  id: number;
  nombre: string;
  pais: string;
  moneda: string;
  formato_cuota: Formato;
  minimo_selecciones: number;
  autorizada_cl: "si" | "no" | "sin_confirmar";
  tope_premio: number | null;
};

export type Competicion = { id: number; nombre: string; pais: string; etapa: number; validada: boolean };

export type Partido = {
  id: number;
  local: string;
  visita: string;
  fecha: string;
  competicion: string | null;
  pais: string | null;
  validada: boolean;
};

export type Comparada = {
  opciones: {
    mercado: string;
    resultado: string;
    linea: number | null;
    cuota_justa: number | null;
    cuotas: { casa: string; autorizada_cl: Casa["autorizada_cl"]; cuota: number; creado_en: string }[];
  }[];
  margenes: { casa: string; mercado: string; linea: number | null; margen: number; dudoso: boolean }[];
};

export type Seleccion = {
  id: number;
  match_id: number | null;
  mercado: string;
  pronostico: string;
  linea: number | null;
  cuota: number | null;
  elegida: boolean;
  confianza_lectura?: number | null;
  local: string | null;
  visita: string | null;
  fecha: string | null;
};

export type Leida = {
  match_id: number | null;
  mercado: string;
  pronostico: string;
  linea: number | null;
  cuota: string;
  elegida: boolean;
  confianza_lectura: number | null;
  texto: string;
  local_leido: string;
  visita_leida: string;
  avisos: string[];
};

export type Lectura = { casa_leida: string | null; selecciones: Leida[] };

export type Analizada = Seleccion & {
  marcador: string | null;
  acierto: boolean | null;
  probabilidad: number | null;
  valor: number | null;
  implicita: number | null;
  conclusion: string;
  aviso: string | null;
  validada: boolean;
  referencia: { probabilidad: number; cuota_justa: number; casas: number; valor: number | null } | null;
};

export type Conjunta = {
  cuota_total: number | null;
  probabilidad: number;
  cuota_justa: number | null;
  valor: number | null;
};

export type Analisis = {
  advertencia: string | null;
  selecciones: Analizada[];
  margenes: { match_id: number; mercado: string; linea: number | null; margen: number; dudoso: boolean }[];
  combinada: Conjunta | null;
  combinada_motivo: string | null;
  combinada_mercado: Conjunta | null;
};

export type Cartilla = {
  id: number;
  bookmaker_id: number | null;
  estado: "borrador" | "confirmada";
  creado_en: string;
  selecciones: Seleccion[];
  analisis: Analisis | null;
};

export type ResumenCartilla = {
  id: number;
  bookmaker_id: number | null;
  casa: string;
  estado: "borrador" | "confirmada";
  creado_en: string;
  selecciones: number;
};

export type Combinada = {
  selecciones: number[];
  cuota_total: number;
  probabilidad: number;
  valor: number;
  premio: number;
  ganancia: number;
  retorno_esperado: number;
  monto_sugerido: number | null;
};

export type Recomendacion = {
  recomendada: boolean;
  tamano_destacado: number | null;
  mensaje: string | null;
  advertencia: string | null;
  excluidas: { selection_id: number; motivo: string }[];
  propuestas: { tamano: number; mayor_valor: Combinada; mayor_probabilidad: Combinada }[];
};

export type Apuesta = {
  id: number;
  slip_id: number;
  tipo: "papel" | "real";
  monto: number;
  moneda: string;
  cuota_tomada: number;
  cuota_cierre: number | null;
  resultado: "pendiente" | "ganada" | "perdida" | "anulada";
  ganancia: number | null;
  clv: number | null;
  creado_en: string;
};

export type Metricas = Record<
  "papel" | "real",
  {
    apuestas: number;
    resueltas: number;
    apostado: number;
    ganancia: number;
    retorno: number | null;
    clv_promedio: number | null;
  }
> & {
  pronosticos: {
    resueltos: number;
    acertados: number;
    esperados: number | null;
    calibracion: { desde: number; casos: number; predicha: number; observada: number }[];
  };
};

export type Ajustes = {
  presupuesto_mensual: number | null;
  valor_minimo: number;
  modo_papel: boolean;
  presupuesto_restante: number | null;
};
