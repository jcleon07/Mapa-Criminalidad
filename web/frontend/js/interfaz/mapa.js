import { intensidad } from '../dominio/riesgo.js';

const LEAFLET_LOCAL = 'vendor/leaflet/leaflet.js';
const LEAFLET_CDN = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js';
const COLOR_CORTA = '#8C857A';
const COLOR_ALTERNATIVA = '#3FA66F';
const CONTORNO = '#FFFFFF';
const menosMovimiento = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const ROTACION_CDN = [
  'https://cdn.jsdelivr.net/npm/leaflet-rotate@0.2.8/dist/leaflet-rotate.js',
  'https://unpkg.com/leaflet-rotate@0.2.8/dist/leaflet-rotate.js',
];
const ROTACION_INTEGRIDAD = 'sha384-MtIdllebpZyms2pw9K3YJl8BEqrKNQCdSFAySjeglab6z2PkeFdF4Lb9cDsnxQuG';
const PASO_GIRO = 15;
const PAN_INICIAL = 260;
const PAN_MAXIMO = 900;
const GIRO_POR_SEGUNDO = 75;
const FLECHAS = { arrowleft: [-1, 0], arrowright: [1, 0], arrowup: [0, -1], arrowdown: [0, 1] };
const GIROS = { q: -1, e: 1 };

function cargarScript(src, integridad = null) {
  return new Promise((resolver, rechazar) => {
    const script = document.createElement('script');
    script.src = src;
    if (integridad) {
      script.integrity = integridad;
      script.crossOrigin = 'anonymous';
    }
    script.onload = resolver;
    script.onerror = () => rechazar(new Error('No se pudo cargar ' + src));
    document.head.appendChild(script);
  });
}

export async function cargarLeaflet() {
  if (!window.L) {
    try {
      await cargarScript(LEAFLET_LOCAL);
    } catch {
      await cargarScript(LEAFLET_CDN);
    }
  }
  if (!window.L.Map.prototype.setBearing) {
    for (const src of ROTACION_CDN) {
      try {
        await Promise.race([
          cargarScript(src, ROTACION_INTEGRIDAD),
          new Promise((_, rechazar) => setTimeout(() => rechazar(new Error('tiempo agotado')), 5000)),
        ]);
        if (window.L.Map.prototype.setBearing) break;
      } catch {}
    }
  }
  return window.L;
}

const aPares = (linea) => {
  const pares = [];
  for (let i = 0; i < linea.length; i += 2) pares.push([linea[i], linea[i + 1]]);
  return pares;
};

export class Mapa {
  constructor(L, contenedor, config, manejadores) {
    const opciones = config.mapa;
    this.L = L;
    this.puedeGirar = typeof L.Map.prototype.setBearing === 'function';
    this.mapa = L.map(contenedor, {
      rotate: this.puedeGirar,
      bearing: 0,
      rotateControl: false,
      touchRotate: this.puedeGirar,
      shiftKeyRotate: this.puedeGirar,
      center: opciones.centro,
      zoom: opciones.zoom,
      minZoom: opciones.zoom_minimo,
      maxZoom: opciones.zoom_maximo,
      maxBounds: opciones.limites,
      maxBoundsViscosity: 0.8,
      keyboardPanDelta: 120,
      zoomControl: false,
      zoomAnimation: !menosMovimiento(),
      fadeAnimation: !menosMovimiento(),
    });
    L.control.zoom({ zoomInTitle: 'Acercar', zoomOutTitle: 'Alejar' }).addTo(this.mapa);
    this.mapa.attributionControl.setPrefix('<a href="https://leafletjs.com" target="_blank" rel="noopener">Leaflet</a>');
    const teselas = L.tileLayer(opciones.teselas, {
      maxZoom: opciones.zoom_maximo,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors',
    }).addTo(this.mapa);
    const angosta = window.matchMedia('(max-width: 480px)').matches;
    if (angosta) this.mapa.attributionControl.setPrefix(false);
    this.mapa.attributionControl.addAttribution(angosta ? 'UAECD' : 'Catastro Distrital (UAECD)');
    this.mapa.attributionControl.addAttribution(angosta ? 'DIJIN' : 'DIJIN, Policía Nacional');
    let fallos = 0;
    teselas.on('tileerror', () => {
      fallos += 1;
      if (fallos === 8) manejadores.alFallarTeselas?.();
    });

    const panelQueGira = this.mapa._rotatePane || undefined;
    this.mapa.createPane('calor', panelQueGira).style.zIndex = 350;
    this.mapa.getPane('calor').style.pointerEvents = 'none';
    this.mapa.createPane('rutas', panelQueGira).style.zIndex = 450;
    this.mapa.getPane('rutas').style.pointerEvents = 'none';
    this.pintorCalor = L.svg({ pane: 'calor', padding: 0.4 });
    this.pintorRutas = L.svg({ pane: 'rutas', padding: 0.4 });
    this.capaCalor = L.layerGroup().addTo(this.mapa);
    this.capaRutas = L.layerGroup().addTo(this.mapa);
    this.halos = null;
    this.marcadores = {};

    this.mapa.on('click', (evento) => manejadores.alClic(evento.latlng.lat, evento.latlng.lng));
    contenedor.addEventListener('keydown', (evento) => {
      if (evento.target !== contenedor || evento.ctrlKey || evento.metaKey || evento.altKey) return;
      const tecla = evento.key.toLowerCase();
      if (tecla === 'o') manejadores.alFijarEnCentro('origen');
      else if (tecla === 'd') manejadores.alFijarEnCentro('destino');
      else if (tecla === 'enter') manejadores.alFijarEnCentro(null);
      else if (tecla === 'n' && this.puedeGirar) this.norte();
      else return;
      evento.preventDefault();
    });
    this.conectarTecladoContinuo(contenedor);
    if (this.puedeGirar) this.controlDeGiro();
  }

