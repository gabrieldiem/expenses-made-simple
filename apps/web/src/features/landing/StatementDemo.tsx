import { ArrowRight, Play, RotateCw } from 'lucide-react';
import { useState } from 'react';

import { Donut, DonutLegend, type DonutSegment } from '../../charts/Donut';
import { Button } from '../../components/Button';
import { categoryColor, categoryLabel } from '../../components/categoryColor';
import { cx } from '../../components/cx';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import { formatMoney } from '../../i18n/format';
import styles from './LandingPage.module.css';
import { SAMPLE_BY_CATEGORY, SAMPLE_LINES, SAMPLE_TOTAL_MINOR } from './sampleStatement';

const STEP_MS = 160;

/** The live part of the landing page: read a sample statement and watch it become spending. */
export function StatementDemo() {
  const { t, numbers } = useI18n();
  const [runs, setRuns] = useState(0);
  const [lit, setLit] = useState<string | null>(null);
  const money = (minor: number, currency: string) => formatMoney(minor, currency, numbers);
  const segments: DonutSegment[] = SAMPLE_BY_CATEGORY.map(({ category, amount_minor }) => ({
    id: category,
    label: categoryLabel(category, t),
    color: categoryColor(category),
    value: amount_minor,
    display: money(amount_minor, 'ARS'),
  }));

  return (
    <section className={cx(ui.card, styles.demo)} aria-labelledby="demo-title">
      <div className={styles.demoHead}>
        <div>
          <h2 id="demo-title" className={ui.title}>
            {t('landing_demo_title')}
          </h2>
          <p className={ui.sub}>{t('landing_demo_sub')}</p>
        </div>
        <Button
          variant="primary"
          icon={runs ? RotateCw : Play}
          onClick={() => setRuns((count) => count + 1)}
        >
          {runs ? t('landing_demo_again') : t('landing_demo_read')}
        </Button>
      </div>
      <ol
        className={styles.statement}
        key={`lines-${runs}`}
        aria-label={t('landing_demo_statement')}
      >
        {SAMPLE_LINES.map((line, i) => (
          <li key={line.descriptor} style={{ ['--d' as string]: `${i * STEP_MS}ms` }}>
            <span className={styles.lineTop}>
              <code>{line.descriptor}</code>
              <b className="num">{money(line.amount_minor, line.currency)}</b>
            </span>
            {runs > 0 && (
              <span className={styles.lineMatch}>
                <ArrowRight aria-hidden="true" size={14} />
                <b>{line.merchant}</b>
                <span className={styles.chip}>
                  <i className="swatch" style={{ background: categoryColor(line.category) }} />
                  {categoryLabel(line.category, t)}
                </span>
                <span className={ui.badge}>
                  {line.how === 'memory' ? t('match_memory') : t('landing_demo_ai')}
                </span>
              </span>
            )}
          </li>
        ))}
      </ol>
      <p className={styles.demoStatus} role="status">
        {runs > 0 && t('landing_demo_done', { n: SAMPLE_LINES.length })}
      </p>
      {runs > 0 && (
        <div
          className={styles.demoChart}
          key={`chart-${runs}`}
          style={{ ['--d' as string]: `${SAMPLE_LINES.length * STEP_MS}ms` }}
        >
          <Donut
            segments={segments}
            center={money(SAMPLE_TOTAL_MINOR, 'ARS')}
            caption={t('cats_title')}
            size={176}
            highlight={lit}
            onHighlight={setLit}
          />
          <DonutLegend segments={segments} highlight={lit} onHighlight={setLit} />
        </div>
      )}
      <p className={styles.sample}>{t('landing_sample')}</p>
    </section>
  );
}
