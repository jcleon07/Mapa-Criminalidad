-- Ruta Segura Bogotá: tablas del mapa en Supabase (PostgreSQL + PostGIS), según el modelo del Hito 2.
--
-- Tablas: fuente_corte, barrio, nodo_vial, segmento_vial y estadistica_hurto_barrio.
-- (reporte_fuente_barrio sigue como arquitectura objetivo: la aplicación no la usa.)
--
-- Las llena backend/etl/cargar_supabase.py con los mismos datos que el ETL publica en
-- frontend/datos/, y la API las lee con las funciones datos_sectores, datos_hurtos, red_indice y
-- red_celdas, que devuelven exactamente el mismo formato JSON que esos archivos. Así el cálculo de
-- rutas del navegador no cambia, y los archivos quedan como respaldo si la API no responde.
--
-- Cambios frente al Hito 2 (ver docs/REGISTRO_CAMBIOS_TEMA_D.md):
--   * estadistica_hurto_barrio lleva el mes en la clave: la aplicación filtra por periodo de meses.
--   * No se guarda indice_riesgo: R depende del periodo y la franja que elige la persona y se
--     calcula en el navegador en cada consulta.
--   * segmento_vial.id_osm_way no es único: una vía de OpenStreetMap se parte en varios tramos.
--   * segmento_vial.id_barrio_vecino: sector vecino cuando el tramo está sobre un límite (HU_02d).
--   * barrio guarda los 1230 sectores catastrales; urbano = false para los 230 sin polígono urbano.
--
-- Seguridad: igual que la tabla consulta. Seguridad por filas activada y sin políticas, sin permisos
-- para anon ni authenticated (clave publicable), y las funciones solo las puede ejecutar el servidor
-- (service_role, clave secreta en Render).
--
-- Cómo usarlo: Supabase -> SQL Editor -> pegar este archivo -> Run. Se puede ejecutar más de una vez.
-- Requiere PostGIS (Supabase -> Database -> Extensions -> postgis, o la primera línea de abajo).

create extension if not exists postgis with schema extensions;

-- ------------------------------------------------------------------ tablas

create table if not exists public.fuente_corte (
  id_fuente                integer primary key,
  nombre_fuente            text not null unique check (nombre_fuente ~ '^[a-z_]{1,30}$'),
  descripcion              text not null,
  fecha_corte              date,
  total_registros_cargados integer check (total_registros_cargados >= 0),
  detalle                  jsonb not null default '{}'::jsonb
);

create table if not exists public.barrio (
  id_barrio           integer primary key check (id_barrio >= 0),
  codigo_barrio       text not null unique check (codigo_barrio ~ '^[0-9]{6}$'),
  nombre_barrio       text not null,
  codigo_localidad    text not null check (codigo_localidad ~ '^([0-9]{2})?$'),   -- vacío en algunos sectores rurales
  localidades_vecinas text[],
  urbano              boolean not null,
  area_m2             integer check (area_m2 >= 0),
  radio_halo_m        integer check (radio_halo_m >= 0),
  centroide           extensions.geometry(Point, 4326),
  geometria_poligono  extensions.geometry(MultiPolygon, 4326),
  check (not urbano or (centroide is not null and geometria_poligono is not null and area_m2 is not null))
);

create table if not exists public.nodo_vial (
  id_nodo         bigint primary key check (id_nodo >= 0),
  id_osm_nodo     bigint unique,
  geometria_punto extensions.geometry(Point, 4326) not null,
  celda           text not null check (celda ~ '^-?[0-9]{1,5}_-?[0-9]{1,6}$')
);

