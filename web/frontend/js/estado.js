// Estado compartido de la interfaz: lo que se cargó, lo que la persona eligió y los servicios creados al iniciar.

export const estado = {
  config: null,
  sectores: null,   // lista de sectores urbanos
  descarga: null,   // datos/sectores.json completo (fuente y fecha de descarga)
  hurtos: null,
  indice: null,     // IndiceDeSectores
  red: null,        // Red peatonal (o null si no se pudo cargar)
  riesgo: null,     // resultado de calcularRiesgo para el periodo y la franja elegidos
  periodo: { desde: '', hasta: '' },
  porDefecto: null, // periodo y franja iniciales, para el botón «Restablecer»
  franja: '',
  activo: 'origen',
  puntos: { origen: null, destino: null },
  resultado: null,
  turno: 0,         // descarta respuestas de consultas anteriores
  grafos: new Map(),
};

/** Se crean en app.js al iniciar. */
export const servicios = {
  mapa: null,       // interfaz/mapa.js
  limite: null,     // LimiteDeConsultas
  registro: null,   // RegistroAnonimo
  datos: null,      // FuenteDeDatos: base de datos (por la API) o archivos de respaldo
};

export function franjaActual() {
  return estado.config.franjas.find((f) => f.id === estado.franja);
}
