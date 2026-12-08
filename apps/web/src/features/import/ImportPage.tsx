import {
  ArrowRight,
  FileSearch,
  Loader2,
  Lock,
  MessageSquareText,
  Plus,
  RefreshCw,
  Send,
  ShieldCheck,
  Upload,
} from 'lucide-react';
import { useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';
import { useIsMutating } from '@tanstack/react-query';

import { codeMessageKey, errorMessageKey } from '../../api/errors';
import {
  uploadKey,
  useAddImport,
  useAiSettings,
  useCatalog,
  useDiscardImport,
  useImport,
  useImports,
  useMemory,
  usePaymentMethods,
  useRecategorize,
} from '../../api/hooks';
import type { ImportHow, ImportRow, StatementImport } from '../../api/types';
import { Button } from '../../components/Button';
import { categoryColor, categoryOrder } from '../../components/categoryColor';
import { cx } from '../../components/cx';
import { LoadingBlock } from '../../components/QueryState';
import { Segmented } from '../../components/Segmented';
import { useShell } from '../../components/shell';
import { useToast } from '../../components/toast';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import type { MessageKey } from '../../i18n/en';
import { categoryKey, formatDay, formatMoney } from '../../i18n/format';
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
  const { staged, stageImport, openAddExpense } = useShell();
  const catalog = useCatalog().data;
  const recent = useImports().data ?? [];
  const input = useRef<HTMLInputElement>(null);
  const choose = () => input.current?.click();
  return (
    <>
      {staged && !uploading ? <StagedFile file={staged} onChoose={choose} /> : null}
      <input
        ref={input}
        type="file"
        accept={ACCEPT}
        hidden
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) stageImport(file);
          event.target.value = '';
        }}
      />
      {(!staged || uploading) && (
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
        </div>
      )}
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

/** A file chosen but not sent: what it is, who would read it, and the button that sends it.
 * Until then it stays in this tab. */
function StagedFile({ file, onChoose }: { file: File; onChoose: () => void }) {
  const { t, n } = useI18n();
  const { startImport, clearStaged } = useShell();
  const catalog = useCatalog().data;
  const ai = useAiSettings().data;
  const [password, setPassword] = useState('');
  const [note, setNote] = useState('');
  const provider = catalog?.providers.find((p) => p.id === ai?.provider);
  const model = provider?.models.find((m) => m.id === ai?.model) ?? provider?.models[0];
  const pdf = file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf');
  const size =
    file.size < 1024 * 1024
      ? t('imp_staged_kb', { size: Math.max(1, Math.round(file.size / 1024)) })
      : t('imp_staged_mb', { size: n(Math.round((file.size / 1024 / 1024) * 10) / 10) });
  return (
    <form
      className={cx(ui.card, styles.staged)}
      aria-labelledby="staged-title"
      onSubmit={(event) => {
        event.preventDefault();
        startImport(file, {
          ...(password ? { password } : {}),
          ...(note.trim() ? { note: note.trim() } : {}),
        });
      }}
    >
      <div className={styles.stagedHead}>
        <span className={styles.fileType} aria-hidden="true">
          {file.name.split('.').pop()?.slice(0, 4).toUpperCase() || 'FILE'}
        </span>
        <div>
          <h2 id="staged-title" className={ui.title}>
            {t('imp_staged_title')}
          </h2>
          <p className={ui.sub}>
            <b className="mono">{file.name}</b> · {size}
          </p>
        </div>
      </div>
      <p className={styles.stagedNote}>
        <ShieldCheck aria-hidden="true" size={14} />
        {t('imp_staged_sub')}
      </p>
      {model && provider && (
        <p className={styles.help}>
          {t('imp_staged_model', { model: model.label, provider: provider.name })}
        </p>
      )}
      {ai && !ai.zdr_ok && <p className={styles.bad}>{t('err_ai_zdr_unconfirmed')}</p>}
      {pdf && (
        <>
          <label className={ui.field} htmlFor="staged-password">
            {t('imp_staged_password')}
          </label>
          <input
            id="staged-password"
            className={ui.input}
            type="password"
            autoComplete="off"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </>
      )}
      <label className={ui.field} htmlFor="staged-note">
        {t('imp_staged_note')}
      </label>
      <textarea
        id="staged-note"
        className={ui.input}
        rows={2}
        maxLength={500}
        value={note}
        placeholder={t('imp_staged_note_placeholder')}
        onChange={(event) => setNote(event.target.value)}
      />
      <div className={styles.askActions}>
        <Button type="submit" variant="primary" icon={Send}>
          {t('imp_send')}
        </Button>
        <Button onClick={onChoose}>{t('imp_staged_other')}</Button>
        <Button variant="quiet" onClick={clearStaged}>
          {t('cancel')}
        </Button>
      </div>
    </form>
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
      {item.status === 'matching' && <Matching again={item.rows.length > 0} />}
      {item.status === 'ready' && <Rows item={item} />}
    </>
  );
}

