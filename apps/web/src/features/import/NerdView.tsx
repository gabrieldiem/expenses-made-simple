import { Copy } from 'lucide-react';
import { useState } from 'react';

import { useImportInferences } from '../../api/hooks';
import type { Inference, StatementImport } from '../../api/types';
import { Button } from '../../components/Button';
import { cx } from '../../components/cx';
import { QueryState } from '../../components/QueryState';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import type { MessageKey } from '../../i18n/en';
import { formatUsdCost } from '../../i18n/format';
import { LOCALES } from '../../i18n/translate';
import styles from './Import.module.css';

const JOB_KEYS: Record<string, MessageKey> = {
  reading: 'usage_job_reading',
  merchants: 'usage_job_merchants',
  assistant: 'usage_job_assistant',
};

type Message = { role?: unknown; content?: unknown };

/** The request split the way people read it: the system prompt, the conversation, and every
 * other parameter. Anthropic sends the system prompt on its own; Chat Completions as the first
 * message. */
function splitRequest(request: Record<string, unknown>) {
  const { system, messages, ...params } = request;
  const all = Array.isArray(messages) ? (messages as Message[]) : [];
  const first = all.find((m) => m.role === 'system');
  const prompt = typeof system === 'string' ? system : first ? String(first.content) : '';
  return { prompt, messages: all.filter((m) => m.role !== 'system'), params };
}

function Raw({ label, text, open = false }: { label: MessageKey; text: string; open?: boolean }) {
  const { t } = useI18n();
  return (
    <details className={styles.nerdRaw} open={open}>
      <summary>{t(label)}</summary>
      <pre>{text}</pre>
    </details>
  );
}

function Facts({ call }: { call: Inference }) {
  const { t, n, lang } = useI18n();
  const rows: [MessageKey, string][] = [
    ['nerd_model', call.model],
    ['nerd_answered_by', call.answered_by ?? '—'],
    ['nerd_effort', call.effort],
    ['nerd_max_tokens', n(call.max_tokens)],
    ['adm_key', t(call.key_source === 'server' ? 'adm_key_server' : 'adm_key_yours')],
    ['nerd_stop', call.stop_reason ?? '—'],
    ['nerd_request_id', call.request_id ?? '—'],
    ['nerd_at', new Date(call.at).toLocaleTimeString(LOCALES[lang])],
  ];
  return (
    <dl className={styles.nerdFacts}>
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt>{t(label)}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function Call({ call, number }: { call: Inference; number: number }) {
  const { t, n, numbers } = useI18n();
  const [copied, setCopied] = useState(false);
  const seconds = (ms: number) =>
    new Intl.NumberFormat(numbers, { maximumFractionDigits: 1 }).format(ms / 1000);
  const parts = call.request ? splitRequest(call.request) : null;
  const copy = () =>
    void navigator.clipboard
      ?.writeText(JSON.stringify({ ...call }, null, 2))
      .then(() => setCopied(true));
  return (
    <li className={styles.nerdCall}>
      <div className={styles.nerdHead}>
        <b>
          {number}. {t(JOB_KEYS[call.job] ?? 'usage_job_reading')}
        </b>
        <span className="num muted">
          {t('nerd_tokens', {
            input: n(call.input_tokens),
            output: n(call.output_tokens),
            cached: n(call.cached_tokens ?? 0),
          })}
          {call.duration_ms !== null &&
            ` · ${t('nerd_took', { seconds: seconds(call.duration_ms) })}`}
          {` · ${formatUsdCost(call.cost_usd, numbers)}`}
        </span>
        <Button size="small" icon={Copy} onClick={copy}>
          {t(copied ? 'nerd_copied' : 'nerd_copy')}
        </Button>
      </div>
      <Facts call={call} />
      {parts ? (
        <>
          <Raw label="nerd_system" text={parts.prompt} />
          <Raw label="nerd_messages" text={JSON.stringify(parts.messages, null, 2)} />
          <Raw label="nerd_params" text={JSON.stringify(parts.params, null, 2)} />
          <Raw label="nerd_response" text={call.response ?? ''} open />
        </>
      ) : (
        <p className="muted">{t('nerd_no_trace')}</p>
      )}
    </li>
  );
}

/** Every AI call made for this import, word for word: the prompt sent, the raw answer and what
 * the provider said about it. Only here, because only a pending import keeps them. */
export function NerdView({ item }: { item: StatementImport }) {
  const { t } = useI18n();
  const calls = item.usage.input_tokens + item.usage.output_tokens;
  const query = useImportInferences(item.id, calls);
  return (
    <section className={cx(ui.card, styles.nerd)} aria-labelledby="nerd-title">
      <h2 id="nerd-title" className={ui.title}>
        {t('nerd_title')}
      </h2>
      <p className={ui.sub}>{t('nerd_sub')}</p>
      <QueryState query={query}>
        {(inferences) =>
          inferences.length === 0 ? (
            <p className="muted">{t('nerd_empty')}</p>
          ) : (
            <ol className={styles.nerdCalls}>
              {inferences.map((call, i) => (
                <Call key={`${call.at}-${i}`} call={call} number={i + 1} />
              ))}
            </ol>
          )
        }
      </QueryState>
    </section>
  );
}
