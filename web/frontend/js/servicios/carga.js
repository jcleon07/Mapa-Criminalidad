import { pedirConEspera } from './api.js';

const ESPERA_BASE_MS = 4000;
const ESPERA_CELDAS_MS = 5000;

async function pedirJson(url) {
  const respuesta = await fetch(url, { cache: 'no-cache' });
  if (!respuesta.ok) throw new Error(`${url}: respuesta ${respuesta.status}`);
  return respuesta.json();
}

export async function cargarConfig() {
  const config = await pedirJson('config.json');
  return Object.fromEntries(Object.entries(config).filter(([clave]) => !clave.startsWith('_')));
}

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

  async traerCeldas(claves) {
    if (this.usaApi) {
      try {
        const celdas = await this.pedirApi('red/celdas', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ claves }),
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

export class Red {
  constructor(indice, fuente) {
    this.indice = indice;
    this.fuente = fuente;
    this.cache = new Map();
  }

  static async abrir(fuente) {
    return new Red(await fuente.cargarIndice(), fuente);
  }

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
