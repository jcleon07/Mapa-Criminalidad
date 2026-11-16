// Mapa con Leaflet y teselas de OpenStreetMap (HU_01), halos de riesgo (HU_03),
// marcadores de origen y destino (HU_04) y líneas de las rutas (HU_06).

import { intensidad } from './riesgo.js';

const LEAFLET_LOCAL = 'vendor/leaflet/leaflet.js';
const LEAFLET_CDN = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js';
// DESIGN.md: gris = secundario (la ruta más corta), terracota = importante (la de menor exposición).
// Estos colores son el respaldo: el CSS (.ruta-*) los reemplaza según el tema claro u oscuro.
// Las dos llevan un contorno negro para separarse de los halos de riesgo y del mapa claro.
const COLOR_CORTA = '#8C857A';
const COLOR_ALTERNATIVA = '#E07A4F';
const CONTORNO = '#FFFFFF';   // halo claro que separa la ruta del mapa
const menosMovimiento = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function cargarScript(src) {
  return new Promise((resolver, rechazar) => {
    const script = document.createElement('script');
    script.src = src;
    script.onload = resolver;
    script.onerror = () => rechazar(new Error('No se pudo cargar ' + src));
    document.head.appendChild(script);
  });
}

/** Carga Leaflet de la copia local y, si no está, del CDN. */
export async function cargarLeaflet() {
  if (!window.L) {
    try {
      await cargarScript(LEAFLET_LOCAL);
    } catch {
      await cargarScript(LEAFLET_CDN);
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
  /**
   * @param manejadores { alClic(lat, lon), alFijarEnCentro(tipo), alFallarTeselas() }
   */
  constructor(L, contenedor, config, manejadores) {
    const opciones = config.mapa;
    this.L = L;
    this.mapa = L.map(contenedor, {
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
    // Botones de zoom con nombres en español (los de Leaflet vienen en inglés).
    L.control.zoom({ zoomInTitle: 'Acercar', zoomOutTitle: 'Alejar' }).addTo(this.mapa);
    this.mapa.attributionControl.setPrefix('<a href="https://leafletjs.com" target="_blank" rel="noopener">Leaflet</a>');
    const teselas = L.tileLayer(opciones.teselas, {
      maxZoom: opciones.zoom_maximo,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors',
    }).addTo(this.mapa);
    // En pantallas angostas la atribución se abrevia para no tapar el mapa; el detalle está en "Acerca de los datos".
    const angosta = window.matchMedia('(max-width: 480px)').matches;
    if (angosta) this.mapa.attributionControl.setPrefix(false);
    this.mapa.attributionControl.addAttribution(angosta ? 'UAECD' : 'Catastro Distrital (UAECD)');
    this.mapa.attributionControl.addAttribution(angosta ? 'DIJIN' : 'DIJIN, Policía Nacional');
    let fallos = 0;
    teselas.on('tileerror', () => {
      fallos += 1;
      if (fallos === 8) manejadores.alFallarTeselas?.();
    });

    // Orden de las capas: teselas < halos de riesgo < rutas < marcadores.
    this.mapa.createPane('calor').style.zIndex = 350;
    this.mapa.getPane('calor').style.pointerEvents = 'none';
    this.mapa.createPane('rutas').style.zIndex = 450;
    this.mapa.getPane('rutas').style.pointerEvents = 'none';
    this.pintorCalor = L.svg({ pane: 'calor', padding: 0.4 });
    this.pintorRutas = L.svg({ pane: 'rutas', padding: 0.4 });
    this.capaCalor = L.layerGroup().addTo(this.mapa);
    this.capaRutas = L.layerGroup().addTo(this.mapa);
    this.halos = null;
    this.marcadores = {};

    this.mapa.on('click', (evento) => manejadores.alClic(evento.latlng.lat, evento.latlng.lng));
    // Alternativa de teclado al clic: O y D fijan el origen y el destino en el centro del mapa.
    contenedor.addEventListener('keydown', (evento) => {
      if (evento.target !== contenedor || evento.ctrlKey || evento.metaKey || evento.altKey) return;
      const tecla = evento.key.toLowerCase();
      if (tecla === 'o') manejadores.alFijarEnCentro('origen');
      else if (tecla === 'd') manejadores.alFijarEnCentro('destino');
      else if (tecla === 'enter') manejadores.alFijarEnCentro(null);
      else return;
      evento.preventDefault();
    });
  }

  centro() {
    const centro = this.mapa.getCenter();
    return { lat: centro.lat, lon: centro.lng };
  }

  redimensionar() {
    this.mapa.invalidateSize();
  }

  /**
   * Pinta un halo rojo por sector. El halo cubre aproximadamente el área del sector en cualquier
   * zoom (su radio está en metros) y su intensidad depende solo de R: a más R, más oscuro,
   * más opaco y un poco más extendido.
   */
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

  /**
   * Dibuja la ruta más corta (gris, discontinua, debajo) y, si aplica, la de menor exposición
   * (terracota, continua y más gruesa, siempre encima para que nunca se vea gris donde comparten calle).
   * `libre` son los píxeles que hay que dejar despejados: { izquierda, arriba, derecha, abajo }.
   */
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

  /** Marca con una línea punteada el borde de la zona que tiene red de calles cargada. */
  mostrarCobertura(segmentos) {
    this.L.polyline(segmentos, {
      renderer: this.pintorRutas, interactive: false, color: '#6B675F', weight: 2.5, opacity: 0.9, dashArray: '2 7', lineCap: 'round', className: 'ruta-cobertura',
    }).addTo(this.mapa);
  }
}
