import { cx } from '../components/cx';
import { useElementWidth } from './useElementWidth';
import { ticks } from './scale';
import styles from './charts.module.css';

export type StackedColumn = {
  key: string;
  label: string;
  total: number;
  parts: { id: string; value: number; color: string; label: string }[];
  tip: string;
};

type Props = {
  columns: StackedColumn[];
  selected: string;
  onSelect: (key: string) => void;
  axisMoney: (value: number) => string;
  caption: string;
};

const HEIGHT = 300;
const PAD = { l: 58, r: 6, t: 22, b: 26 };

/** One column per month, split by category with a 2px gap, the chosen month at full strength. */
export function StackedMonths({ columns, selected, onSelect, axisMoney, caption }: Props) {
  const [box, width] = useElementWidth<HTMLDivElement>();
  const grid = ticks(Math.max(...columns.map((c) => c.total), 1));
  const top = grid.at(-1) ?? 1;
  const y = (v: number) => PAD.t + (1 - v / top) * (HEIGHT - PAD.t - PAD.b);
  const band = (width - PAD.l - PAD.r) / Math.max(columns.length, 1);
  const barWidth = Math.min(24, band * 0.5);

  return (
    <div ref={box}>
      {width > 0 && (
        <svg className={styles.svg} width={width} height={HEIGHT} role="img" aria-label={caption}>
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
          {columns.map((column, i) => {
            const cx0 = PAD.l + band * (i + 0.5);
            const x0 = cx0 - barWidth / 2;
            const yTop = y(column.total);
            const clip = `stack-${column.key}`;
            let yy = y(0);
            const present = column.parts.filter((p) => p.value > 0);
            return (
              <g
                key={column.key}
                className={cx(
                  styles.column,
                  column.key === selected ? styles.selected : styles.dim,
                )}
                style={{ ['--i' as string]: i }}
                data-tip={column.tip}
                onClick={() => onSelect(column.key)}
                role="button"
                tabIndex={0}
                aria-label={`${column.label}: ${column.tip.split('\n')[0]}`}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') onSelect(column.key);
                }}
              >
                <defs>
                  <clipPath id={clip}>
                    <path
                      d={`M${x0} ${y(0)}V${yTop + 4}Q${x0} ${yTop} ${x0 + 4} ${yTop}H${x0 + barWidth - 4}Q${x0 + barWidth} ${yTop} ${x0 + barWidth} ${yTop + 4}V${y(0)}Z`}
                    />
                  </clipPath>
                </defs>
                <rect
                  x={cx0 - band / 2}
                  y={PAD.t - 16}
                  width={band}
                  height={HEIGHT - PAD.t + 16}
                  fill="transparent"
                />
                <g className={styles.stack} clipPath={`url(#${clip})`}>
                  {present.map((part, k) => {
                    const h = (part.value / top) * (HEIGHT - PAD.t - PAD.b);
                    const gap = k < present.length - 1 ? 2 : 0;
                    yy -= h;
                    return (
                      <rect
                        key={part.id}
                        x={x0}
                        y={yy + gap}
                        width={barWidth}
                        height={Math.max(h - gap, 0.5)}
                        fill={part.color}
                      />
                    );
                  })}
                </g>
                {column.total > 0 && (
                  <text className={styles.total} x={cx0} y={yTop - 7} textAnchor="middle">
                    {axisMoney(column.total)}
                  </text>
                )}
                <text className={styles.axis} x={cx0} y={HEIGHT - 7} textAnchor="middle">
                  {column.label}
                </text>
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
}
