import { bucketOf, roadOf } from './index';

// One shape per amount, so the map can be read in greyscale. All fit a 20 × 20 box.
const shapes: Record<string, string> = {
  circle: '<circle cx="10" cy="10" r="8.5"/>',
  triangle: '<path d="M10 1.5 19 18H1z"/>',
  square: '<path d="M2 2h16v16H2z"/>',
  diamond: '<path d="M10 .5 19.5 10 10 19.5.5 10z"/>',
  hexagon: '<path d="M5.2 1.5h9.6L19.5 10l-4.7 8.5H5.2L.5 10z"/>',
  'circle-hollow': '<circle cx="10" cy="10" r="8"/>',
};

/** Marker for a waste amount, as SVG text. Every value comes from palette.json. */
export function amountSvg(id: string, scale = 1.35): string {
  const b = bucketOf(id);
  const px = Math.round(b.size * scale);
  const hollow = b.glyph === 'circle-hollow';
  return `<svg width="${px}" height="${px}" viewBox="-1 -1 22 22" aria-hidden="true" fill="${hollow ? '#fff' : b.fill}" fill-opacity="${hollow ? 0.6 : b.opacity}" stroke="${b.outline}" stroke-width="${30 / px}" stroke-linejoin="round" style="display:block">${shapes[b.glyph] ?? shapes.circle}${hollow ? `<circle cx="10" cy="10" r="4" stroke="none" fill="${b.fill}"/>` : ''}</svg>`;
}

/** Line for a road condition, as SVG text. */
export function roadSvg(id: string, length = 28): string {
  const r = roadOf(id);
  if (!r) return '';
  const h = 9;
  const line = `<path d="M1 ${h / 2}H${length - 1}" stroke="${r.stroke}" stroke-width="${r.width}" ${r.dash ? `stroke-dasharray="${r.dash.join(' ')}"` : ''}/>`;
  let hatch = '';
  if (r.pattern === 'cross-hatch')
    for (let x = 4; x < length - 2; x += 5)
      hatch += `<path d="M${x - 2} 1l4 ${h - 2}M${x + 2} 1l-4 ${h - 2}" stroke="${r.stroke}" stroke-width="1"/>`;
  return `<svg width="${length}" height="${h}" viewBox="0 0 ${length} ${h}" aria-hidden="true" style="display:block"><rect width="${length}" height="${h}" fill="#fff" fill-opacity=".9"/>${line}${hatch}</svg>`;
}
