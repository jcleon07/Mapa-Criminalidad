// Protección contra abuso (RNF_02) y registro anónimo de consultas (HU_02e).
//
// El registro nunca incluye coordenadas, direcciones ni identificadores de la persona: solo
// el periodo, la franja, el nivel, la distancia y R(P) de las rutas, el tiempo de cálculo y,
// si la consulta falló, el tipo de error. El servidor (scripts/servidor.py) valida los campos
// y no guarda la dirección IP. Sin servidor, el registro queda solo en la memoria de la página.

/** Ventana deslizante: como máximo `maximo` consultas por minuto. */
export class LimiteDeConsultas {
  constructor(maximo, ventanaMs = 60000) {
    this.maximo = maximo;
    this.ventanaMs = ventanaMs;
    this.marcas = [];
    this.bloqueadoHasta = 0;
  }

  /** Devuelve true y cuenta la consulta, o false si se superó el límite. */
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
  'distancia_alternativa_m', 'riesgo_alternativa', 'tiempo_calculo_ms', 'resultado'];

export class RegistroAnonimo {
  constructor(limite) {
    this.limite = limite;
    this.entradas = [];
    this.conServidor = true;
  }

  /** Guarda una consulta. Solo pasan los campos permitidos; cualquier otro dato se descarta. */
  async guardar(datos) {
    const entrada = {};
    for (const campo of CAMPOS) entrada[campo] = datos[campo] ?? null;
    this.entradas.push(entrada);
    if (!this.conServidor) return;
    try {
      const respuesta = await fetch('api/consultas', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(entrada),
      });
      if (respuesta.status === 429) this.limite.bloquear(Number(respuesta.headers.get('Retry-After')) || 30);
      else if (respuesta.status === 404 || respuesta.status === 405 || respuesta.status === 501) this.conServidor = false;
    } catch {
      this.conServidor = false; // sitio estático o sin conexión: el registro queda en memoria
    }
  }
}
