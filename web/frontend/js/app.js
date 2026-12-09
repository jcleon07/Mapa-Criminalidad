// Punto de entrada de Ruta Segura Bogotá: carga los datos, crea los servicios y conecta la interfaz.
//
// Organización de js/ (cada módulo es independiente, RNF_09):
//   dominio/    cálculos puros y probados: geometría, riesgo y rutas (no tocan la página)
//   servicios/  comunicación: archivos de datos, API del backend y registro anónimo
//   interfaz/   lo que se ve: mapa, panel, mensajes, periodo, resultado, leyenda, «Acerca de»
//   estado.js   estado compartido;  consulta.js  flujo de una consulta;  app.js  arranque

import { aplicarPeriodo, borrarPuntos, fijarPunto, invertirPuntos } from './consulta.js';
import { IndiceDeSectores } from './dominio/geo.js';
import { estado, servicios } from './estado.js';
import { conectarAcerca, llenarAcerca } from './interfaz/acerca.js';
import { conectarBusqueda, limpiarBusqueda } from './interfaz/busqueda.js';
import { conectarTema, seguirModoDeEntrada } from './interfaz/apariencia.js';
import { $ } from './interfaz/dom.js';
import { conectarLeyenda } from './interfaz/leyenda.js';
import { cargarLeaflet, Mapa } from './interfaz/mapa.js';
import { actualizarGuia, cargando, guia } from './interfaz/mensajes.js';
import { conectarPanel } from './interfaz/panel.js';
import { conectarPeriodo, llenarPeriodo, mostrarPeriodo, periodoPorDefecto } from './interfaz/periodo.js';
import { conectarSecciones, resumirSeccion } from './interfaz/secciones.js';
import { elegirActivo, mostrarCoberturaParcial } from './interfaz/trayecto.js';
import { baseDeLaApi } from './servicios/api.js';
import { cargarConfig, FuenteDeDatos, Red } from './servicios/carga.js';
import { LimiteDeConsultas, RegistroAnonimo } from './servicios/registro.js';

function conectarEventos() {
  $('elegir-origen').addEventListener('click', () => elegirActivo('origen'));
  $('elegir-destino').addEventListener('click', () => elegirActivo('destino'));
  const centro = $('usar-centro');
  centro.addEventListener('click', () => {
    const { lat, lon } = servicios.mapa.centro();
    fijarPunto(estado.activo, lat, lon);
  });
  for (const evento of ['focus', 'mouseenter']) centro.addEventListener(evento, () => $('zona-mapa').classList.add('con-mira'));
  for (const evento of ['blur', 'mouseleave']) centro.addEventListener(evento, () => $('zona-mapa').classList.remove('con-mira'));
  $('invertir').addEventListener('click', invertirPuntos);
  $('borrar').addEventListener('click', () => {
    borrarPuntos();
    limpiarBusqueda();
  });
  conectarBusqueda();
  conectarPeriodo(aplicarPeriodo);
  $('ver-calor').addEventListener('change', (evento) => {
    servicios.mapa.mostrarCalor(evento.target.checked);
    resumirSeccion('calor', evento.target.checked ? 'Visible' : 'Oculto');
    $('leyenda-calor').hidden = !evento.target.checked;
  });
  conectarAcerca();
  window.addEventListener('resize', () => servicios.mapa.redimensionar());
}

async function iniciar() {
  seguirModoDeEntrada();
  conectarTema();
  conectarPanel();
  conectarSecciones();
  let L;
  try {
    estado.config = await cargarConfig();
    L = await cargarLeaflet();
  } catch {
    cargando('No pudimos cargar el mapa. Revisa tu conexión a internet y recarga la página.', true);
    guia('No se pudo cargar el mapa.');
    return;
  }
  const { config } = estado;
  servicios.limite = new LimiteDeConsultas(config.limite_solicitudes_por_minuto);
  servicios.datos = new FuenteDeDatos(config, baseDeLaApi(config));
  servicios.registro = new RegistroAnonimo(servicios.limite, baseDeLaApi(config), () => servicios.datos.origen);
  servicios.registro.despertar(); // sin await: el servidor despierta mientras la persona usa el mapa
  servicios.mapa = new Mapa(L, $('mapa'), config, {
    alClic: (lat, lon) => fijarPunto(estado.activo, lat, lon),
    alFijarEnCentro: (tipo) => {
      const { lat, lon } = servicios.mapa.centro();
      fijarPunto(tipo ?? estado.activo, lat, lon);
    },
    alFallarTeselas: () => cargando('El mapa de fondo no está cargando. Puedes seguir usando el mapa de calor y las rutas.', true),
  });
  conectarLeyenda();

  try {
    const base = await servicios.datos.cargarBase();   // de la base de datos, o de los archivos si la API no responde
    estado.sectores = base.sectores.sectores;
    estado.descarga = base.sectores;
    estado.hurtos = base.hurtos;
  } catch {
    cargando('Faltan los datos del prototipo. Ejecuta "python iniciar.py" en la carpeta del proyecto y recarga la página.', true);
    guia('Faltan los datos de riesgo.');
    return;
  }
  estado.indice = new IndiceDeSectores(estado.sectores);
  try {
    estado.red = await Red.abrir(servicios.datos);
    mostrarCoberturaParcial();
  } catch {
    estado.red = null;
  }
  llenarPeriodo();
  periodoPorDefecto();
  mostrarPeriodo();
  conectarEventos();
  aplicarPeriodo();
  llenarAcerca();
  cargando('');
  actualizarGuia();
}

iniciar();
