import { pedirConEspera } from './api.js';

const ESPERA_DESPERTAR_MS = 90000;
const ESPERA_ENVIO_MS = 10000;
const MAXIMO_PENDIENTES = 20;

export class LimiteDeConsultas {
  constructor(maximo, ventanaMs = 60000) {
    this.maximo = maximo;
    this.ventanaMs = ventanaMs;
    this.marcas = [];
    this.bloqueadoHasta = 0;
  }

  permitir(ahora = Date.now()) {
    if (ahora < this.bloqueadoHasta) return false;
    this.marcas = this.marcas.filter((marca) => ahora - marca < this.ventanaMs);
    if (this.marcas.length >= this.maximo) return false;
    this.marcas.push(ahora);
    return true;
  }

  bloquear(segundos, ahora = Date.now()) {
    this.bloqueadoHasta = ahora + segundos * 1000;
  }
}

const CAMPOS = ['periodo_desde', 'periodo_hasta', 'franja', 'nivel', 'distancia_corta_m', 'riesgo_corta',
  'distancia_alternativa_m', 'riesgo_alternativa', 'tiempo_calculo_ms', 'resultado', 'fuente_datos'];

export class RegistroAnonimo {
  constructor(limite, base = 'api/', origenDeDatos = () => null) {
    this.limite = limite;
    this.base = base;
    this.origenDeDatos = origenDeDatos;
    this.entradas = [];
    this.pendientes = [];
    this.estado = 'despertando';
  }

  async despertar(esperaMs = ESPERA_DESPERTAR_MS) {
    try {
      const respuesta = await pedirConEspera(`${this.base}salud`, { cache: 'no-store' }, esperaMs);
      this.estado = respuesta.ok ? 'disponible' : 'sin_servidor';
    } catch {
      this.estado = 'sin_servidor';
    }
    const pendientes = this.pendientes.splice(0);
    if (this.estado === 'disponible') for (const entrada of pendientes) await this.enviar(entrada);
    return this.estado;
  }

  async guardar(datos) {
    const entrada = {};
    for (const campo of CAMPOS) entrada[campo] = datos[campo] ?? null;
    entrada.fuente_datos ??= this.origenDeDatos();
    this.entradas.push(entrada);
    if (this.estado === 'sin_servidor') return;
    if (this.estado === 'despertando') {
      if (this.pendientes.length < MAXIMO_PENDIENTES) this.pendientes.push(entrada);
      return;
    }
    await this.enviar(entrada);
  }

  async enviar(entrada) {
    try {
      const respuesta = await pedirConEspera(`${this.base}consultas`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(entrada),
      }, ESPERA_ENVIO_MS);
      if (respuesta.status === 429) this.limite.bloquear(Number(respuesta.headers.get('Retry-After')) || 30);
      else if ([404, 405, 501].includes(respuesta.status)) this.estado = 'sin_servidor';
    } catch {
      this.estado = 'sin_servidor';
    }
  }
}
