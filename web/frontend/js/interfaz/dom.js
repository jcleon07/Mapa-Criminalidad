// Utilidades mínimas para trabajar con el documento.

export const $ = (id) => document.getElementById(id);

/** Escapa un texto antes de insertarlo como HTML (evita inyección de código). */
export const escapar = (texto) => String(texto).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
