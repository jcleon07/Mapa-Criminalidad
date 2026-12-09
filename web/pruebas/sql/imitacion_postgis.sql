-- Imitación mínima de PostGIS para probar backend/sql/esquema_mapa.sql en un PostgreSQL sin PostGIS.
-- La geometría se guarda como GeoJSON (jsonb) y solo existen las funciones que usa el esquema.
-- No reemplaza la prueba en Supabase: la verificación de backend/etl/cargar_supabase.py la hace allá.
create schema if not exists extensions;
create domain extensions.geometry as jsonb;
create function extensions.ST_MakePoint(x double precision, y double precision) returns extensions.geometry
  language sql immutable as $$ select jsonb_build_object('type', 'Point', 'coordinates', jsonb_build_array(x, y))::extensions.geometry $$;
create function extensions.ST_SetSRID(g extensions.geometry, srid integer) returns extensions.geometry
  language sql immutable as $$ select g $$;
create function extensions.ST_GeomFromGeoJSON(texto text) returns extensions.geometry
  language sql immutable as $$ select texto::jsonb::extensions.geometry $$;
create function extensions.ST_AsGeoJSON(g extensions.geometry) returns text
  language sql immutable as $$ select g::text $$;
create function extensions.ST_X(g extensions.geometry) returns double precision
  language sql immutable as $$ select (g -> 'coordinates' ->> 0)::double precision $$;
create function extensions.ST_Y(g extensions.geometry) returns double precision
  language sql immutable as $$ select (g -> 'coordinates' ->> 1)::double precision $$;
-- En Supabase los roles de la API tienen USAGE sobre el esquema extensions.
grant usage on schema extensions to anon, authenticated, service_role;
