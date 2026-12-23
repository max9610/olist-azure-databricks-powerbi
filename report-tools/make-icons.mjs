// Iconos originales en SVG (línea simple) para encabezado, filtros y tarjetas KPI.
import { writeFileSync } from 'node:fs';
const svg = (size, body) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size} ${size}">${body}</svg>\n`;
const line = (d, stroke) => `<path d="${d}" fill="none" stroke="${stroke}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>`;
const GLYPHS = {
  cart: 'M3 4h2l2.4 10.5h10.2L20 7H6.2 M9 19.5h.01 M17 19.5h.01',
  box: 'M12 3l8 4.5v9L12 21l-8-4.5v-9z M4 7.5l8 4.5 8-4.5 M12 12v9',
  coins: 'M5 7c0-1.7 2.2-3 5-3s5 1.3 5 3-2.2 3-5 3-5-1.3-5-3z M5 7v4c0 1.7 2.2 3 5 3 M10 14c0-1.7 2.2-3 5-3s5 1.3 5 3-2.2 3-5 3-5-1.3-5-3z M10 14v3c0 1.7 2.2 3 5 3s5-1.3 5-3v-3',
  star: 'M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1.1 5.8L12 16.8l-5.3 2.8 1.1-5.8-4.3-4.1 5.9-.8z',
  calendar: 'M4 6h16v14H4z M4 10h16 M8 3.5v4 M16 3.5v4',
  pin: 'M12 21s-6.5-5.8-6.5-11a6.5 6.5 0 0 1 13 0c0 5.2-6.5 11-6.5 11z M12 12.2a2.2 2.2 0 1 0 0-4.4 2.2 2.2 0 0 0 0 4.4z',
  status: 'M12 3l8 4.5v9L12 21l-8-4.5v-9z M8.5 12l2.5 2.5 4.5-5',
  currency: 'M5 6.5c0-1.4 3.1-2.5 7-2.5s7 1.1 7 2.5S15.900 9 12 9 5 7.900 5 6.500z M5 6.5v11c0 1.4 3.1 2.5 7 2.5s7-1.100 7-2.500v-11 M5 12c0 1.400 3.100 2.500 7 2.500s7-1.100 7-2.500',
};
Object.assign(GLYPHS, {
  truck: 'M2.5 6h11v10h-11z M13.5 9.5h4l3.5 3.5v3h-7.5 M6 18.5a1.8 1.8 0 1 0 0-3.6 1.8 1.8 0 0 0 0 3.6z M17 18.5a1.8 1.8 0 1 0 0-3.6 1.8 1.8 0 0 0 0 3.6z',
  clock: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 7v5l3.5 2',
  thumb: 'M4 11h3.5v9H4z M7.5 11l4-7c1.6 0 2.4 1.2 2 3l-.7 3h5c1.3 0 2.2 1.2 1.9 2.4l-1.500 6c-.2.900-1 1.600-1.900 1.600H7.5',
  trend: 'M3 17l6-6 4 4 8-8 M15 7h6v6',
  people: 'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z M2.5 20c0-3.600 2.900-6 6.500-6s6.500 2.400 6.500 6 M16 4.500a3.500 3.500 0 0 1 0 6.500 M18 14.500c2.200.900 3.500 2.900 3.500 5.500',
  repeat: 'M4 11V9a3 3 0 0 1 3-3h12 M16 3l3 3-3 3 M20 13v2a3 3 0 0 1-3 3H5 M8 21l-3-3 3-3',
  card: 'M3 6h18v12H3z M3 10h18 M6.500 14.500h4',
  layers: 'M12 3l9 4.500-9 4.500-9-4.500z M3 12l9 4.500 9-4.500 M3 16.500l9 4.500 9-4.500',
  check: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M8 12.500l2.800 2.800 5.200-5.600',
  scale: 'M12 4v16 M7 20h10 M5 7h14 M5 7l-3 7h6z M19 7l-3 7h6z',
  tag: 'M3 3h8l10 10-8 8L3 11z M7.500 7.500h.01',
});
const save = (name, content) => writeFileSync(new URL(`./assets/ca_${name}.svg`, import.meta.url), content);
save('logo', svg(24, '<g fill="#0D9488"><rect x="2" y="12" width="5" height="10" rx="1"/><rect x="9.5" y="7" width="5" height="15" rx="1"/><rect x="17" y="2" width="5" height="20" rx="1"/></g>'));
for (const name of ['calendar', 'pin', 'status', 'currency', 'tag', 'card', 'layers']) save(name, svg(24, line(GLYPHS[name], '#10213A')));
for (const [name, ink, tint] of [['cart', '#0D9488', '#E3F4F2'], ['box', '#0D9488', '#E3F4F2'], ['coins', '#0D9488', '#E3F4F2'], ['star', '#D99A28', '#FBF0DC'], ...['truck', 'clock', 'thumb', 'trend', 'people', 'repeat', 'card', 'layers', 'check'].map((n) => [n, '#0D9488', '#E3F4F2']), ['scale', '#D99A28', '#FBF0DC']]) {
  save(`kpi_${name}`, svg(40, `<rect width="40" height="40" rx="7" fill="${tint}"/><g transform="translate(8 8)">${line(GLYPHS[name], ink)}</g>`));
}
