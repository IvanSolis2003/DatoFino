CREATE TABLE bookmakers (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre text NOT NULL UNIQUE,
    pais text NOT NULL,
    moneda text NOT NULL,
    formato_cuota text NOT NULL CHECK (formato_cuota IN ('decimal', 'americana', 'fraccionaria')),
    minimo_selecciones integer NOT NULL DEFAULT 1 CHECK (minimo_selecciones >= 1),
    autorizada_cl text NOT NULL DEFAULT 'sin_confirmar' CHECK (autorizada_cl IN ('si', 'no', 'sin_confirmar')),
    tope_premio numeric(14, 2) CHECK (tope_premio > 0)
);

CREATE TABLE competitions (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre text NOT NULL,
    pais text NOT NULL,
    tipo text NOT NULL CHECK (tipo IN ('liga', 'copa', 'copa_internacional', 'selecciones')),
    etapa integer NOT NULL CHECK (etapa BETWEEN 1 AND 5),
    validada boolean NOT NULL DEFAULT false,
    UNIQUE (nombre, pais)
);

CREATE TABLE competitors (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    deporte text NOT NULL DEFAULT 'futbol',
    nombre text NOT NULL,
    liga text,
    UNIQUE (deporte, nombre)
);

CREATE TABLE competitor_aliases (
    competitor_id integer NOT NULL REFERENCES competitors (id) ON DELETE CASCADE,
    bookmaker_id integer NOT NULL REFERENCES bookmakers (id) ON DELETE CASCADE,
    nombre text NOT NULL,
    PRIMARY KEY (bookmaker_id, nombre)
);

CREATE TABLE matches (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    deporte text NOT NULL DEFAULT 'futbol',
    competition_id integer REFERENCES competitions (id),
    local_id integer NOT NULL REFERENCES competitors (id),
    visita_id integer NOT NULL REFERENCES competitors (id),
    fecha timestamptz NOT NULL,
    marcador text,
    estado text NOT NULL DEFAULT 'programado',
    CHECK (local_id <> visita_id),
    UNIQUE (local_id, visita_id, fecha)
);

CREATE TABLE market_odds (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    match_id integer NOT NULL REFERENCES matches (id) ON DELETE CASCADE,
    fuente text NOT NULL,
    mercado text NOT NULL,
    resultado text NOT NULL,
    linea double precision,
    cuota double precision NOT NULL CHECK (cuota > 1),
    capturado_en timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE injuries (
    match_id integer NOT NULL REFERENCES matches (id) ON DELETE CASCADE,
    competitor_id integer NOT NULL REFERENCES competitors (id),
    jugador text NOT NULL,
    tipo text NOT NULL CHECK (tipo IN ('lesion', 'suspension')),
    detalle text,
    actualizado_en timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (match_id, competitor_id, jugador)
);

CREATE TABLE player_stats (
    match_id integer NOT NULL REFERENCES matches (id) ON DELETE CASCADE,
    jugador text NOT NULL,
    minutos integer,
    goles integer,
    asistencias integer,
    PRIMARY KEY (match_id, jugador)
);

CREATE TABLE team_stats (
    match_id integer NOT NULL REFERENCES matches (id) ON DELETE CASCADE,
    competitor_id integer NOT NULL REFERENCES competitors (id),
    remates integer,
    corners integer,
    tarjetas integer,
    PRIMARY KEY (match_id, competitor_id)
);

CREATE TABLE weather (
    match_id integer PRIMARY KEY REFERENCES matches (id) ON DELETE CASCADE,
    temperatura double precision,
    lluvia double precision,
    viento double precision
);

CREATE TABLE slips (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    bookmaker_id integer NOT NULL REFERENCES bookmakers (id),
    estado text NOT NULL DEFAULT 'borrador' CHECK (estado IN ('borrador', 'confirmada')),
    creado_en timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE slip_images (
    slip_id integer NOT NULL REFERENCES slips (id) ON DELETE CASCADE,
    archivo text NOT NULL,
    orden integer NOT NULL,
    PRIMARY KEY (slip_id, orden)
);

CREATE TABLE selections (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slip_id integer NOT NULL REFERENCES slips (id) ON DELETE CASCADE,
    match_id integer REFERENCES matches (id),
    mercado text NOT NULL,
    pronostico text NOT NULL,
    linea double precision,
    cuota double precision NOT NULL CHECK (cuota > 1),
    confianza_lectura double precision CHECK (confianza_lectura BETWEEN 0 AND 1),
    elegida boolean NOT NULL DEFAULT true
);

CREATE TABLE predictions (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    match_id integer NOT NULL REFERENCES matches (id) ON DELETE CASCADE,
    version_modelo text NOT NULL,
    mercado text NOT NULL,
    resultado text NOT NULL,
    linea double precision,
    probabilidad double precision NOT NULL CHECK (probabilidad BETWEEN 0 AND 1),
    creado_en timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE bets (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slip_id integer NOT NULL REFERENCES slips (id),
    tipo text NOT NULL CHECK (tipo IN ('papel', 'real')),
    monto numeric(14, 2) NOT NULL CHECK (monto > 0),
    moneda text NOT NULL,
    cuota_tomada double precision NOT NULL CHECK (cuota_tomada > 1),
    cuota_cierre double precision CHECK (cuota_cierre > 1),
    resultado text NOT NULL DEFAULT 'pendiente' CHECK (resultado IN ('pendiente', 'ganada', 'perdida', 'anulada')),
    ganancia numeric(14, 2),
    creado_en timestamptz NOT NULL DEFAULT now(),
    resuelto_en timestamptz
);

CREATE TABLE bet_selections (
    bet_id integer NOT NULL REFERENCES bets (id) ON DELETE CASCADE,
    selection_id integer NOT NULL REFERENCES selections (id),
    PRIMARY KEY (bet_id, selection_id)
);

CREATE TABLE user_picks (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    match_id integer NOT NULL REFERENCES matches (id) ON DELETE CASCADE,
    pronostico text NOT NULL,
    creado_en timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE settings (
    id boolean PRIMARY KEY DEFAULT true CHECK (id),
    presupuesto_mensual numeric(14, 2) CHECK (presupuesto_mensual >= 0),
    valor_minimo double precision NOT NULL DEFAULT 1.05 CHECK (valor_minimo >= 1),
    modo_papel boolean NOT NULL DEFAULT true
);

INSERT INTO settings DEFAULT VALUES;

CREATE INDEX ON matches (fecha);
CREATE INDEX ON predictions (match_id, mercado);
CREATE INDEX ON selections (slip_id);
