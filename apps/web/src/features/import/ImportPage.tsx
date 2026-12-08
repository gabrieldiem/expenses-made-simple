import { ArrowRight, Lock, Plus, ShieldCheck, Upload } from 'lucide-react';
import { useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';
import { useIsMutating } from '@tanstack/react-query';

import { codeMessageKey } from '../../api/errors';
import {
  uploadKey,
  useAddImport,
  useCatalog,
  useDiscardImport,
  useImport,
  useImports,
  useMemory,
  usePaymentMethods,
} from '../../api/hooks';
import type { ImportHow, ImportRow, StatementImport } from '../../api/types';
import { Button } from '../../components/Button';
import { categoryColor } from '../../components/categoryColor';
import { cx } from '../../components/cx';
import { LoadingBlock } from '../../components/QueryState';
import { useShell } from '../../components/shell';
import { useToast } from '../../components/toast';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import type { MessageKey } from '../../i18n/en';
import { formatDay, formatMoney } from '../../i18n/format';
import { dropFile, heldFile } from './heldFiles';
import styles from './Import.module.css';

export function ImportPage() {
  const [params] = useSearchParams();
  const id = params.get('id');
  const uploading = useIsMutating({ mutationKey: uploadKey }) > 0;
  if (id) return <ImportRun id={id} />;
  return <ImportIdle uploading={uploading} />;
}

const ACCEPT = [
  'application/pdf',
  'image/jpeg',
  'image/png',
  'image/webp',
  'image/gif',
  '.csv',
  '.tsv',
  '.txt',
  '.json',
  '.xlsx',
  'text/csv',
  'application/json',
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
].join(',');

function ImportIdle({ uploading }: { uploading: boolean }) {
  const { t } = useI18n();
  const { startImport, openAddExpense } = useShell();
  const catalog = useCatalog().data;
  const recent = useImports().data ?? [];
  const input = useRef<HTMLInputElement>(null);
  const choose = () => input.current?.click();
  return (
    <>
      <div
        className={cx(styles.drop, uploading && styles.busy)}
        role="button"
        tabIndex={0}
        aria-label={t('imp_choose')}
        aria-busy={uploading}
        onClick={choose}
        onKeyDown={(event) => {
          if (event.key === 'Enter' || event.key === ' ') {
            event.preventDefault();
            choose();
          }
        }}
      >
        <div>
          <div className={styles.files} aria-hidden="true">
            <i>PDF</i>
            <i>CSV</i>
            <i>XLSX</i>
            <i>JPG</i>
          </div>
          <h2>{t('imp_drop_title')}</h2>
          <p>{t('imp_drop_body')}</p>
          <div className={styles.dropActions}>
            <Button
              icon={Upload}
              variant="primary"
              disabled={uploading}
              onClick={(event) => (event.stopPropagation(), choose())}
            >
              {t('imp_choose')}
            </Button>
            <Button icon={Plus} onClick={(event) => (event.stopPropagation(), openAddExpense())}>
              {t('imp_or_hand')}
            </Button>
          </div>
          <p className={cx(styles.note, 'muted')}>
            {t('imp_limits', { mb: catalog?.max_file_mb ?? 20 })}
          </p>
          <p className={cx(styles.note, styles.privacy)}>
            <ShieldCheck aria-hidden="true" size={14} />
            {t('imp_privacy')}
          </p>
        </div>
        <input
          ref={input}
          type="file"
          accept={ACCEPT}
          hidden
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) startImport(file);
            event.target.value = '';
          }}
        />
      </div>
      <section
        className={cx(ui.card, styles.recent)}
        style={{ ['--i' as string]: 2 }}
        aria-label={t('imp_recent')}
      >
        <h2 className={ui.title} style={{ marginBottom: 6 }}>
          {t('imp_recent')}
        </h2>
        {recent.length === 0 ? (
          <p className="muted">{t('imp_recent_empty')}</p>
        ) : (
          recent.map((item) => (
            <Link key={item.id} to={`/import?id=${item.id}`} className={styles.recentRow}>
              <span className={styles.fileType}>
                {item.file_name.split('.').pop()?.slice(0, 4).toUpperCase() || 'FILE'}
              </span>
              <b className="mono">{item.file_name}</b>
              <span className="muted" style={{ fontSize: 12.5 }}>
                <StatusLabel status={item.status} added={item.added_count} />
              </span>
            </Link>
          ))
        )}
      </section>
    </>
  );
}