  conectarTecladoContinuo(contenedor) {
    this.teclas = new Set();
    this.animacion = null;
    contenedor.addEventListener('keydown', (evento) => {
      if (evento.target !== contenedor || evento.ctrlKey || evento.metaKey || evento.altKey) return;
      const tecla = evento.key.toLowerCase();
      const esGiro = tecla in GIROS && this.puedeGirar;
      if (!(tecla in FLECHAS) && !esGiro) return;
      evento.preventDefault();
      evento.stopImmediatePropagation();
      this.teclas.add(tecla);
      if (!this.animacion) this.animarTeclado();
    }, true);
    contenedor.addEventListener('keyup', (evento) => this.teclas.delete(evento.key.toLowerCase()), true);
    contenedor.addEventListener('blur', () => this.teclas.clear());
  }

  animarTeclado() {
    let anterior = performance.now();
    const inicio = anterior;
    const paso = (ahora) => {
      if (this.teclas.size === 0) {
        this.animacion = null;
        return;
      }
      const dt = Math.min(0.05, (ahora - anterior) / 1000);
      anterior = ahora;
      const velocidad = Math.min(PAN_MAXIMO, PAN_INICIAL + (PAN_MAXIMO - PAN_INICIAL) * ((ahora - inicio) / 1000));
      let dx = 0;
      let dy = 0;
      let giro = 0;
      for (const tecla of this.teclas) {
        if (FLECHAS[tecla]) {
          dx += FLECHAS[tecla][0];
          dy += FLECHAS[tecla][1];
        } else if (GIROS[tecla]) giro += GIROS[tecla];
      }
      if (dx || dy) this.mapa.panBy([dx * velocidad * dt, dy * velocidad * dt], { animate: false });
      if (giro) this.mapa.setBearing(this.mapa.getBearing() + giro * GIRO_POR_SEGUNDO * dt);
      this.animacion = requestAnimationFrame(paso);
    };
    this.animacion = requestAnimationFrame(paso);
  }

  controlDeGiro() {
    const L = this.L;
    const mapa = this;
    const Giro = L.Control.extend({
      options: { position: 'topleft' },
      onAdd() {
        const barra = L.DomUtil.create('div', 'leaflet-bar control-giro');
        barra.setAttribute('role', 'group');
        barra.setAttribute('aria-label', 'Rotación del mapa');
        const boton = (clase, titulo, svg, accion) => {
          const b = L.DomUtil.create('button', clase, barra);
          b.type = 'button';
          b.title = titulo;
          b.setAttribute('aria-label', titulo);
          b.innerHTML = svg;
          L.DomEvent.on(b, 'click', (evento) => {
            L.DomEvent.preventDefault(evento);
            accion();
          });
          return b;
        };
        const icono = (trazo) => `<svg class="icono" viewBox="0 0 24 24" aria-hidden="true" focusable="false">${trazo}</svg>`;
        boton('girar-izquierda', 'Girar a la izquierda (Q)', icono('<path d="M4.5 9.5A8 8 0 1 1 4 14"/><path d="M4 4.5v5h5"/>'), () => mapa.girar(-PASO_GIRO));
        mapa.brujula = boton('brujula', 'Orientar al norte (N)',
          '<svg class="icono-brujula" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path class="aguja-norte" d="M12 3.5l3.2 8.5h-6.4z"/><path class="aguja-sur" d="M12 20.5l-3.2-8.5h6.4z"/></svg>',
          () => mapa.norte());
        boton('girar-derecha', 'Girar a la derecha (E)', icono('<path d="M19.5 9.5A8 8 0 1 0 20 14"/><path d="M20 4.5v5h-5"/>'), () => mapa.girar(PASO_GIRO));
        L.DomEvent.disableClickPropagation(barra);
        L.DomEvent.disableScrollPropagation(barra);
        return barra;
      },
    });
    new Giro().addTo(this.mapa);
    this.mapa.on('rotate', () => this.actualizarBrujula());
    this.actualizarBrujula();
  }

