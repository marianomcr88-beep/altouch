// Actualiza queauto/valores.json una vez por día (lo corre GitHub Actions).
// Regla de altouch: si una fuente falla o trae un dato viejo, NO se inventa
// nada: queda el último valor bueno y la app sigue funcionando.
import { readFile, writeFile } from 'node:fs/promises';

const RUTA = 'queauto/valores.json';
const NAFTA_CSV = process.env.NAFTA_CSV_URL || 'http://datos.energia.gob.ar/dataset/1c181390-5045-475e-94dc-410429be4b17/resource/80ac25de-a44a-4445-9215-090cf55cfda5/download/precios-en-surtidor-resolucin-3142016.csv';
const LOCALIDAD = 'SANTA FE', PROVINCIA = 'SANTA FE', BANDERA = 'YPF';
const MAX_DIAS_NAFTA = 45; // si el dato de surtidor es más viejo, no se usa

const hoy = new Date();
const fechaAR = d => d.toLocaleDateString('es-AR', { timeZone: 'America/Argentina/Buenos_Aires' });
const v = JSON.parse(await readFile(RUTA, 'utf8'));
const antes = JSON.stringify(v);
const notas = [];

// 1 · Dólar oficial (venta, minorista)
try {
  const r = await fetch('https://dolarapi.com/v1/dolares/oficial', { signal: AbortSignal.timeout(20000) });
  const j = await r.json();
  if (j && j.venta > 100 && j.venta < 100000) {
    v.dolar = Math.round(j.venta);
    v.fechaDolar = fechaAR(new Date(j.fechaActualizacion || hoy));
  } else notas.push('dólar: respuesta rara, queda el anterior');
} catch (e) { notas.push('dólar: ' + e.message); }

// 2 · Nafta YPF en Santa Fe (Secretaría de Energía, precios en surtidor)
function parseCSV(txt) {
  const filas = []; let fila = [], campo = '', q = false;
  for (let i = 0; i < txt.length; i++) {
    const c = txt[i];
    if (q) { if (c === '"') { if (txt[i + 1] === '"') { campo += '"'; i++; } else q = false; } else campo += c; }
    else if (c === '"') q = true;
    else if (c === ',') { fila.push(campo); campo = ''; }
    else if (c === '\n') { fila.push(campo.replace(/\r$/, '')); filas.push(fila); fila = []; campo = ''; }
    else campo += c;
  }
  if (campo || fila.length) { fila.push(campo); filas.push(fila); }
  return filas;
}
try {
  const r = await fetch(NAFTA_CSV, { signal: AbortSignal.timeout(120000) });
  if (!r.ok) throw new Error('HTTP ' + r.status);
  const filas = parseCSV(await r.text());
  const h = filas[0].map(x => x.trim().toLowerCase()), col = n => h.indexOf(n);
  for (const n of ['localidad', 'provincia', 'empresabandera', 'producto', 'tipohorario', 'precio', 'fecha_vigencia'])
    if (col(n) < 0) throw new Error('el CSV cambió de formato (falta ' + n + ')');
  const precios = { super: [], premium: [], gasoil: [] };
  for (const f of filas.slice(1)) {
    if ((f[col('localidad')] || '').toUpperCase().trim() !== LOCALIDAD) continue;
    if ((f[col('provincia')] || '').toUpperCase().trim() !== PROVINCIA) continue;
    if ((f[col('empresabandera')] || '').toUpperCase().trim() !== BANDERA) continue;
    if (!/diurno/i.test(f[col('tipohorario')] || '')) continue;
    const fecha = new Date(f[col('fecha_vigencia')]);
    if (!(fecha > 0) || (hoy - fecha) / 86400000 > MAX_DIAS_NAFTA) continue;
    const p = parseFloat(f[col('precio')]), prod = (f[col('producto')] || '').toLowerCase();
    if (!(p > 100)) continue;
    if (prod.includes('súper') || prod.includes('super')) precios.super.push({ p, fecha });
    else if (prod.includes('premium') && prod.includes('nafta')) precios.premium.push({ p, fecha });
    else if (prod.includes('gas oil grado 2') || prod.includes('gasoil grado 2')) precios.gasoil.push({ p, fecha });
  }
  const mediana = a => { const s = a.map(x => x.p).sort((x, y) => x - y); return s[Math.floor(s.length / 2)]; };
  if (precios.super.length) { v.naftaSuper = Math.round(mediana(precios.super)); }
  else notas.push('nafta súper: sin datos recientes de YPF Santa Fe, queda la anterior');
  if (precios.premium.length) { v.naftaPremium = Math.round(mediana(precios.premium)); }
  else notas.push('nafta premium: sin datos recientes de YPF Santa Fe, queda la anterior');
  if (precios.gasoil.length) { v.gasoil = Math.round(mediana(precios.gasoil)); }
  else notas.push('gasoil: sin datos recientes de YPF Santa Fe, queda el anterior');
  if (precios.super.length || precios.premium.length || precios.gasoil.length) v.fechaNafta = fechaAR(hoy);
} catch (e) { notas.push('nafta: ' + e.message); }

// La inflación esperada (REM del Banco Central) y la luz se cargan a mano.
if (JSON.stringify(v) !== antes) {
  v.fecha = fechaAR(hoy);
  v.fuentes = 'Dólar oficial: ' + (v.fechaDolar || v.fecha) + '. Nafta y gasoil: YPF Santa Fe (Secretaría de Energía), ' + (v.fechaNafta || 'carga manual') +
    '. Inflación: expectativa del REM del Banco Central (' + (v.fechaInflacion || 'carga manual') + '). Luz: estimado.';
  await writeFile(RUTA, JSON.stringify(v, null, 2) + '\n');
  console.log('valores.json actualizado', v);
} else console.log('sin cambios');
if (notas.length) console.log('Avisos:\n- ' + notas.join('\n- '));