function StatusLabel({ status, added }: { status: StatementImport['status']; added: number }) {
  const { t } = useI18n();
  const keys: Record<string, MessageKey> = {
    reading: 'imp_status_reading',
    matching: 'imp_status_matching',
    ready: 'imp_status_ready',
    added: 'imp_status_added',
    failed: 'imp_status_failed',
  };
  return <>{t(keys[status] ?? 'imp_status_reading', { count: added })}</>;
}

const STEP_KEYS: MessageKey[] = [
  'imp_step_upload',
  'imp_step_read',
  'imp_step_table',
  'imp_step_match',
];
const STEP_OF: Record<string, number> = { reading: 1, matching: 3, ready: 4, added: 4, failed: -1 };

function ImportRun({ id }: { id: string }) {
  const { t } = useI18n();
  const query = useImport(id);
  const item = query.data;
  if (!item)
    return query.isError ? <p className={ui.error}>{t('err_load')}</p> : <LoadingBlock rows={4} />;
  if (item.status === 'added') return <Done item={item} />;
  const step = STEP_OF[item.status] ?? 1;
  return (
    <>
      <ol className={styles.steps} aria-label={t('nav_import')}>
        {STEP_KEYS.map((key, i) => (
          <li
            key={key}
            className={cx(styles.step, i < step && styles.stepDone, i === step && styles.stepOn)}
          >
            <span className={styles.n}>{i + 1}</span>
            {t(key)}
          </li>
        ))}
      </ol>
      {item.status === 'failed' ? <Failed item={item} /> : <Reading item={item} />}
      {item.status === 'ready' && <Rows item={item} />}
    </>
  );
}

