// Carga de datos: configuración, sectores, totales de hurtos y celdas de la red peatonal.
//
// Los datos salen de la base (Supabase, tablas del modelo del Hito 2) a través de la API, con el
// mismo formato que los archivos de frontend/datos/. Si la API no responde a tiempo (dormida, caída
// o sin datos), se usan esos archivos, que publica el sitio estático: la web siempre puede calcular
// rutas. Una vez que se cae a los archivos, el resto de la sesión los sigue usando.
import { pedirConEspera } from './api.js';

const ESPERA_BASE_MS = 4000;     // sectores, hurtos e índice de la red, al abrir la página
const ESPERA_CELDAS_MS = 5000;   // celdas de un trayecto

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

/**
 * Decide de dónde salen los datos de esta sesión.
 * origen: 'supabase' (base de datos) o 'archivos' (frontend/datos/, ya sea por respaldo o porque la API
 * local los entrega desde archivos). Se envía con cada registro anónimo para medir RNF_01 por origen.
 */
export class FuenteDeDatos {
  constructor(config, baseApi) {
    this.base = config?.datos_desde_api === false ? null : baseApi;
    this.esperaBase = config?.espera_datos_api_ms ?? ESPERA_BASE_MS;
    this.esperaCeldas = config?.espera_celdas_api_ms ?? ESPERA_CELDAS_MS;
    this.origen = this.base ? null : 'archivos';
  }

  get usaApi() {
    return Boolean(this.base);
  }

  /** Deja de usar la API por el resto de la sesión. */
  usarArchivos() {
    this.base = null;
    this.origen = 'archivos';
  }

  async pedirApi(ruta, opciones, esperaMs) {
    const respuesta = await pedirConEspera(`${this.base}${ruta}`, opciones, esperaMs);
    if (!respuesta.ok) throw new Error(`${ruta}: respuesta ${respuesta.status}`);
    const origen = respuesta.headers.get('X-Origen-Datos');
    if (origen !== 'supabase' && origen !== 'archivos') throw new Error(`${ruta}: origen desconocido`);
    const datos = await respuesta.json();
    if (!this.origen || origen === 'archivos') this.origen = origen;
    return datos;
  }

  /** Sectores catastrales y totales de hurtos por sector, mes y franja. */
  async cargarBase() {
    if (this.usaApi) {
      try {
        const [sectores, hurtos] = await Promise.all([
          this.pedirApi('datos/sectores', {}, this.esperaBase),
          this.pedirApi('datos/hurtos', {}, this.esperaBase),
        ]);
        return { sectores, hurtos };
      } catch {
        this.usarArchivos();
      }
    }
    const [sectores, hurtos] = await Promise.all([pedirJson('datos/sectores.json'), pedirJson('datos/hurtos.json')]);
    return { sectores, hurtos };
  }

  /** Índice de la red peatonal. */
  async cargarIndice() {
    if (this.usaApi) {
      try {
        return await this.pedirApi('red/indice', {}, this.esperaBase);
      } catch {
        this.usarArchivos();
      }
    }
    return pedirJson('datos/red/indice.json');
  }

  /** Objeto {clave: celda} con las celdas pedidas; con la API, en una sola solicitud. */
  async traerCeldas(claves) {
    if (this.usaApi) {
      try {
        const celdas = await this.pedirApi('red/celdas', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ claves }),   // en el cuerpo: las celdas dicen por dónde va la ruta
        }, this.esperaCeldas);
        if (claves.every((clave) => celdas[clave])) return celdas;
        throw new Error('faltan celdas');
      } catch {
        this.usarArchivos();
      }
    }
    const lista = await Promise.all(claves.map((clave) => pedirJson(`datos/red/c_${clave}.json`)));
    return Object.fromEntries(claves.map((clave, i) => [clave, lista[i]]));
  }
}

/** Red peatonal repartida en celdas que se cargan solo cuando una consulta las necesita. */
export class Red {
  constructor(indice, fuente) {
    this.indice = indice;
    this.fuente = fuente;
    this.cache = new Map();
  }

  static async abrir(fuente) {
    return new Red(await fuente.cargarIndice(), fuente);
  }

  /** Celdas en el orden pedido. Las que no están en memoria se piden juntas. */
  celdas(claves) {
    const faltan = claves.filter((clave) => !this.cache.has(clave));
    if (faltan.length) {
      const lote = this.fuente.traerCeldas(faltan);
      for (const clave of faltan) {
        this.cache.set(clave, lote.then((celdas) => celdas[clave]).catch((error) => {
          this.cache.delete(clave);
          throw error;
        }));
      }
    }
    return Promise.all(claves.map((clave) => this.cache.get(clave)));
  }
}
