ALTER TABLE competitions ADD COLUMN clave_cuotas text UNIQUE;

UPDATE competitions c SET clave_cuotas = v.clave
FROM (VALUES
    ('Chile', 'Primera División', 'soccer_chile_campeonato'),
    ('España', 'La Liga', 'soccer_spain_la_liga'),
    ('Inglaterra', 'Premier League', 'soccer_epl'),
    ('Italia', 'Serie A', 'soccer_italy_serie_a'),
    ('Francia', 'Ligue 1', 'soccer_france_ligue_one'),
    ('Alemania', 'Bundesliga', 'soccer_germany_bundesliga'),
    ('Europa', 'Champions League', 'soccer_uefa_champs_league'),
    ('Europa', 'Europa League', 'soccer_uefa_europa_league'),
    ('Europa', 'Conference League', 'soccer_uefa_europa_conference_league'),
    ('Argentina', 'Liga Profesional', 'soccer_argentina_primera_division'),
    ('Brasil', 'Serie A', 'soccer_brazil_campeonato'),
    ('Sudamérica', 'Copa Libertadores', 'soccer_conmebol_copa_libertadores'),
    ('Sudamérica', 'Copa Sudamericana', 'soccer_conmebol_copa_sudamericana'),
    ('México', 'Liga MX', 'soccer_mexico_ligamx'),
    ('Estados Unidos', 'MLS', 'soccer_usa_mls'),
    ('Sudamérica', 'Eliminatorias', 'soccer_fifa_world_cup_qualifiers_south_america'),
    ('Europa', 'Eliminatorias', 'soccer_fifa_world_cup_qualifiers_europe'),
    ('Sudamérica', 'Copa América', 'soccer_conmebol_copa_america'),
    ('Europa', 'Eurocopa', 'soccer_uefa_european_championship'),
    ('Mundo', 'Mundial', 'soccer_fifa_world_cup'),
    ('Europa', 'Nations League', 'soccer_uefa_nations_league')
) AS v (pais, nombre, clave)
WHERE c.pais = v.pais AND c.nombre = v.nombre;

ALTER TABLE matches ADD COLUMN id_externo text UNIQUE;

CREATE INDEX market_odds_match_idx ON market_odds (match_id, capturado_en);