function Reading({ item }: { item: StatementImport }) {
  const { t } = useI18n();
  const reading = item.status === 'reading';
  const lines = item.markdown.split('\n').filter((line) => line.trim());
  return (
    <div className={styles.pipe}>
      <div>
        <div className={styles.paper} aria-hidden="true">
          <div className={styles.ph} />
          <div className={styles.ps} style={{ width: '64%' }} />
          <div className={styles.ps} style={{ width: '38%' }} />
          {Array.from({ length: 14 }, (_, i) => (
            <div key={i} className={cx(styles.paperRow, !reading && styles.read)}>
              <i />
              <i style={{ width: `${55 + ((i * 37) % 40)}%` }} />
              <i />
            </div>
          ))}
          {reading && <div className={styles.beam} />}
        </div>
        <p className={styles.fileName}>{item.file_name}</p>
      </div>
      <section className={ui.card} aria-label={t('imp_model_title')}>
        <div className={ui.cardHead}>
          <div>
            <h2 className={ui.title}>
              {t(item.how === 'table' ? 'imp_table_title' : 'imp_model_title')}
            </h2>
            <p className={ui.sub}>{t(HOW_KEYS[item.how ?? 'text'], { model: item.model })}</p>
          </div>
        </div>
        <ReadingFacts item={item} />
        <div className={styles.markdown} aria-live="polite">
          {reading ? (
            <span>
              {t('imp_reading')} <span className={styles.caret} />
            </span>
          ) : (
            lines.map((line, i) => (
              <div key={i} style={{ ['--i' as string]: i }} className={i < 2 ? 'muted' : undefined}>
                {line}
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  );
}

const HOW_KEYS: Record<ImportHow, MessageKey> = {
  table: 'imp_how_table',
  text: 'imp_how_text',
  vision: 'imp_how_vision',
};

const SKIP_KEYS: Record<string, MessageKey> = {
  payment: 'skip_payment',
  refund: 'skip_refund',
  fee: 'skip_fee',
  tax: 'skip_tax',
  not_a_charge: 'skip_not_a_charge',
  unknown_currency: 'skip_unknown_currency',
  unreadable: 'skip_unreadable',
};

/** What reading cost, what was left out, and anything the person should know. */
function ReadingFacts({ item }: { item: StatementImport }) {
  const { t } = useI18n();
  const skipped = Object.entries(item.skipped)
    .map(([reason, count]) => t(SKIP_KEYS[reason] ?? 'skip_other', { count }))
    .join(' · ');
  const spent = item.usage.input_tokens + item.usage.output_tokens > 0;
  return (
    <div className={styles.facts}>
      {spent && (
        <span>
          {t('imp_usage', {
            input: item.usage.input_tokens,
            output: item.usage.output_tokens,
            cost: Number(item.usage.cost_usd).toFixed(4),
          })}
        </span>
      )}
      {skipped && <span>{t('imp_skipped', { list: skipped })}</span>}
      {item.notice && (
        <span className={styles.notice}>
          {t('imp_notice', { reason: t(codeMessageKey(item.notice)) })}
        </span>
      )}
    </div>
  );
}

const MATCH_KEYS: Record<ImportRow['match'], MessageKey> = {
  memory: 'match_memory',
  pattern: 'match_pattern',
  name: 'match_name',
  ai: 'match_ai',
  unknown: 'match_unknown',
  duplicate: 'match_duplicate',
};

function Rows({ item }: { item: StatementImport }) {
  const { t, lang, numbers } = useI18n();
  const navigate = useNavigate();
  const methods = usePaymentMethods().data ?? [];
  const add = useAddImport();
  const discard = useDiscardImport();
  const toast = useToast();
  const [skip, setSkip] = useState<Set<number>>(() => new Set());
  const [method, setMethod] = useState('');
  const fresh = item.rows.filter((r) => r.match !== 'duplicate' && !skip.has(r.index));
  const byCurrency: Record<string, number> = {};
  for (const row of fresh)
    byCurrency[row.currency] = (byCurrency[row.currency] ?? 0) + row.amount_minor;
  const amounts = Object.entries(byCurrency)
    .map(([c, v]) => formatMoney(v, c, numbers))
    .join(' + ');

  const toggle = (index: number) =>
    setSkip((current) => {
      const next = new Set(current);
      if (next.has(index)) next.delete(index);
      else next.add(index);
      return next;
    });

  return (
    <section className={cx(ui.card, styles.rows)} aria-label={t('imp_rows_title')}>
      <div className={ui.cardHead}>
        <div>
          <h2 className={ui.title}>{t('imp_rows_title')}</h2>
          <p className={ui.sub}>{t('imp_rows_sub')}</p>
        </div>
      </div>
      {item.rows.map((row, i) => {
        const duplicate = row.match === 'duplicate';
        const included = !duplicate && !skip.has(row.index);
        return (
          <div
            key={row.index}
            className={cx(styles.resRow, !included && styles.skipped)}
            style={{ ['--i' as string]: i }}
            data-tip={row.reason ? `${row.name}\n${row.reason}` : undefined}
          >
            <input
              type="checkbox"
              checked={included}
              disabled={duplicate}
              onChange={() => toggle(row.index)}
              aria-label={t('imp_include', { name: row.name })}
            />
            <span className="muted num">{formatDay(row.occurred_on, lang)}</span>
            <code>{row.descriptor}</code>
            <span className={styles.to}>
              <ArrowRight aria-hidden="true" size={14} className="muted" />
              <i
                className="swatch"
                style={{ background: categoryColor(row.category) }}
                aria-hidden="true"
              />
              <b>{row.name}</b>
            </span>
            <span
              className={cx(
                ui.badge,
                (row.match === 'memory' || row.match === 'pattern' || row.match === 'name') &&
                  ui.badgeYou,
                row.match === 'unknown' && ui.badgeReview,
              )}
            >
              {t(MATCH_KEYS[row.match], { pct: row.confidence })}
            </span>
            <span className="num" style={{ fontWeight: 550, textAlign: 'right' }}>
              {formatMoney(row.amount_minor, row.currency, numbers)}
            </span>
          </div>
        );
      })}
      <div className={styles.foot}>
        <span className="muted">
          {t('imp_summary', { count: fresh.length, amounts: amounts || '0' })}
        </span>
        <span className={styles.spacer} />
        <label className="muted" htmlFor="import-method" style={{ fontSize: 12.5 }}>
          {t('imp_paid_with')}
        </label>
        <select
          id="import-method"
          className={ui.input}
          style={{ width: 'auto' }}
          value={method}
          onChange={(event) => setMethod(event.target.value)}
        >
          <option value="">{t('pm_none')}</option>
          {methods.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </select>
        <Button
          onClick={() =>
            discard.mutate(item.id, {
              onSuccess: () => {
                dropFile(item.id);
                navigate('/import');
              },
            })
          }
        >
          {t('imp_discard')}
        </Button>
        <Button
          variant="primary"
          disabled={fresh.length === 0 || add.isPending}
          onClick={() =>
            add.mutate(
              { id: item.id, skip: [...skip], paymentMethodId: method || null },
              {
                onSuccess: (result) => {
                  dropFile(item.id);
                  toast(t('imp_added_title', { count: result.added }));
                },
              },
            )
          }
        >
          {t('imp_add')}
        </Button>
      </div>
    </section>
  );
}

const PASSWORD_CODES = ['pdf_password_needed', 'pdf_password_wrong'];

function Failed({ item }: { item: StatementImport }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const discard = useDiscardImport();
  const aiProblem =
    item.error_code?.startsWith('ai_') || item.error_code === 'model_reads_text_only';
  const file = heldFile(item.id);
  if (file && PASSWORD_CODES.includes(item.error_code ?? '')) {
    return <PasswordForm item={item} file={file} />;
  }
  return (
    <div className={ui.error} role="alert">
      <div>
        <b>{t('imp_failed_title')}</b>
        <p>{t(codeMessageKey(item.error_code))}</p>
      </div>
      <div style={{ display: 'flex', gap: 8 }}>
        {aiProblem && <Button onClick={() => navigate('/settings/ai')}>{t('imp_open_ai')}</Button>}
        <Button
          variant="primary"
          onClick={() =>
            discard.mutate(item.id, {
              onSuccess: () => {
                dropFile(item.id);
                navigate('/import');
              },
            })
          }
        >
          {t('imp_another')}
        </Button>
      </div>
    </div>
  );
}

/** A protected PDF: ask for its password and send the same file again. The password goes with
 * that one upload and isn't kept anywhere. */
function PasswordForm({ item, file }: { item: StatementImport; file: File }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const { startImport } = useShell();
  const discard = useDiscardImport();
  const [password, setPassword] = useState('');
  const wrong = item.error_code === 'pdf_password_wrong';
  return (
    <form
      className={cx(ui.card, styles.password)}
      onSubmit={(event) => {
        event.preventDefault();
        if (!password) return;
        dropFile(item.id);
        discard.mutate(item.id);
        startImport(file, password);
      }}
    >
      <Lock aria-hidden="true" />
      <h2 className={ui.title}>{t('imp_password_title')}</h2>
      <p className="muted">{t('imp_password_body', { name: item.file_name })}</p>
      <label className={ui.field} htmlFor="pdf-password">
        {t('imp_password')}
      </label>
      <input
        id="pdf-password"
        className={ui.input}
        type="password"
        autoComplete="off"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
        aria-invalid={wrong}
      />
      {wrong && (
        <p className={styles.bad} role="alert">
          {t('err_pdf_password_wrong')}
        </p>
      )}
      <div className={styles.row}>
        <Button
          onClick={() =>
            discard.mutate(item.id, {
              onSuccess: () => {
                dropFile(item.id);
                navigate('/import');
              },
            })
          }
        >
          {t('cancel')}
        </Button>
        <Button type="submit" variant="primary" disabled={!password}>
          {t('imp_password_open')}
        </Button>
      </div>
    </form>
  );
}

function Done({ item }: { item: StatementImport }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const askBelow = useMemory().data?.ask_below ?? 90;
  const added = item.rows.filter((r) => r.match !== 'duplicate');
  const review = new Set(
    added
      .filter((r) => r.match === 'unknown' || (r.match === 'ai' && r.confidence < askBelow))
      .map((r) => r.descriptor),
  ).size;
  return (
    <section className={cx(ui.card, styles.done)}>
      <svg viewBox="0 0 74 74" aria-hidden="true">
        <circle cx="37" cy="37" r="33" pathLength={1} />
        <path d="M23 38.5 33 48l19-21" pathLength={1} />
      </svg>
      <h2>{t('imp_added_title', { count: item.added_count })}</h2>
      <p className="muted">
        {review ? t('imp_added_review', { count: review }) : t('imp_added_known')}
      </p>
      <div className={styles.row}>
        <Button variant="primary" onClick={() => navigate('/overview')}>
          {t('imp_see_overview')}
        </Button>
        {review > 0 && <Button onClick={() => navigate('/merchants')}>{t('imp_clarify')}</Button>}
        <Button onClick={() => navigate('/import')}>{t('imp_another')}</Button>
      </div>
    </section>
  );
}
