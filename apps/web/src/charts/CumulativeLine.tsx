import { useRef, useState } from 'react';

import { useElementWidth } from './useElementWidth';
import { ticks } from './scale';
import styles from './charts.module.css';

type Props = {
  current: number[];
  previous: number[];
  money: (value: number) => string;
  axisMoney: (value: number) => string;
  dayLabel: (day: number) => string;
  labels: {
    current: string;
    previous: string;
    through: (day: number) => string;
    difference: string;
  };
  caption: string;
};

const HEIGHT = 200;
const PAD = { l: 62, r: 14, t: 10, b: 24 };
const DAYS = 31;

/** Running total through the month, this month against last, with a crosshair on hover. */
export function CumulativeLine({
  current,
  previous,
  money,
  axisMoney,
  dayLabel,
  labels,
  caption,
}: Props) {
  const [box, width] = useElementWidth<HTMLDivElement>();
  const [day, setDay] = useState<number | null>(null);
  const hit = useRef<SVGRectElement>(null);
  const max = Math.max(current.at(-1) ?? 0, previous.at(-1) ?? 0, 1);
  const grid = ticks(max);
  const top = grid.at(-1) ?? 1;
  const x = (d: number) => PAD.l + ((d - 1) / (DAYS - 1)) * (width - PAD.l - PAD.r);
  const y = (v: number) => PAD.t + (1 - v / top) * (HEIGHT - PAD.t - PAD.b);
  const path = (values: number[]) =>
    values.map((v, i) => `${i ? 'L' : 'M'}${x(i + 1).toFixed(1)} ${y(v).toFixed(1)}`).join('');
  const last = Math.max(current.length, previous.length);

  const onMove = (event: React.MouseEvent) => {
    const rect = hit.current?.getBoundingClientRect();
    if (!rect) return;
    const d = Math.round(((event.clientX - rect.left) / rect.width) * (DAYS - 1)) + 1;
    setDay(Math.max(1, Math.min(last, d)));
  };

  const a = day ? current[day - 1] : undefined;
  const b = day ? previous[day - 1] : undefined;
  const tip = day
    ? [
        labels.through(day),
        a !== undefined ? `${labels.current}\t${money(a)}` : null,
        b !== undefined ? `${labels.previous}\t${money(b)}` : null,
        a !== undefined && b !== undefined
          ? `${labels.difference}\t${a >= b ? '+' : '−'}${money(Math.abs(a - b))}`
          : null,
      ]
        .filter(Boolean)
        .join('\n')
    : '';

  return (
    <div ref={box}>
      {width > 0 && (
        <svg
          key={`${current.length}-${current.at(-1)}`}
          className={styles.svg}
          width={width}
          height={HEIGHT}
          role="img"
          aria-label={caption}
        >
          {grid.map((v) => (
            <g key={v}>
              <line
                className={v ? styles.grid : styles.baseline}
                x1={PAD.l}
                x2={width - PAD.r}
                y1={y(v)}
                y2={y(v)}
              />
              <text className={styles.axis} x={PAD.l - 9} y={y(v) + 4} textAnchor="end">
                {axisMoney(v)}
              </text>
            </g>
          ))}
          {[1, 8, 15, 22, 29].map((d) => (
            <text key={d} className={styles.axis} x={x(d)} y={HEIGHT - 5} textAnchor="middle">
              {dayLabel(d)}
            </text>
          ))}
          {previous.length > 0 && (
            <path className={styles.line} pathLength={1} d={path(previous)} stroke="var(--axis)" />
          )}
          {current.length > 0 && (
            <>
              <path
                className={styles.area}
                d={`${path(current)}L${x(current.length)} ${y(0)}L${x(1)} ${y(0)}Z`}
                fill="var(--accent)"
              />
              <path
                className={styles.line}
                pathLength={1}
                d={path(current)}
                stroke="var(--accent)"
              />
              <circle
                className={styles.endDot}
                cx={x(current.length)}
                cy={y(current.at(-1) ?? 0)}
                r={5}
                fill="var(--accent)"
                stroke="var(--surface)"
                strokeWidth={2}
              />
            </>
          )}
          {day && (
            <g className={styles.crosshair} aria-hidden="true">
              <line x1={x(day)} x2={x(day)} y1={PAD.t} y2={y(0)} />
              {b !== undefined && (
                <circle
                  cx={x(day)}
                  cy={y(b)}
                  r={5}
                  fill="var(--axis)"
                  stroke="var(--surface)"
                  strokeWidth={2}
                />
              )}
              {a !== undefined && (
                <circle
                  cx={x(day)}
                  cy={y(a)}
                  r={5}
                  fill="var(--accent)"
                  stroke="var(--surface)"
                  strokeWidth={2}
                />
              )}
            </g>
          )}
          <rect
            ref={hit}
            x={PAD.l}
            y={PAD.t}
            width={Math.max(0, width - PAD.l - PAD.r)}
            height={HEIGHT - PAD.t - PAD.b}
            fill="transparent"
            data-tip={tip}
            onMouseMove={onMove}
            onMouseLeave={() => setDay(null)}
          />
        </svg>
      )}
    </div>
  );
}
