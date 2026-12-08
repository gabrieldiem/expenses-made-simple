import styles from './charts.module.css';

type Props = {
  values: { label: string; value: number; tip: string }[];
  format: (value: number) => string;
  caption: string;
};

/** Seven bars from one baseline; only the tallest is labeled. */
export function WeekBars({ values, format, caption }: Props) {
  const max = Math.max(...values.map((v) => v.value), 1);
  const highest = values.findIndex((v) => v.value === max);
  return (
    <div role="img" aria-label={caption}>
      <div className={styles.bars}>
        {values.map((v, i) => (
          <div key={v.label} className={styles.barCol} data-tip={v.tip}>
            <span className={styles.barLabel}>
              {i === highest && v.value > 0 ? format(v.value) : ''}
            </span>
            <i
              className={styles.bar}
              style={{ height: `${(v.value / max) * 82}%`, ['--i' as string]: i }}
            />
          </div>
        ))}
      </div>
      <div className={styles.barAxis} aria-hidden="true">
        {values.map((v) => (
          <span key={v.label}>{v.label}</span>
        ))}
      </div>
    </div>
  );
}
