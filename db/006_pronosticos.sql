ALTER TABLE selections ADD COLUMN creado_en timestamptz NOT NULL DEFAULT now();
