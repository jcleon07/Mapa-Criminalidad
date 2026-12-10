export function baseDeLaApi(config, ubicacion = globalThis.location) {
  if (ubicacion?.protocol !== 'https:' || !config?.api_publica) return 'api/';
  return `${config.api_publica.replace(/\/+$/, '')}/api/`;
}

export async function pedirConEspera(url, opciones, esperaMs) {
  const control = new AbortController();
  const reloj = setTimeout(() => control.abort(), esperaMs);
  try {
    return await fetch(url, { ...opciones, signal: control.signal });
  } finally {
    clearTimeout(reloj);
  }
}
