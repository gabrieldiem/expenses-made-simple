import { useEffect, useState } from 'react';

import { cx } from '../components/cx';
import styles from './charts.module.css';

export type DonutSegment = {
  id: string;
  label: string;
  color: string;
  value: number;
  display: string;
};

type Props = {
  segments: DonutSegment[];
  center: string;
  caption: string;
  /** Under the total in the middle; the caption when not given. */
  centerLabel?: string;
  size?: number;
  thickness?: number;
  highlight?: string | null;
  onHighlight?: (id: string | null) => void;
  onSelect?: (id: string) => void;
};

/** A ring split into parts, 2px apart. Hovering a part (or its legend row) lights it. */
export function Donut({
  segments,
  center,
  caption,
  size = 138,
  thickness = 17,
  highlight,
  onHighlight,
  onSelect,
}: Props) {
  const [own, setOwn] = useState<string | null>(null);
  const [drawn, setDrawn] = useState(false);
  useEffect(() => {
    const frame = requestAnimationFrame(() => setDrawn(true));
    return () => cancelAnimationFrame(frame);
  }, []);
  const lit = highlight !== undefined ? highlight : own;
  const setLit = (id: string | null) => (onHighlight ? onHighlight(id) : setOwn(id));

  const c = size / 2;
  const r = (size - thickness) / 2 - 5;
  const circumference = 2 * Math.PI * r;
  const total = segments.reduce((sum, s) => sum + s.value, 0);
  const visible = segments.filter((s) => s.value > 0).length;
  const active = segments.find((s) => s.id === lit && s.value > 0);
  const value = active ? active.display : center;
  // The value stays on one line inside the hole: a long one gets a smaller font, never a wrap.
  const hole = (r - thickness / 2) * 2 * 0.8;
  const base = size > 180 ? 24 : 19;
  const fontSize = Math.min(base, hole / (value.length * 0.58));
  const lengths = segments.map((s) => (total ? (s.value / total) * circumference : 0));
  const offsets = lengths.map((_, i) => lengths.slice(0, i).reduce((sum, l) => sum + l, 0));

  return (
    <div
      className={cx(styles.donut, lit && styles.hovering)}
      style={{ width: size, height: size }}
      onMouseLeave={() => setLit(null)}
    >
      <svg className={styles.svg} width={size} height={size} role="img" aria-label={caption}>
        <circle cx={c} cy={c} r={r} fill="none" stroke="var(--surface-2)" strokeWidth={thickness} />
        <g transform={`rotate(-90 ${c} ${c})`}>
          {segments.map((s, i) => {
            const length = drawn ? (lengths[i] ?? 0) : 0;
            const shown = Math.max(0, length - (visible > 1 ? 2.5 : 0));
            const dash = `${shown} ${circumference - shown}`;
            return (
              <circle
                key={s.id}
                className={cx(styles.segment, s.id === lit && styles.lit)}
                cx={c}
                cy={c}
                r={r}
                fill="none"
                stroke={s.color}
                strokeWidth={s.id === lit ? thickness * 1.28 : thickness}
                strokeDasharray={dash}
                strokeDashoffset={-(offsets[i] ?? 0)}
                onMouseEnter={() => setLit(s.id)}
                onClick={() => onSelect?.(s.id)}
              />
            );
          })}
        </g>
      </svg>
      <div
        className={styles.center}
        style={{ padding: `0 ${size / 2 - hole / 2}px` }}
        aria-hidden="true"
      >
        <b style={{ fontSize }}>{value}</b>
        <span>
          {active
            ? `${active.label} · ${Math.round((active.value / (total || 1)) * 100)}%`
            : caption}
        </span>
      </div>
    </div>
  );
}

type LegendProps = {
  segments: DonutSegment[];
  highlight: string | null;
  onHighlight: (id: string | null) => void;
  keepEmpty?: boolean;
};

/** The donut's legend: name, amount and share, lighting the part it names. */
export function DonutLegend({ segments, highlight, onHighlight, keepEmpty }: LegendProps) {
  const total = segments.reduce((sum, s) => sum + s.value, 0);
  return (
    <div className={styles.legend} onMouseLeave={() => onHighlight(null)}>
      {segments
        .filter((s) => keepEmpty || s.value > 0)
        .map((s) => (
          <div
            key={s.id}
            className={cx(styles.legendRow, s.id === highlight && styles.lit)}
            onMouseEnter={() => onHighlight(s.id)}
          >
            <i className="swatch" style={{ background: s.color }} aria-hidden="true" />
            <span>{s.label}</span>
            <b>{s.display}</b>
            <em>{total ? Math.round((s.value / total) * 100) : 0}%</em>
          </div>
        ))}
    </div>
  );
}
