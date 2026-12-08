/** Round axis steps: 1, 2 or 5 times a power of ten. */
export function niceStep(raw: number): number {
  if (raw <= 0) return 1;
  const power = 10 ** Math.floor(Math.log10(raw));
  const n = raw / power;
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * power;
}

/** Gridline values from 0 to a round top above `max`, about `count` of them. */
export function ticks(max: number, count = 5): number[] {
  const step = niceStep(Math.max(max, 1) / count);
  const top = Math.ceil(Math.max(max, 1) / step) * step;
  const out = [];
  for (let v = 0; v <= top + step / 2; v += step) out.push(v);
  return out;
}