  girar(grados) {
    if (this.puedeGirar) this.mapa.setBearing(this.mapa.getBearing() + grados);
  }

  norte() {
    if (this.puedeGirar) this.mapa.setBearing(0);
  }

  actualizarBrujula() {
    if (!this.brujula) return;
    const rumbo = ((Math.round(this.mapa.getBearing()) % 360) + 360) % 360;
    this.brujula.querySelector('svg').style.transform = `rotate(${-rumbo}deg)`;
    this.brujula.classList.toggle('girado', rumbo !== 0);
    const titulo = rumbo === 0 ? 'El mapa ya apunta al norte' : `Orientar al norte (N). Giro actual: ${rumbo}°`;
    this.brujula.title = titulo;
    this.brujula.setAttribute('aria-label', titulo);
  }

  centro() {
    const centro = this.mapa.getCenter();
    return { lat: centro.lat, lon: centro.lng };
  }

  irA(lat, lon) {
    if (this.mapa.getBounds().pad(-0.15).contains([lat, lon])) return;
    this.mapa.setView([lat, lon], Math.max(this.mapa.getZoom(), 15));
  }

  redimensionar() {
    this.mapa.invalidateSize();
  }

  actualizarCalor(sectores, riesgo) {
    const L = this.L;
    if (!this.halos) {
      this.halos = sectores.map((sector) => L.circle([sector.y, sector.x], {
        radius: sector.r, renderer: this.pintorCalor, stroke: false, fill: true,
        fillColor: 'url(#halo-1)', fillOpacity: 0, interactive: false,
      }).addTo(this.capaCalor));
    }
    sectores.forEach((sector, i) => {
      const t = intensidad(riesgo.R[i], riesgo.referencia);
      const halo = this.halos[i];
      if (t <= 0) {
        halo.setStyle({ fillOpacity: 0 });
        return;
      }
      const nivel = Math.min(5, 1 + Math.floor(t * 5));
      halo.setRadius(sector.r * (0.95 + 0.45 * t));
      halo.setStyle({ fillColor: `url(#halo-${nivel})`, fillOpacity: 0.22 + 0.5 * t });
    });
  }

  mostrarCalor(visible) {
    if (visible) this.capaCalor.addTo(this.mapa);
    else this.capaCalor.remove();
  }

  ponerPunto(tipo, lat, lon) {
    const L = this.L;
    this.quitarPunto(tipo);
    const letra = tipo === 'origen' ? 'A' : 'B';
    this.marcadores[tipo] = L.marker([lat, lon], {
      icon: L.divIcon({
        className: 'marcador',
        html: `<span class="ficha ficha-${tipo}">${letra}</span>`,
        iconSize: [36, 36],
        iconAnchor: [18, 18],
      }),
      interactive: false,
      keyboard: false,
      zIndexOffset: tipo === 'origen' ? 100 : 200,
    }).addTo(this.mapa);
  }

  quitarPunto(tipo) {
    if (this.marcadores[tipo]) {
      this.marcadores[tipo].remove();
      delete this.marcadores[tipo];
    }
  }

  dibujarRutas(corta, alternativa, libre = {}) {
    const L = this.L;
    this.capaRutas.clearLayers();
    const base = { renderer: this.pintorRutas, interactive: false, lineJoin: 'round' };
    const lineas = [corta, alternativa].filter(Boolean).map((ruta) => aPares(ruta.linea));
    const halo = (pares, weight) =>
      L.polyline(pares, { ...base, color: CONTORNO, weight, opacity: 0.95, lineCap: 'round', className: 'ruta-halo' }).addTo(this.capaRutas);
    halo(lineas[0], 10);
    L.polyline(lineas[0], { ...base, color: COLOR_CORTA, weight: 5, opacity: 1, dashArray: '8 9', lineCap: 'round', className: 'ruta-corta' }).addTo(this.capaRutas);
    if (lineas[1]) {
      halo(lineas[1], 13);
      L.polyline(lineas[1], { ...base, color: COLOR_ALTERNATIVA, weight: 7, opacity: 1, lineCap: 'round', className: 'ruta-segura' }).addTo(this.capaRutas);
    }
    this.mapa.fitBounds(L.latLngBounds(lineas.flat()), {
      paddingTopLeft: [40 + (libre.izquierda || 0), 40 + (libre.arriba || 0)],
      paddingBottomRight: [40 + (libre.derecha || 0), 40 + (libre.abajo || 0)],
      maxZoom: 17,
      animate: !menosMovimiento(),
    });
  }

  limpiarRutas() {
    this.capaRutas.clearLayers();
  }

  mostrarCobertura(segmentos) {
    this.L.polyline(segmentos, {
      renderer: this.pintorRutas, interactive: false, color: '#6B675F', weight: 2.5, opacity: 0.9, dashArray: '2 7', lineCap: 'round', className: 'ruta-cobertura',
    }).addTo(this.mapa);
  }
}
