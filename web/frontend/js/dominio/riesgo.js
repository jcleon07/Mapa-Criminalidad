export function rangoDeMeses(meses, desde, hasta) {
  const i0 = meses.indexOf(desde);
  const i1 = meses.indexOf(hasta);
  if (i0 < 0 || i1 < 0) throw new RangeError('El periodo está fuera del rango de la base cargada.');
  if (i0 > i1) throw new RangeError('El mes inicial no puede ser posterior al mes final.');
  return [i0, i1];
}

function sumar(serie, i0, i1) {
  let total = 0;
  for (let i = i0; i <= i1; i++) total += serie[i];
  return total;
}

export function percentil(valores, p) {
  if (valores.length === 0) return 0;
  const orden = [...valores].sort((a, b) => a - b);
  const posicion = ((orden.length - 1) * p) / 100;
  const abajo = Math.floor(posicion);
  const arriba = Math.ceil(posicion);
  return orden[abajo] + (orden[arriba] - orden[abajo]) * (posicion - abajo);
}

export function calcularRiesgo(sectores, hurtos, { desde, hasta, franja, percentilReferencia = 95 }) {
  const [i0, i1] = rangoDeMeses(hurtos.meses, desde, hasta);
  if (!hurtos.totales[franja]) throw new RangeError('La franja no existe en la base cargada.');
  const casos = new Float64Array(sectores.length);
  let casosCiudad = 0;
  let areaCiudad = 0;
  sectores.forEach((sector, i) => {
    const serie = hurtos.sectores[sector.c];
    casos[i] = serie ? sumar(serie[franja], i0, i1) : 0;
    casosCiudad += casos[i];
    areaCiudad += sector.a;
  });
  const densidadCiudad = areaCiudad > 0 ? casosCiudad / areaCiudad : 0;
  const R = new Float64Array(sectores.length);
  const positivos = [];
  let maximo = 0;
  sectores.forEach((sector, i) => {
    R[i] = densidadCiudad > 0 && sector.a > 0 ? casos[i] / sector.a / densidadCiudad : 0;
    if (R[i] > 0) positivos.push(R[i]);
    if (R[i] > maximo) maximo = R[i];
  });
  return {
    R,
    casos,
    casosCiudad,
    areaCiudad,
    densidadCiudad,
    maximo,
    referencia: percentil(positivos, percentilReferencia),
    totalRegistrado: sumar(hurtos.totales[franja], i0, i1),
    desde,
    hasta,
    franja,
  };
}

export function intensidad(R, referencia) {
  if (!(R > 0) || !(referencia > 0)) return 0;
  return Math.min(1, R / referencia);
}

export function riesgoDeTramo(R, sector, vecino) {
  if (sector < 0) return 1;
  return vecino >= 0 ? Math.max(R[sector], R[vecino]) : R[sector];
}

export function etiquetaDeRiesgo(R) {
  if (!(R > 0)) return 'sin hurtos registrados';
  if (R < 2 / 3) return 'por debajo del promedio';
  if (R <= 1.5) return 'cerca del promedio';
  if (R <= 3) return 'por encima del promedio';
  return 'muy por encima del promedio';
}

export function franjaDeMinuto(minuto, franjas) {
  const minutos = (texto) => {
    const [h, m] = texto.split(':').map(Number);
    return h * 60 + m;
  };
  for (const franja of franjas) {
    const desde = minutos(franja.desde);
    const hasta = minutos(franja.hasta);
    const dentro = desde <= hasta ? minuto >= desde && minuto <= hasta : minuto >= desde || minuto <= hasta;
    if (dentro) return franja.id;
  }
  return franjas[franjas.length - 1].id;
}
