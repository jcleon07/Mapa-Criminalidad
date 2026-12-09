// Diálogo «Acerca de los datos» (HU_14, RNF_03, RNF_04): fuente, cobertura, qué es R, vigencia y privacidad.
import { estado, servicios } from '../estado.js';
import { $, escapar } from './dom.js';
import { decimal, mesLargo, numero, porcentaje, textoFranja } from './formato.js';

export function conectarAcerca() {
  const acerca = $('acerca');
  for (const id of ['abrir-acerca', 'abrir-acerca-2']) {
    $(id).addEventListener('click', () => {
      mostrarOrigen();
      acerca.showModal();
    });
  }
  $('cerrar-acerca').addEventListener('click', () => acerca.close());
  acerca.addEventListener('click', (evento) => {
    if (evento.target === acerca) acerca.close(); // clic en el fondo
  });
}

const ORIGEN = {
  supabase: 'la base de datos del proyecto (Supabase), a través del servidor',
  archivos: 'los archivos publicados con la página (respaldo: el servidor no respondió a tiempo o no usa la base)',
};

/** El origen puede cambiar durante la sesión (si la API deja de responder), por eso se lee al abrir. */
function mostrarOrigen() {
  const origen = $('acerca-origen');
  if (origen) origen.textContent = ORIGEN[servicios.datos?.origen] ?? 'sin datos cargados';
}

export function llenarAcerca() {
  const { hurtos, descarga, red, config } = estado;
  const r = hurtos.resumen;
  const franjas = config.franjas.map(textoFranja).join(' y ');
  const medianoche = r.casos_validos > 0 ? r.casos_a_las_00_00 / r.casos_validos : 0;
  $('acerca-cuerpo').innerHTML = `
    <h3>Fuente de los registros</h3>
    <dl class="ficha-datos">
      <dt>Fuente</dt><dd>${escapar(hurtos.fuente)}</dd>
      <dt>Tipo de delito</dt><dd>${escapar(hurtos.delito)}</dd>
      <dt>Primer mes con registros</dt><dd>${mesLargo(hurtos.primer_mes)}</dd>
      <dt>Último mes con registros</dt><dd>${mesLargo(hurtos.ultimo_mes)}</dd>
      <dt>Fecha de carga</dt><dd>${escapar(hurtos.fecha_carga)}</dd>
    </dl>
    ${hurtos.nota_fuente ? `<p class="destacado">Nota de la fuente: ${escapar(hurtos.nota_fuente)}</p>` : ''}

    <h3>Qué tan completos son</h3>
    <p><strong>${decimal.format(r.porcentaje_emparejado)} % de los casos</strong> (${numero.format(r.casos_emparejados)} de ${numero.format(r.casos_validos)})
      se pudo emparejar con un sector catastral, porque la base registra el barrio por su nombre y no todos los nombres coinciden con un sector.</p>
    <p>Los ${numero.format(r.casos_sin_emparejar)} casos no emparejados <strong>no aparecen en el mapa ni en el cálculo de rutas</strong>.
      Además se excluyeron ${numero.format(r.excluidos_sin_fecha_hora_o_barrio.casos)} casos que no traían fecha, hora o barrio.</p>
    <p>Solo se cuentan hurtos denunciados: muchos hurtos no se denuncian y no están en estas cifras.</p>

    <h3>Qué es el riesgo relativo</h3>
    <p>El riesgo relativo (R) compara los hurtos registrados por metro cuadrado en un sector con el promedio de toda la ciudad
      para el periodo y la franja que elijas. <strong>R = 1 es el promedio de Bogotá</strong>; R = 2 es el doble del promedio y R = 0,5 la mitad.</p>
    <p>En el panel, R se describe así: <em>por debajo del promedio</em> (menos de 2/3), <em>cerca del promedio</em> (de 2/3 a 1,5),
      <em>por encima del promedio</em> (de 1,5 a 3) y <em>muy por encima del promedio</em> (más de 3 veces).</p>
    <p class="destacado">Un sector sin casos registrados <strong>no es necesariamente seguro</strong>: puede tener hurtos sin denunciar
      o registrados con un nombre de barrio que no se pudo emparejar.</p>
    <p>El riesgo de una ruta, R(P), suma los metros de cada tramo multiplicados por el R del sector por el que pasa.
      Es una aproximación para comparar rutas, no una garantía de seguridad.</p>

    <h3>Vigencia</h3>
    <p>Los datos llegan hasta <strong>${mesLargo(hurtos.ultimo_mes)}</strong> y <strong>no describen la situación actual</strong>.
      Las franjas son ${escapar(franjas)}, según la hora de cada registro.
      ${medianoche > 0.03 ? `El ${porcentaje(medianoche)} de los casos figura exactamente a las 00:00, lo que puede corresponder a registros sin hora conocida.` : ''}</p>

    <h3>Fuentes y condiciones de uso</h3>
    <ul>
      <li>Mapa base y red de calles: © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>, licencia ODbL${red?.indice.fecha_osm ? ` (datos del ${escapar(red.indice.fecha_osm.slice(0, 10))})` : ''}.</li>
      <li>Sectores catastrales y localidades: Unidad Administrativa Especial de Catastro Distrital (UAECD), Datos Abiertos Bogotá, licencia Creative Commons Atribución 4.0${descarga.descargado ? ` (descargados el ${escapar(descarga.descargado.slice(0, 10))})` : ''}.</li>
      <li>Hurto a personas: DIJIN, Policía Nacional de Colombia. Cifras sujetas a variación.</li>
      <li>Búsqueda por dirección: <a href="https://nominatim.org/" target="_blank" rel="noopener">Nominatim</a>, con datos de OpenStreetMap.</li>
    </ul>
    <p>En esta sesión, los datos del mapa y de las calles se cargaron desde <span id="acerca-origen"></span>.</p>

    <h3>Privacidad</h3>
    <p>Esta aplicación <strong>no guarda tu origen ni tu destino</strong> y no pide registro. De cada consulta solo queda un registro anónimo
      con el periodo, la franja, la distancia y el riesgo de las rutas y el tiempo de cálculo, sin coordenadas, direcciones ni dirección IP.</p>
    <p>Si buscas una dirección, el texto se envía a Nominatim (OpenStreetMap) para ubicarlo. Lo envía nuestro servidor, así que Nominatim
      no recibe tu dirección IP, y la aplicación <strong>no guarda lo que buscas</strong>.</p>`;
  mostrarOrigen();
}
