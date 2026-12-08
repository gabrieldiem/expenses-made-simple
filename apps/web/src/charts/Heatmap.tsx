import { cx } from '../components/cx';
import { useElementWidth } from './useElementWidth';
import styles from './charts.module.css';

type Day = { day: string; value: number; count: number };

type Props = {
  days: Day[];
  selectedMonth: string;
  monthLabel: (month: string) => string;
  weekdayLabels: string[];
  tip: (day: Day) => string;
  onSelectMonth: (month: string) => void;
  caption: string;
  less: string;
  more: string;
};

const LEFT = 34;
const TOP = 20;
const GAP = 3;

/** Thresholds at quantiles of the days that had spending: six steps of one blue. */
function levels(days: Day[]): (value: number) => number {
  const values = days
    .map((d) => d.value)
    .filter((v) => v > 0)
    .sort((a, b) => a - b);
  const q = (p: number) => values[Math.floor(values.length * p)] ?? 0;
  const cuts = [q(0.2), q(0.45), q(0.7), q(0.9)];
  return (v) => (!v ? 0 : 1 + cuts.filter((c) => v >= c).length);
}

function weekdayIndex(day: string): number {
  return (new Date(`${day}T12:00:00`).getDay() + 6) % 7;
}

/** Every day as a square, weeks as columns, Monday on top. */
export function Heatmap({
  days,
  selectedMonth,
  monthLabel,
  weekdayLabels,
  tip,
  onSelectMonth,
  caption,
  less,
  more,
}: Props) {
  const [box, width] = useElementWidth<HTMLDivElement>();
  const level = levels(days);
  const offset = days[0] ? weekdayIndex(days[0].day) : 0;
  const weeks = Math.ceil((days.length + offset) / 7);
  const cell = Math.max(8, Math.min(24, (width - LEFT) / Math.max(weeks, 1) - GAP));
  const height = TOP + 7 * (cell + GAP);
  const labelled = monthLabelColumns(days, offset);

  return (
    <div ref={box}>
      {width > 0 && (
        <svg className={styles.svg} width={width} height={height} role="img" aria-label={caption}>
          {[0, 2, 4, 6].map((row) => (
            <text
              key={row}
              className={styles.axis}
              x={0}
              y={TOP + row * (cell + GAP) + cell * 0.72}
            >
              {weekdayLabels[row]}
            </text>
          ))}
          {days.map((d, i) => {
            const index = i + offset;
            const column = Math.floor(index / 7);
            const x = LEFT + column * (cell + GAP);
            const y = TOP + (index % 7) * (cell + GAP);
            const month = d.day.slice(0, 7);
            const label = labelled.has(d.day);
            return (
              <g key={d.day}>
                {label && (
                  <text className={styles.axis} x={x} y={11}>
                    {monthLabel(month)}
                  </text>
                )}
                <rect
                  className={cx(styles.cell, month !== selectedMonth && styles.dim)}
                  style={{ ['--i' as string]: column }}
                  x={x}
                  y={y}
                  width={cell}
                  height={cell}
                  rx={4}
                  fill={`var(--h${level(d.value)})`}
                  data-tip={tip(d)}
                  onClick={() => onSelectMonth(month)}
                />
              </g>
            );
          })}
        </svg>
      )}
      <div className={styles.heatLegend} aria-hidden="true">
        {less}
        {[0, 1, 2, 3, 4, 5].map((n) => (
          <i key={n} style={{ background: `var(--h${n})` }} />
        ))}
        {more}
      </div>
    </div>
  );
}

/** Days that start a month and sit far enough from the previous label to have one. */
function monthLabelColumns(days: Day[], offset: number): Set<string> {
  const out = new Set<string>();
  let last = -9;
  days.forEach((d, i) => {
    const column = Math.floor((i + offset) / 7);
    if (d.day.endsWith('-01') && column - last > 2) {
      out.add(d.day);
      last = column;
    }
  });
  return out;
}
