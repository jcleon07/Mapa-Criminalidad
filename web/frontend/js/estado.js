export const estado = {
  config: null,
  sectores: null,
  descarga: null,
  hurtos: null,
  indice: null,
  red: null,
  riesgo: null,
  periodo: { desde: '', hasta: '' },
  porDefecto: null,
  franja: '',
  activo: 'origen',
  puntos: { origen: null, destino: null },
  resultado: null,
  turno: 0,
  grafos: new Map(),
};

export const servicios = {
  mapa: null,
  limite: null,
  registro: null,
  datos: null,
};

export function franjaActual() {
  return estado.config.franjas.find((f) => f.id === estado.franja);
}
