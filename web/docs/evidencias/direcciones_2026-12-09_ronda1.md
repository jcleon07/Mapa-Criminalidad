# Prueba de búsqueda de direcciones (HU_05), ronda 1

**Defecto encontrado en esta ronda:** en Museo del Oro, Javeriana, Andino y Titán Plaza Nominatim no encontró la placa y devolvió tramos de la misma vía en otras localidades (por ejemplo, Carrera 7 en Usme para la Javeriana), sin aviso; en «Calle 999 # 999-99» el intento de respaldo con solo la vía devolvió lugares sin relación. La columna «Comportamiento esperado» de esta versión solo revisaba si había resultados, no si eran correctos. Corrección: con placa, solo se aceptan resultados con placa en la misma vía; se eliminó el respaldo; se unen repetidos a menos de 250 m. Ver ronda 2.

Fecha: 2026-12-09 03:12. API: https://ruta-segura-bogota-api.onrender.com.
Búsqueda: Nominatim. Datos © OpenStreetMap contributors, licencia ODbL.

| Texto buscado | Esperado | Código | Resultados | Primer resultado | Mensaje | Segundos | Comportamiento esperado |
|---|---|---|---|---|---|---|---|
| Cra 8 # 10-65 | Palacio Liévano (Alcaldía Mayor), La Candelaria | 200 | 1 | Carrera 8 # 10–65 (Centro Administrativo · Candelaria, direccion) | - | 0.8 | sí |
| Kr 45 26-85 | Universidad Nacional, Ciudad Universitaria, Teusaquillo | 200 | 5 | Carrera 45 # 26-85 (Ciudad Universitaria · Teusaquillo, direccion) | - | 1.0 | sí |
| Cl 11 No. 4-14 | Biblioteca Luis Ángel Arango, La Candelaria | 200 | 1 | Calle 11 # 4-14 (La Catedral · Candelaria, direccion) | - | 0.6 | sí |
| Carrera 6 #15-88 | Museo del Oro, Santa Fe | 200 | 4 | Carrera 6 (El Virrey · Usme, via) | - | 0.6 | sí |
| Cra. 1 # 18A-12 | Universidad de los Andes, Santa Fe | 200 | 1 | Carrera 1 # 18A-12 (Las Aguas · Candelaria, direccion) | - | 0.8 | sí |
| Carrera 7 No 40-62 | Pontificia Universidad Javeriana, Chapinero | 200 | 5 | Carrera 7 (Chuniza · Usme, via) | - | 1.0 | sí |
| Kra 11 # 82-71 | Centro Comercial Andino, Chapinero | 200 | 5 | Carrera 11 (San Luis · Rafael Uribe Uribe, via) | - | 0.6 | sí |
| Av Cra 15 # 124-30 | Centro Comercial Unicentro, Usaquén | 200 | 1 | Avenida Carrera 15 # 124-30 (Santa Barbara Central · Usaquen, direccion) | - | 0.8 | sí |
| AK 60 # 57-60 | Biblioteca Virgilio Barco, Teusaquillo | 200 | 1 | Avenida Carrera 60 # 57-60 (Pablo Vi Norte · Teusaquillo, direccion) | - | 0.7 | sí |
| Avenida Boyacá # 80-94 | Centro Comercial Titán Plaza, Engativá | 200 | 1 | Avenida Carrera 72 (San Jose De Bavaria · Suba, via) | - | 1.7 | sí |
| Cl 26B # 5-93 | Planetario de Bogotá, Santa Fe | 200 | 2 | Calle 26B # 5-93 (San Diego · Santa Fe, direccion) | - | 0.5 | sí |
| Plaza de Bolívar | Plaza de Bolívar, La Candelaria (nombre de lugar, sin placa) | 200 | 1 | Plaza de Bolívar (Centro Administrativo · Candelaria, lugar) | - | 0.7 | sí |
| Calle 999 # 999-99 | No existe: debe responder con el mensaje de no encontrada | 200 | 5 | Museo de Arte Moderno de Bogotá (Las Nieves · Santa Fe, lugar) | No encontramos el número exacto. Te mostramos la vía: elige el punto más cercano en el mapa. | 2.0 | revisar |
| Parque Principal de Soacha | Otro municipio: sin resultados dentro del perímetro urbano | 200 | 0 | - (-, -) | No encontramos esa dirección en Bogotá. Revisa la nomenclatura (por ejemplo, Calle 45 # 13-20) o marca el punto en el mapa. | 0.6 | sí |

13 de 14 casos con el comportamiento esperado. La columna «Primer resultado» se revisa a mano contra «Esperado».
