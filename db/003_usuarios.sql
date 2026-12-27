CREATE TABLE users (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text NOT NULL UNIQUE CHECK (email = lower(email)),
    clave_hash text,
    rol text NOT NULL DEFAULT 'usuario' CHECK (rol IN ('admin', 'usuario')),
    estado text NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'aprobado', 'rechazado')),
    creado_en timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE slips ADD COLUMN user_id integer REFERENCES users (id) ON DELETE CASCADE;

ALTER TABLE settings DROP COLUMN id;
ALTER TABLE settings ADD COLUMN user_id integer UNIQUE REFERENCES users (id) ON DELETE CASCADE;

CREATE INDEX ON slips (user_id);
