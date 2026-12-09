-- Ruta Segura Bogotá: esquema de la base de datos (Supabase, PostgreSQL).
--
-- Única tabla real del sistema: consulta (HU_02e, registro anónimo de cada consulta).
-- Las demás entidades del diagrama entidad-relación del Hito 2 (barrio, nodo_vial, segmento_vial,
-- fuente_corte, reporte_fuente_barrio, estadistica_hurto_barrio) son arquitectura objetivo:
-- hoy son archivos JSON que genera el ETL y publica el frontend.
--
-- Privacidad (RNF_02): no hay columnas para coordenadas, direcciones, IP ni identificadores de la persona.
-- Seguridad: seguridad por filas (RLS) activada y sin políticas, y sin permisos para los roles públicos
-- (anon y authenticated, que usa la clave publicable). Solo el servidor escribe, con la clave secreta
-- (rol service_role), que guarda en una variable de entorno de Render.
--
-- Cómo usarlo: Supabase -> SQL Editor -> pegar este archivo -> Run. Se puede ejecutar más de una vez.

create table if not exists public.consulta (
  id                      bigint generated always as identity primary key,
  fecha                   timestamptz not null default date_trunc('minute', now()),   -- al minuto, no al segundo
  periodo_desde           text check (periodo_desde ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'),
  periodo_hasta           text check (periodo_hasta ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'),
  franja                  text check (franja ~ '^[A-Za-z0-9_-]{1,20}$'),
  nivel                   text check (nivel ~ '^[A-Za-z0-9_-]{1,20}$'),
  distancia_corta_m       integer check (distancia_corta_m between 0 and 10000000),
  riesgo_corta            integer check (riesgo_corta between 0 and 10000000),
  distancia_alternativa_m integer check (distancia_alternativa_m between 0 and 10000000),
  riesgo_alternativa      integer check (riesgo_alternativa between 0 and 10000000),
  tiempo_calculo_ms       integer check (tiempo_calculo_ms between 0 and 10000000),
  resultado               text not null check (resultado ~ '^[A-Za-z0-9_-]{1,40}$'),
  fuente_datos            text check (fuente_datos in ('supabase', 'archivos'))
);

-- Columna agregada al integrar las tablas del mapa (2026-12-09). En una base creada antes, la agrega aquí.
alter table public.consulta add column if not exists fuente_datos text
  check (fuente_datos in ('supabase', 'archivos'));

comment on table public.consulta is
  'Registro anónimo de cada consulta de rutas (HU_02e). Sin coordenadas, direcciones ni IP (RNF_02).';
comment on column public.consulta.fecha is 'Momento de la consulta, truncado al minuto (UTC).';
comment on column public.consulta.periodo_desde is 'Primer mes del periodo elegido (AAAA-MM).';
comment on column public.consulta.periodo_hasta is 'Último mes del periodo elegido (AAAA-MM).';
comment on column public.consulta.franja is 'Franja horaria elegida (dia o noche).';
comment on column public.consulta.nivel is 'Nivel de aversión al riesgo usado para la ruta alternativa.';
comment on column public.consulta.distancia_corta_m is 'Distancia de la ruta más corta, en metros.';
comment on column public.consulta.riesgo_corta is 'Exposición R(P) de la ruta más corta.';
comment on column public.consulta.distancia_alternativa_m is 'Distancia de la ruta de menor exposición, en metros.';
comment on column public.consulta.riesgo_alternativa is 'Exposición R(P) de la ruta de menor exposición.';
comment on column public.consulta.tiempo_calculo_ms is 'Tiempo que tardó el navegador en calcular las rutas (RNF_01).';
comment on column public.consulta.fuente_datos is 'De dónde cargó la web los datos del mapa: supabase (API) o archivos (respaldo).';
comment on column public.consulta.resultado is 'ok, sin_alternativa, alternativa_excede_tope o el tipo de error (error_*).';

-- Índice para consultar por fecha (informes y medición de RNF_01 por periodo).
create index if not exists consulta_fecha_idx on public.consulta (fecha);

-- Seguridad por filas: activada y sin políticas = nadie accede con la clave publicable.
alter table public.consulta enable row level security;

-- Además, ningún permiso para los roles públicos (la documentación de Supabase recomienda revocarlos).
revoke all on table public.consulta from anon, authenticated;

-- El servidor (service_role) solo necesita insertar. La lectura se hace desde el panel de Supabase.
revoke all on table public.consulta from service_role;
grant insert on table public.consulta to service_role;
grant usage on sequence public.consulta_id_seq to service_role;   -- por si la columna id lo requiere

-- Comprobación: debe mostrar rls_activada = true y solo service_role con INSERT.
select c.relrowsecurity as rls_activada,
       (select string_agg(grantee || ':' || privilege_type, ', ' order by grantee)
          from information_schema.role_table_grants
         where table_schema = 'public' and table_name = 'consulta'
           and grantee in ('anon', 'authenticated', 'service_role')) as permisos
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
 where n.nspname = 'public' and c.relname = 'consulta';