function Reading({ item }: { item: StatementImport }) {
  const { t } = useI18n();
  const reading = item.status === 'reading';
  const [view, setView] = useState<'table' | 'raw'>('table');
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
        {!reading && item.markdown && (
          <div className={styles.viewSwitch}>
            <Segmented<'table' | 'raw'>
              label={t('imp_view')}
              value={view}
              onChange={setView}
              options={[
                { value: 'table', label: t('imp_view_table') },
                { value: 'raw', label: t('imp_view_raw') },
              ]}
            />
          </div>
        )}
        {reading ? (
          <div className={styles.markdown} aria-live="polite">
            <span>
              {t('imp_reading')} <span className={styles.caret} />
            </span>
          </div>
        ) : view === 'table' && item.markdown ? (
          <ModelTable markdown={item.markdown} />
        ) : (
          <div className={styles.markdown}>
            {lines.map((line, i) => (
              <div key={i} style={{ ['--i' as string]: i }} className={i < 2 ? 'muted' : undefined}>
                {line}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

/** While merchants and categories are being worked out: the first time after reading, or
 * again after the person's note. The page polls until it's done. */
function Matching({ again }: { again: boolean }) {
  const { t } = useI18n();
  return (
    <section className={cx(ui.card, styles.rows)} aria-busy="true" aria-live="polite">
      <div className={styles.matchingHead}>
        <Loader2 aria-hidden="true" size={18} className={styles.spin} />
        <div>
          <h2 className={ui.title}>{t(again ? 'imp_matching_again' : 'imp_matching')}</h2>
          <p className={ui.sub}>{t('imp_matching_sub')}</p>
        </div>
      </div>
      <LoadingBlock rows={5} />
    </section>
  );
}

const KEPT_KINDS = ['purchase', 'installment'];
const COLUMN_KEYS: Record<string, MessageKey> = {
  date: 'col_date',
  description: 'col_description',
  cur: 'col_currency',
  amount: 'col_amount',
  kind: 'col_type',
};
const KIND_KEYS: Record<string, MessageKey> = {
  purchase: 'line_purchase',
  installment: 'line_installment',
  payment: 'line_payment',
  refund: 'line_refund',
  fee: 'line_fee',
  tax: 'line_tax',
};

/** The model's markdown drawn as a table. Lines it marked as payments, refunds, fees or taxes
 * are greyed: the app leaves those out. Presentation only; the api did the reading. */
function ModelTable({ markdown }: { markdown: string }) {
  const { t } = useI18n();
  const cells = (line: string) =>
    line
      .trim()
      .replace(/^\|/, '')
      .replace(/\|$/, '')
      .split('|')
      .map((cell) => cell.trim());
  const lines = markdown.split('\n').filter((line) => line.trim().startsWith('|'));
  const [head, ...rest] = lines;
  if (!head) return null;
  const header = cells(head);
  const body = rest.filter((line) => !/^\|?\s*:?-{3,}/.test(line.trim())).map(cells);
  const kindAt = header.findIndex((h) => h.toLowerCase() === 'kind');
  return (
    <div className={styles.modelTableWrap}>
      <table className={styles.modelTable}>
        <thead>
          <tr>
            {header.map((h) => {
              const key = COLUMN_KEYS[h.toLowerCase()];
              return (
                <th key={h} scope="col">
                  {key ? t(key) : h}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {body.map((row, i) => {
            const kind = (row[kindAt] ?? '').toLowerCase();
            const leftOut = kindAt >= 0 && !KEPT_KINDS.includes(kind);
            return (
              <tr
                key={i}
                className={leftOut ? styles.leftOut : undefined}
                title={leftOut ? t('imp_left_out') : undefined}
              >
                {row.map((cell, j) => {
                  const kindKey = j === kindAt ? KIND_KEYS[kind] : undefined;
                  return (
                    <td key={j} className={j === row.length - 2 ? 'num' : undefined}>
                      {kindKey ? t(kindKey) : cell}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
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

/** What the app left out of the rundown, and why. */
function ReadingFacts({ item }: { item: StatementImport }) {
  const { t } = useI18n();
  const skipped = Object.entries(item.skipped)
    .map(([reason, count]) => t(SKIP_KEYS[reason] ?? 'skip_other', { count }))
    .join(' · ');
  if (!skipped) return null;
  return (
    <div className={styles.facts}>
      <span>{t('imp_skipped', { list: skipped })}</span>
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
  const { t, numbers } = useI18n();
  const navigate = useNavigate();
  const methods = usePaymentMethods().data ?? [];
  const add = useAddImport();
  const discard = useDiscardImport();
  const toast = useToast();
  const [skip, setSkip] = useState<Set<number>>(() => new Set());
  const [picked, setPicked] = useState<Record<number, string>>({});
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
    <>
      <section className={cx(ui.card, styles.rows)} aria-label={t('imp_rows_title')}>
        <div className={ui.cardHead}>
          <div>
            <h2 className={ui.title}>{t('imp_rows_title')}</h2>
            <p className={ui.sub}>{t('imp_rows_sub')}</p>
          </div>
        </div>
        {item.notice && (
          <p className={styles.notice} role="status">
            {t('imp_notice', { reason: t(codeMessageKey(item.notice)) })}
          </p>
        )}
        {item.rows.map((row, i) => (
          <ReviewRow
            key={row.index}
            row={row}
            index={i}
            included={row.match !== 'duplicate' && !skip.has(row.index)}
            category={picked[row.index] ?? row.category}
            onToggle={() => toggle(row.index)}
            onCategory={(category) => setPicked((p) => ({ ...p, [row.index]: category }))}
          />
        ))}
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
                {
                  id: item.id,
                  skip: [...skip],
                  paymentMethodId: method || null,
                  categories: picked,
                },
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
        <AiCost item={item} />
      </section>
      <AskTheAi item={item} onRecategorized={() => setPicked({})} />
    </>
  );
}

/** What the AI cost for this import so far: reading plus every guess, in tokens and dollars. */
function AiCost({ item }: { item: StatementImport }) {
  const { t, n, numbers } = useI18n();
  const { input_tokens: input, output_tokens: output, cost_usd: cost } = item.usage;
  if (input + output === 0) {
    return <p className={styles.cost}>{t('imp_cost_none')}</p>;
  }
  const dollars = new Intl.NumberFormat(numbers, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 4,
  }).format(Number(cost));
  return (
    <p className={styles.cost}>
      {t('imp_cost', { model: item.model, input: n(input), output: n(output), cost: dollars })}
    </p>
  );
}

type ReviewRowProps = {
  row: ImportRow;
  index: number;
  included: boolean;
  category: string;
  onToggle: () => void;
  onCategory: (category: string) => void;
};

/** One purchase: what the statement says on top; who it is, where it goes and how it was
 * found below, with its category changeable before adding. */
function ReviewRow({ row, index, included, category, onToggle, onCategory }: ReviewRowProps) {
  const { t, lang, numbers } = useI18n();
  const duplicate = row.match === 'duplicate';
  const options = categoryOrder();
  return (
    <div
      className={cx(styles.resRow, !included && styles.skipped)}
      style={{ ['--i' as string]: index }}
    >
      <input
        className={styles.rowCheck}
        type="checkbox"
        checked={included}
        disabled={duplicate}
        onChange={onToggle}
        aria-label={t('imp_include', { name: row.name })}
      />
      <span className={cx(styles.rowDate, 'muted num')}>{formatDay(row.occurred_on, lang)}</span>
      <code className={styles.rowDesc}>{row.descriptor}</code>
      <span className={cx(styles.rowAmount, 'num')}>
        {formatMoney(row.amount_minor, row.currency, numbers)}
      </span>
      <div className={styles.rowDetail}>
        <span
          className={styles.to}
          data-tip={row.reason ? `${row.name}\n${row.reason}` : undefined}
        >
          <ArrowRight aria-hidden="true" size={14} className="muted" />
          <b>{row.name}</b>
        </span>
        <label className={styles.categoryPick}>
          <i
            className="swatch"
            style={{ background: categoryColor(category) }}
            aria-hidden="true"
          />
          <select
            value={category}
            disabled={duplicate}
            aria-label={t('imp_category_for', { name: row.descriptor })}
            onChange={(event) => onCategory(event.target.value)}
          >
            {!options.includes(category) && (
              <option value={category}>{t(categoryKey(category))}</option>
            )}
            {options.map((id) => (
              <option key={id} value={id}>
                {t(categoryKey(id))}
              </option>
            ))}
          </select>
        </label>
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
        {row.installment && (
          <span className={styles.installment}>
            {t(row.installment.left > 0 ? 'imp_installment' : 'imp_installment_last', {
              number: row.installment.number,
              count: row.installment.count,
              left: row.installment.left,
              total: formatMoney(row.installment.total_minor, row.currency, numbers),
            })}
          </span>
        )}
      </div>
    </div>
  );
}

/** Tell the AI what's off and let it try again: categories from the rows already read, or a
 * fresh reading of the same file (the browser still holds it). The note is used once, unless
 * the person keeps it as a rule. */
function AskTheAi({
  item,
  onRecategorized,
}: {
  item: StatementImport;
  onRecategorized: () => void;
}) {
  const { t } = useI18n();
  const toast = useToast();
  const { startImport } = useShell();
  const recategorize = useRecategorize();
  const discard = useDiscardImport();
  const [note, setNote] = useState('');
  const [remember, setRemember] = useState(false);
  const file = heldFile(item.id);
  const ready = note.trim().length >= 3;
  return (
    <section className={cx(ui.card, styles.ask)} aria-labelledby="ask-title">
      <h2 id="ask-title" className={ui.title}>
        <MessageSquareText aria-hidden="true" size={16} className={styles.askIcon} />
        {t('imp_iterate_title')}
      </h2>
      <p className={ui.sub}>{t('imp_iterate_sub')}</p>
      <textarea
        className={ui.input}
        rows={3}
        maxLength={500}
        value={note}
        placeholder={t('imp_iterate_placeholder')}
        aria-label={t('imp_iterate_title')}
        onChange={(event) => setNote(event.target.value)}
      />
      <label className={styles.remember}>
        <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
        {t('imp_iterate_remember')}
      </label>
      <div className={styles.askActions}>
        <Button
          variant="primary"
          icon={RefreshCw}
          disabled={!ready || recategorize.isPending}
          onClick={() =>
            recategorize.mutate(
              { id: item.id, note: note.trim(), remember },
              {
                onSuccess: () => {
                  onRecategorized();
                  toast(t('imp_recategorized'));
                },
              },
            )
          }
        >
          {recategorize.isPending ? t('imp_recategorizing') : t('imp_recategorize')}
        </Button>
        <Button
          icon={FileSearch}
          disabled={!ready || !file || recategorize.isPending}
          onClick={() => {
            if (!file) return;
            dropFile(item.id);
            discard.mutate(item.id);
            startImport(file, { note: note.trim() });
          }}
        >
          {t('imp_reread')}
        </Button>
        {!file && <span className={styles.askHint}>{t('imp_reread_unavailable')}</span>}
      </div>
      {recategorize.isError && (
        <p className={styles.bad} role="alert">
          {t(errorMessageKey(recategorize.error))}
        </p>
      )}
    </section>
  );
}

const PASSWORD_CODES = ['pdf_password_needed', 'pdf_password_wrong'];

function Failed({ item }: { item: StatementImport }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const discard = useDiscardImport();
  const aiProblem = item.error_code?.startsWith('ai_');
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
        startImport(file, { password });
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
