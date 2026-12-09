-- Ruta Segura Bogotá: medición de RNF_01 con el uso real (Supabase -> SQL Editor -> Run).
--
-- tiempo_calculo_ms lo mide el navegador de cada persona (frontend/js/consulta.js) desde que empieza a
-- pedir las celdas de la red hasta que tiene las dos rutas: incluye la descarga de las celdas y el cálculo,
-- en el dispositivo y la conexión reales. Se excluyen las filas de las pruebas automáticas (resultado prueba_*).

-- 1. RNF_01: percentil 95 y porcentaje de consultas en 5 s o menos.
select count(*)                                                            as consultas,
       percentile_cont(0.5)  within group (order by tiempo_calculo_ms)     as mediana_ms,
       percentile_cont(0.95) within group (order by tiempo_calculo_ms)     as p95_ms,
       max(tiempo_calculo_ms)                                              as maximo_ms,
       round(100.0 * avg((tiempo_calculo_ms <= 5000)::int), 1)             as porcentaje_hasta_5s,
       min(fecha)                                                          as desde,
       max(fecha)                                                          as hasta
  from public.consulta
 where tiempo_calculo_ms is not null
   and resultado not like 'prueba%';

-- 2. Por distancia de la ruta más corta (los viajes largos descargan más celdas).
select case when distancia_corta_m < 2000 then '1. menos de 2 km'
            when distancia_corta_m < 5000 then '2. de 2 a 5 km'
            when distancia_corta_m < 10000 then '3. de 5 a 10 km'
            else '4. 10 km o más' end                                      as tramo,
       count(*)                                                            as consultas,
       percentile_cont(0.95) within group (order by tiempo_calculo_ms)     as p95_ms,
       round(100.0 * avg((tiempo_calculo_ms <= 5000)::int), 1)             as porcentaje_hasta_5s
  from public.consulta
 where tiempo_calculo_ms is not null and distancia_corta_m is not null
   and resultado not like 'prueba%'
 group by 1 order by 1;

-- 3. Según el origen de los datos: base de datos (supabase, por la API) o archivos de respaldo.
--    Filas anteriores a 2026-12-09 no tienen origen (sin_dato): entonces la web siempre usaba los archivos.
select coalesce(fuente_datos, 'sin_dato')                                  as origen,
       count(*)                                                            as consultas,
       percentile_cont(0.95) within group (order by tiempo_calculo_ms)     as p95_ms,
       round(100.0 * avg((tiempo_calculo_ms <= 5000)::int), 1)             as porcentaje_hasta_5s
  from public.consulta
 where tiempo_calculo_ms is not null
   and resultado not like 'prueba%'
 group by 1 order by 1;

-- 4. Cómo terminan las consultas (HU_08, HU_09).
select resultado, count(*) as consultas
  from public.consulta
 where resultado not like 'prueba%'
 group by 1 order by 2 desc;

-- 5. (Opcional) Borrar las filas de las pruebas automáticas cuando ya no se necesiten.
-- delete from public.consulta where resultado like 'prueba%';
