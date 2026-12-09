#!/usr/bin/env bash
# Crea una base local de prueba con la imitación de PostGIS y backend/sql/esquema_mapa.sql.
# Uso: PGHOST=... PGPORT=... PGUSER=postgres bash pruebas/sql/preparar_local.sh   (desde web/)
set -euo pipefail
psql -q -v ON_ERROR_STOP=1 -c "drop database if exists ruta_segura_prueba" -c "create database ruta_segura_prueba"
psql -q -v ON_ERROR_STOP=1 -d ruta_segura_prueba <<'SQL'
do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'anon') then create role anon nologin; end if;
  if not exists (select 1 from pg_roles where rolname = 'authenticated') then create role authenticated nologin; end if;
  if not exists (select 1 from pg_roles where rolname = 'service_role') then create role service_role nologin bypassrls; end if;
end $$;
SQL
psql -q -v ON_ERROR_STOP=1 -d ruta_segura_prueba -f pruebas/sql/imitacion_postgis.sql
# Sin PostGIS no existe la extensión ni los modificadores de tipo geometry(Point, 4326).
sed -e '/^create extension if not exists postgis/d' -e 's/extensions\.geometry([A-Za-z]*, *4326)/extensions.geometry/g' \
  backend/sql/esquema_mapa.sql | psql -q -v ON_ERROR_STOP=1 -d ruta_segura_prueba
psql -q -v ON_ERROR_STOP=1 -d ruta_segura_prueba -f backend/sql/esquema.sql
