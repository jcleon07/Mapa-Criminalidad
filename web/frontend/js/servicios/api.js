// Cliente HTTP de la API del backend (backend/api). Las rutas y sus respuestas están en docs/API.md.

/**
 * Dirección base de la API.
 * - Página servida por http (python iniciar.py, también desde un celular en la misma red): el mismo
 *   servidor local, con ruta relativa.
 * - Página publicada (https): la API publicada en `config.api_publica`.
 */
export function baseDeLaApi(config, ubicacion = globalThis.location) {
  if (ubicacion?.protocol !== 'https:' || !config?.api_publica) return 'api/';
  return `${config.api_publica.replace(/\/+$/, '')}/api/`;
}

/** fetch con tiempo máximo de espera: ninguna llamada a la API puede quedar colgada. */
export async function pedirConEspera(url, opciones, esperaMs) {
  const control = new AbortController();
  const reloj = setTimeout(() => control.abort(), esperaMs);
  try {
    return await fetch(url, { ...opciones, signal: control.signal });
  } finally {
    clearTimeout(reloj);
  }
}