create table if not exists public.segmento_vial (
  id_segmento          bigint primary key check (id_segmento >= 0),
  id_osm_way           bigint,
  nombre_calle         text,
  longitud_metros      numeric(10, 1) not null check (longitud_metros > 0),
  tiempo_base_segundos numeric(10, 1) not null check (tiempo_base_segundos >= 0),
  geometria_linea      extensions.geometry(LineString, 4326) not null,
  id_barrio            integer references public.barrio (id_barrio),
  id_barrio_vecino     integer references public.barrio (id_barrio),
  id_nodo_origen       bigint not null references public.nodo_vial (id_nodo),
  id_nodo_destino      bigint not null references public.nodo_vial (id_nodo)
);

create table if not exists public.estadistica_hurto_barrio (
  id_barrio      integer not null references public.barrio (id_barrio),
  franja_horaria text not null check (franja_horaria ~ '^[A-Za-z0-9_-]{1,20}$'),
  mes            text not null check (mes ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'),
  conteo_hechos  numeric not null check (conteo_hechos > 0),   -- puede ser fraccionario: un caso de un nombre de barrio compartido se reparte por área
  primary key (id_barrio, franja_horaria, mes)
);

create index if not exists nodo_vial_celda_idx on public.nodo_vial (celda);
create index if not exists segmento_vial_origen_idx on public.segmento_vial (id_nodo_origen);
create index if not exists segmento_vial_destino_idx on public.segmento_vial (id_nodo_destino);
create index if not exists segmento_vial_barrio_idx on public.segmento_vial (id_barrio);

comment on table public.fuente_corte is 'Corte de cada fuente de datos (catastro, osm, dijin) con sus metadatos.';
comment on table public.barrio is 'Sectores catastrales (UAECD). id_barrio es la posición en la lista de sectores urbanos.';
comment on table public.nodo_vial is 'Nodos de la red peatonal (OpenStreetMap). celda = fila_columna de la rejilla de la red.';
comment on table public.segmento_vial is 'Tramos de la red peatonal entre cruces, con el sector de su punto medio (HU_02d).';
comment on table public.estadistica_hurto_barrio is 'Hurtos a personas por sector, franja y mes (DIJIN). Solo meses con casos.';
comment on column public.segmento_vial.id_barrio_vecino is 'Sector vecino si el tramo está sobre un límite; se usa el mayor R.';
comment on column public.estadistica_hurto_barrio.mes is 'Mes AAAA-MM. Cambio frente al Hito 2: la aplicación filtra por periodo.';

-- ------------------------------------------------------------------ seguridad

alter table public.fuente_corte enable row level security;
alter table public.barrio enable row level security;
alter table public.nodo_vial enable row level security;
alter table public.segmento_vial enable row level security;
alter table public.estadistica_hurto_barrio enable row level security;

revoke all on table public.fuente_corte, public.barrio, public.nodo_vial, public.segmento_vial,
  public.estadistica_hurto_barrio from anon, authenticated, service_role;
grant select, insert, truncate on table public.fuente_corte, public.barrio, public.nodo_vial,
  public.segmento_vial, public.estadistica_hurto_barrio to service_role;

-- ------------------------------------------------------------------ lectura (la usa la API)

-- Mismo contenido que frontend/datos/sectores.json.
create or replace function public.datos_sectores() returns json
language sql stable set search_path = public, extensions as $$
  select json_build_object(
    'fuente', f.descripcion,
    'descargado', f.detalle -> 'descargado',
    'area_ciudad_m2', f.detalle -> 'area_ciudad_m2',
    'localidades', f.detalle -> 'localidades',
    'sectores', (
      select coalesce(json_agg(json_strip_nulls(json_build_object(
               'c', b.codigo_barrio, 'n', b.nombre_barrio, 'l', b.codigo_localidad,
               'v', to_json(b.localidades_vecinas),
               'x', ST_X(b.centroide), 'y', ST_Y(b.centroide), 'a', b.area_m2, 'r', b.radio_halo_m,
               'p', (select json_agg(
                        (select json_agg(
                                  (select json_agg(v.c order by pt.k, v.j)
                                     from json_array_elements(anillo.a) with ordinality pt(par, k)
                                     cross join lateral (values (0, pt.par -> 0), (1, pt.par -> 1)) v(j, c))
                                  order by anillo.n)
                           from json_array_elements(pol.p) with ordinality anillo(a, n))
                        order by pol.m)
                       from json_array_elements(ST_AsGeoJSON(b.geometria_poligono)::json -> 'coordinates')
                            with ordinality pol(p, m))))
             order by b.id_barrio), '[]'::json)
        from barrio b where b.urbano),
    'otros', (
      select coalesce(json_agg(json_strip_nulls(json_build_object(
               'c', b.codigo_barrio, 'n', b.nombre_barrio, 'l', b.codigo_localidad,
               'v', to_json(b.localidades_vecinas))) order by b.id_barrio), '[]'::json)
        from barrio b where not b.urbano))
  from fuente_corte f where f.nombre_fuente = 'catastro';
$$;

-- Mismo contenido que frontend/datos/hurtos.json: metadatos del corte + serie mensual por sector y franja.
create or replace function public.datos_hurtos() returns json
language sql stable set search_path = public, extensions as $$
  with f as (select detalle from fuente_corte where nombre_fuente = 'dijin'),
  meses as (select m, k from f, jsonb_array_elements_text(f.detalle -> 'meses') with ordinality t(m, k)),
  franjas as (select fr ->> 'id' as id from f, jsonb_array_elements(f.detalle -> 'franjas') fr)
  select (f.detalle || jsonb_build_object('sectores', coalesce((
    select jsonb_object_agg(b.codigo_barrio, (
             select jsonb_object_agg(fr.id, (
                      select jsonb_agg(coalesce(e.conteo_hechos, 0) order by me.k)
                        from meses me
                        left join estadistica_hurto_barrio e
                          on e.id_barrio = b.id_barrio and e.franja_horaria = fr.id and e.mes = me.m))
               from franjas fr))
      from barrio b
     where exists (select 1 from estadistica_hurto_barrio x where x.id_barrio = b.id_barrio)), '{}'::jsonb)))::json
  from f;
$$;

-- Mismo contenido que frontend/datos/red/indice.json; los conteos salen de las tablas.
-- Los nodos de cada celda tienen números consecutivos (b .. b + n - 1), así que los tramos de una celda se
-- cuentan por rango en el índice de id_nodo_origen, sin cruzar tablas (el cruce superaba el tiempo máximo
-- por consulta de Supabase). Si los números no fueran consecutivos, la verificación de la carga lo detecta.
create or replace function public.red_indice() returns json
language sql stable set search_path = public, extensions as $$
  with nodos as (select celda, min(id_nodo) as base, count(*) as cuantos from nodo_vial group by celda),
  tramos as (select count(*) as total,
                    count(*) filter (where id_barrio is null) as sin_sector,
                    count(*) filter (where id_barrio_vecino is not null) as en_limite
               from segmento_vial)
  select (f.detalle || jsonb_build_object(
    'nodos', (select coalesce(sum(cuantos), 0) from nodos),
    'tramos', t.total,
    'tramos_sin_sector', t.sin_sector,
    'tramos_en_limite', t.en_limite,
    'sectores', (select count(*) from barrio where urbano),
    'celdas', coalesce((
      select jsonb_object_agg(n.celda, jsonb_build_array(n.base, n.cuantos, (
               select count(*) from segmento_vial s
                where s.id_nodo_origen between n.base and n.base + n.cuantos - 1)))
        from nodos n), '{}'::jsonb)))::json
  from fuente_corte f cross join tramos t where f.nombre_fuente = 'osm';
$$;

-- Celdas pedidas de la red, en el formato de frontend/datos/red/c_{fila}_{columna}.json:
--   b: primer nodo de la celda; y, x: microgrados relativos a lat0, lon0; u: origen relativo a b;
--   v: destino (número global); l: decímetros; s, t: sector y sector vecino (-1 si no hay);
--   g: puntos intermedios [lat, lon, ...] relativos, o 0 si el tramo es recto.
-- La API pide pocas celdas por llamada (8) para no acercarse al tiempo máximo por consulta.
create or replace function public.red_celdas(claves text[]) returns json
language sql stable set search_path = public, extensions as $$
  with paso as (select (detalle ->> 'celda_grados')::numeric as p from fuente_corte where nombre_fuente = 'osm'),
  pedidas as (
    select distinct c as clave, split_part(c, '_', 1)::int as fila, split_part(c, '_', 2)::int as col
      from unnest(claves) as c
     where c ~ '^-?[0-9]{1,5}_-?[0-9]{1,6}$'),
  celdas as (
    select pe.clave, round(pe.fila * pa.p * 1000000)::bigint as lat0, round(pe.col * pa.p * 1000000)::bigint as lon0
      from pedidas pe cross join paso pa
     where exists (select 1 from nodo_vial n where n.celda = pe.clave))
  select coalesce(json_object_agg(c.clave, (
    select json_build_object(
             'b', nb.b, 'lat0', c.lat0, 'lon0', c.lon0, 'y', nb.y, 'x', nb.x,
             'u', coalesce(tr.u, '[]'::json), 'v', coalesce(tr.v, '[]'::json), 'l', coalesce(tr.l, '[]'::json),
             's', coalesce(tr.s, '[]'::json), 't', coalesce(tr.t, '[]'::json), 'g', coalesce(tr.g, '[]'::json))
      from (select min(n.id_nodo) as b, max(n.id_nodo) as ultimo,
                   json_agg(round(ST_Y(n.geometria_punto) * 1000000)::bigint - c.lat0 order by n.id_nodo) as y,
                   json_agg(round(ST_X(n.geometria_punto) * 1000000)::bigint - c.lon0 order by n.id_nodo) as x
              from nodo_vial n where n.celda = c.clave) nb
      left join lateral (
        select json_agg(t.id_nodo_origen - nb.b order by t.id_segmento) as u,
               json_agg(t.id_nodo_destino order by t.id_segmento) as v,
               json_agg((t.longitud_metros * 10)::bigint order by t.id_segmento) as l,
               json_agg(coalesce(t.id_barrio, -1) order by t.id_segmento) as s,
               json_agg(coalesce(t.id_barrio_vecino, -1) order by t.id_segmento) as t,
               json_agg(gi.g order by t.id_segmento) as g
          from segmento_vial t
          cross join lateral (select ST_AsGeoJSON(t.geometria_linea)::json -> 'coordinates' as co) gj
          cross join lateral (
            select coalesce((
              select json_agg(w.n order by p.k, w.j)
                from json_array_elements(gj.co) with ordinality p(pt, k)
                cross join lateral (values (0, ((p.pt ->> 1)::numeric * 1000000)::bigint - c.lat0),
                                           (1, ((p.pt ->> 0)::numeric * 1000000)::bigint - c.lon0)) w(j, n)
               where p.k > 1 and p.k < json_array_length(gj.co)), '0'::json) as g) gi
         where t.id_nodo_origen between nb.b and nb.ultimo) tr on true)), '{}'::json)
  from celdas c;
$$;

-- ------------------------------------------------------------------ carga (la usa cargar_supabase.py)

create or replace function public.vaciar_datos_mapa() returns void
language sql set search_path = public, extensions as $$
  truncate table segmento_vial, estadistica_hurto_barrio, nodo_vial, barrio, fuente_corte;
$$;

create or replace function public.cargar_fuentes(filas json) returns integer
language sql set search_path = public, extensions as $$
  with f as (
    insert into fuente_corte (id_fuente, nombre_fuente, descripcion, fecha_corte, total_registros_cargados, detalle)
    select id_fuente, nombre_fuente, descripcion, fecha_corte, total_registros_cargados, detalle
      from json_to_recordset(filas) as t(id_fuente integer, nombre_fuente text, descripcion text, fecha_corte date,
                                         total_registros_cargados integer, detalle jsonb)
    returning 1)
  select count(*)::integer from f;
$$;

create or replace function public.cargar_barrios(filas json) returns integer
language sql set search_path = public, extensions as $$
  with f as (
    insert into barrio (id_barrio, codigo_barrio, nombre_barrio, codigo_localidad, localidades_vecinas, urbano,
                        area_m2, radio_halo_m, centroide, geometria_poligono)
    select id_barrio, codigo_barrio, nombre_barrio, codigo_localidad, localidades_vecinas, urbano, area_m2, radio_halo_m,
           case when lon is null then null else ST_SetSRID(ST_MakePoint(lon, lat), 4326) end,
           case when poligono is null then null else ST_SetSRID(ST_GeomFromGeoJSON(poligono::text), 4326) end
      from json_to_recordset(filas) as t(id_barrio integer, codigo_barrio text, nombre_barrio text, codigo_localidad text,
                                         localidades_vecinas text[], urbano boolean, area_m2 integer, radio_halo_m integer,
                                         lon double precision, lat double precision, poligono json)
    returning 1)
  select count(*)::integer from f;
$$;

create or replace function public.cargar_nodos(filas json) returns integer
language sql set search_path = public, extensions as $$
  with f as (
    insert into nodo_vial (id_nodo, id_osm_nodo, geometria_punto, celda)
    select id_nodo, id_osm_nodo, ST_SetSRID(ST_MakePoint(lon, lat), 4326), celda
      from json_to_recordset(filas) as t(id_nodo bigint, id_osm_nodo bigint, lon double precision,
                                         lat double precision, celda text)
    returning 1)
  select count(*)::integer from f;
$$;

create or replace function public.cargar_segmentos(filas json) returns integer
language sql set search_path = public, extensions as $$
  with f as (
    insert into segmento_vial (id_segmento, id_osm_way, nombre_calle, longitud_metros, tiempo_base_segundos,
                               geometria_linea, id_barrio, id_barrio_vecino, id_nodo_origen, id_nodo_destino)
    select id_segmento, id_osm_way, nombre_calle, longitud_metros, tiempo_base_segundos,
           ST_SetSRID(ST_GeomFromGeoJSON(linea::text), 4326), id_barrio, id_barrio_vecino, id_nodo_origen, id_nodo_destino
      from json_to_recordset(filas) as t(id_segmento bigint, id_osm_way bigint, nombre_calle text,
                                         longitud_metros numeric, tiempo_base_segundos numeric, linea json,
                                         id_barrio integer, id_barrio_vecino integer,
                                         id_nodo_origen bigint, id_nodo_destino bigint)
    returning 1)
  select count(*)::integer from f;
$$;

create or replace function public.cargar_estadisticas(filas json) returns integer
language sql set search_path = public, extensions as $$
  with f as (
    insert into estadistica_hurto_barrio (id_barrio, franja_horaria, mes, conteo_hechos)
    select id_barrio, franja_horaria, mes, conteo_hechos
      from json_to_recordset(filas) as t(id_barrio integer, franja_horaria text, mes text, conteo_hechos numeric)
    returning 1)
  select count(*)::integer from f;
$$;

-- Actualiza las estadísticas del planificador después de una carga (sin ellas PostgreSQL planea las
-- consultas como si las tablas estuvieran vacías). SECURITY DEFINER: ANALYZE exige ser dueño de la tabla.
create or replace function public.analizar_datos_mapa() returns void
language plpgsql security definer set search_path = public as $$
begin
  analyze public.fuente_corte, public.barrio, public.nodo_vial, public.segmento_vial, public.estadistica_hurto_barrio;
end $$;

-- Espacio que ocupa cada tabla (con índices). Lo muestra cargar_supabase.py al terminar.
create or replace function public.espacio_datos_mapa() returns json
language sql stable set search_path = public, extensions as $$
  select json_object_agg(relname, pg_total_relation_size(c.oid))
    from pg_class c join pg_namespace n on n.oid = c.relnamespace
   where n.nspname = 'public'
     and relname in ('fuente_corte', 'barrio', 'nodo_vial', 'segmento_vial', 'estadistica_hurto_barrio', 'consulta');
$$;

-- Búsqueda por dirección (HU_05) cuando OpenStreetMap no tiene la placa: «Calle 39G Sur # 68G-64» se ubica en
-- el cruce de la Calle 39G Sur con la Carrera 68G, buscando los nodos que comparten tramos con los dos nombres.
-- clave_via normaliza los nombres igual que la API: minúsculas, sin tildes y solo letras y números
-- («Calle 39 G Sur» -> «calle39gsur»).
create or replace function public.clave_via(nombre text) returns text
language sql immutable parallel safe set search_path = public as $$
  select regexp_replace(translate(lower(nombre), 'áéíóúüñ', 'aeiouun'), '[^a-z0-9]', '', 'g');
$$;

create index if not exists segmento_vial_clave_via_idx on public.segmento_vial (public.clave_via(nombre_calle));

create or replace function public.buscar_cruce(vias text[], cruces text[]) returns json
language sql stable set search_path = public, extensions as $$
  with tramos_via as (
    select nombre_calle, id_nodo_origen, id_nodo_destino from segmento_vial where clave_via(nombre_calle) = any (vias)
  ), tramos_cruce as (
    select nombre_calle, id_nodo_origen, id_nodo_destino from segmento_vial where clave_via(nombre_calle) = any (cruces)
  ), nodos_via as (
    select id_nodo_origen as id_nodo, nombre_calle from tramos_via
    union select id_nodo_destino, nombre_calle from tramos_via
  ), nodos_cruce as (
    select id_nodo_origen as id_nodo, nombre_calle from tramos_cruce
    union select id_nodo_destino, nombre_calle from tramos_cruce
  ), comunes as (
    select distinct on (v.id_nodo) v.id_nodo, v.nombre_calle as via, c.nombre_calle as cruce
      from nodos_via v join nodos_cruce c using (id_nodo)
     order by v.id_nodo
     limit 20
  )
  select coalesce(json_agg(json_build_object(
           'via', k.via, 'cruce', k.cruce,
           'lat', round(ST_Y(n.geometria_punto)::numeric, 6), 'lon', round(ST_X(n.geometria_punto)::numeric, 6))
         order by k.id_nodo), '[]'::json)
    from comunes k join nodo_vial n using (id_nodo);
$$;

-- Solo el servidor ejecuta estas funciones (PostgreSQL da EXECUTE a PUBLIC por defecto).
do $$
declare f text;
begin
  foreach f in array array[
    'datos_sectores()', 'datos_hurtos()', 'red_indice()', 'red_celdas(text[])', 'vaciar_datos_mapa()',
    'cargar_fuentes(json)', 'cargar_barrios(json)', 'cargar_nodos(json)', 'cargar_segmentos(json)',
    'cargar_estadisticas(json)', 'espacio_datos_mapa()', 'analizar_datos_mapa()', 'clave_via(text)',
    'buscar_cruce(text[], text[])']
  loop
    execute format('revoke all on function public.%s from public, anon, authenticated', f);
    execute format('grant execute on function public.%s to service_role', f);
  end loop;
end $$;

-- Comprobación: rls_activada = true en las cinco tablas y solo service_role con permisos.
select c.relname as tabla, c.relrowsecurity as rls_activada,
       (select string_agg(distinct grantee || ':' || privilege_type, ', ')
          from information_schema.role_table_grants g
         where g.table_schema = 'public' and g.table_name = c.relname
           and grantee in ('anon', 'authenticated', 'service_role')) as permisos
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
 where n.nspname = 'public'
   and c.relname in ('fuente_corte', 'barrio', 'nodo_vial', 'segmento_vial', 'estadistica_hurto_barrio')
 order by c.relname;
