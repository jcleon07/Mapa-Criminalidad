// Carga de datos públicos: configuración, sectores, totales de hurtos y celdas de la red peatonal (frontend/datos/).

async function pedirJson(url) {
  const respuesta = await fetch(url, { cache: 'no-cache' });
  if (!respuesta.ok) throw new Error(`${url}: respuesta ${respuesta.status}`);
  return respuesta.json();
}

/** Lee config.json sin las claves de comentario. */
export async function cargarConfig() {
  const config = await pedirJson('config.json');
  return Object.fromEntries(Object.entries(config).filter(([clave]) => !clave.startsWith('_')));
}

/** Sectores catastrales urbanos y totales de hurtos por sector, mes y franja. */
export async function cargarBase() {
  const [sectores, hurtos] = await Promise.all([pedirJson('datos/sectores.json'), pedirJson('datos/hurtos.json')]);
  return { sectores, hurtos };
}

/** Red peatonal repartida en celdas que se cargan solo cuando una consulta las necesita. */
export class Red {
  constructor(indice) {
    this.indice = indice;
    this.cache = new Map();
  }

  static async abrir() {
    return new Red(await pedirJson('datos/red/indice.json'));
  }

  celda(clave) {
    if (!this.cache.has(clave)) {
      const pedido = pedirJson(`datos/red/c_${clave}.json`).catch((error) => {
        this.cache.delete(clave);
        throw error;
      });
      this.cache.set(clave, pedido);
    }
    return this.cache.get(clave);
  }

  celdas(claves) {
    return Promise.all(claves.map((clave) => this.celda(clave)));
  }
}
