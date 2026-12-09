import { AlertTriangle, Check, FileSearch, Loader2, Minus, Send, Sparkles } from 'lucide-react';
import { useState, type KeyboardEvent } from 'react';

import { codeMessageKey, errorMessageKey } from '../../api/errors';
import {
  useApplyProposal,
  useAskAssistant,
  useDiscardImport,
  usePaymentMethods,
} from '../../api/hooks';
import type {
  AssistantQuestion,
  AssistantTurn,
  PaymentMethod,
  Proposal,
  ProposedAction,
  StatementImport,
} from '../../api/types';
import { Button } from '../../components/Button';
import { categoryLabel } from '../../components/categoryColor';
import { cx } from '../../components/cx';
import { useShell } from '../../components/shell';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import type { MessageKey } from '../../i18n/en';
import { dropFile, heldFile } from './heldFiles';
import styles from './Import.module.css';

const NEW = 'new:';
const SHOWN_LINES = 2;

type T = (key: MessageKey, vars?: Record<string, string | number>) => string;

/** The lines an action is about, by what the statement printed. */
function linesOf(item: StatementImport, rows: number[], t: T): string {
  const named = rows
    .map((index) => item.rows.find((r) => r.index === index)?.descriptor)
    .filter((d): d is string => Boolean(d));
  const shown = named.slice(0, SHOWN_LINES).join(', ');
  const more = named.length - SHOWN_LINES;
  return more > 0 ? `${shown} ${t('as_more', { n: more })}` : shown;
}

const NEW_METHOD_KEYS: Record<string, MessageKey> = {
  card: 'as_new_card',
  account: 'as_new_account',
  cash: 'as_new_cash',
};

/** One proposed change in plain words, from its type and values (the api sends codes and
 * ids; the words are the app's). */
function describe(
  action: ProposedAction,
  item: StatementImport,
  methods: PaymentMethod[],
  t: T,
): string {
  const lines = linesOf(item, action.rows, t);
  const newName = action.value.startsWith(NEW) ? action.value.slice(NEW.length) : null;
  switch (action.type) {
    case 'set_category':
      return t('as_set_category', { lines, category: newName ?? categoryLabel(action.value, t) });
    case 'set_merchant':
      return t('as_set_merchant', { lines, name: action.value });
    case 'leave_out':
      return t('as_leave_out', { lines });
    case 'put_back':
      return t('as_put_back', { lines });
    case 'add_note':
      return t('as_add_note', { lines, note: action.value });
    case 'use_payment_method':
      return t('as_use_method', {
        name: newName ?? methods.find((m) => m.id === action.value)?.name ?? '?',
      });
    case 'new_payment_method':
      return t(NEW_METHOD_KEYS[action.detail] ?? 'as_new_card', { name: action.value });
    case 'new_category':
      return t('as_new_category', { name: action.value });
    case 'add_rule':
      return t('as_add_rule', { rule: action.value });
  }
}

const STATE_KEYS: Record<ProposedAction['state'], MessageKey> = {
  proposed: 'as_state_proposed',
  applied: 'as_state_applied',
  skipped: 'as_state_skipped',
  failed: 'as_state_failed',
};

function StateIcon({ state }: { state: ProposedAction['state'] }) {
  if (state === 'applied') return <Check aria-hidden="true" size={14} />;
  if (state === 'failed') return <AlertTriangle aria-hidden="true" size={14} />;
  return <Minus aria-hidden="true" size={14} />;
}

type ProposalProps = {
  item: StatementImport;
  proposal: Proposal;
  busy: boolean;
  /** Whether its questions still wait for an answer: nobody wrote after this turn. */
  answerable: boolean;
  onAnswer: (text: string) => void;
};

/** What one answer proposes: changes to keep or untick, then Apply; questions with options to
 * click. Once applied or dismissed, what happened to each change. Its questions stay either
 * way: applying the changes doesn't answer them. */
function ProposalView({ item, proposal, busy, answerable, onAnswer }: ProposalProps) {
  const { t } = useI18n();
  const methods = usePaymentMethods().data ?? [];
  const apply = useApplyProposal();
  const [kept, setKept] = useState<Set<string>>(() => new Set(proposal.actions.map((a) => a.id)));
  const open = proposal.state === 'open';
  const toggle = (id: string) =>
    setKept((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  const send = (actions: string[]) => apply.mutate({ id: item.id, proposal: proposal.id, actions });

  return (
    <div className={styles.proposal}>
      {proposal.actions.length > 0 && (
        <ul className={styles.actions}>
          {proposal.actions.map((action) => (
            <li key={action.id} className={cx(!open && styles[`action_${action.state}`])}>
              {open ? (
                <label>
                  <input
                    type="checkbox"
                    checked={kept.has(action.id)}
                    onChange={() => toggle(action.id)}
                  />
                  <span>
                    {describe(action, item, methods, t)}
                    {action.why && <small>{action.why}</small>}
                  </span>
                </label>
              ) : (
                <span className={styles.outcome}>
                  <StateIcon state={action.state} />
                  <span>
                    {describe(action, item, methods, t)}
                    <small>{t(STATE_KEYS[action.state])}</small>
                  </span>
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
      {open && proposal.actions.length > 0 && (
        <div className={styles.askActions}>
          <Button
            variant="primary"
            size="small"
            icon={Check}
            disabled={kept.size === 0 || apply.isPending}
            onClick={() => send([...kept])}
          >
            {t('as_apply', { count: kept.size })}
          </Button>
          <Button size="small" disabled={apply.isPending} onClick={() => send([])}>
            {t('as_dismiss')}
          </Button>
        </div>
      )}
      {apply.isError && (
        <p className={styles.bad} role="alert">
          {t(errorMessageKey(apply.error))}
        </p>
      )}
      {proposal.questions.map((question) => (
        <QuestionView
          key={question.id}
          question={question}
          disabled={busy || !answerable}
          onAnswer={onAnswer}
        />
      ))}
    </div>
  );
}

function QuestionView({
  question,
  disabled,
  onAnswer,
}: {
  question: AssistantQuestion;
  disabled: boolean;
  onAnswer: (text: string) => void;
}) {
  return (
    <div className={styles.question}>
      <p>{question.text}</p>
      <div className={styles.options}>
        {question.options.map((option) => (
          <button
            key={option}
            type="button"
            className={ui.chip}
            disabled={disabled}
            onClick={() => onAnswer(`${question.text} ${option}`)}
          >
            {option}
          </button>
        ))}
      </div>
    </div>
  );
}

function TurnView(
  props: { item: StatementImport; turn: AssistantTurn; busy: boolean; last: boolean } & {
    onAnswer: (text: string) => void;
  },
) {
  const { item, turn, busy, last, onAnswer } = props;
  if (turn.role === 'person') {
    return <li className={styles.you}>{turn.text}</li>;
  }
  return (
    <li className={styles.them}>
      {turn.text && <p>{turn.text}</p>}
      {turn.proposal && (
        <ProposalView
          item={item}
          proposal={turn.proposal}
          busy={busy}
          answerable={last}
          onAnswer={onAnswer}
        />
      )}
    </li>
  );
}

/** The assistant: it sees the whole import and what the app knows, proposes changes to apply
 * with one click, and asks when it isn't sure. Nothing changes until the person applies. */
export function Assistant({ item }: { item: StatementImport }) {
  const { t } = useI18n();
  const ask = useAskAssistant();
  const discard = useDiscardImport();
  const { startImport } = useShell();
  const [message, setMessage] = useState('');
  const { busy, notice, turns } = item.assistant;
  const thinking = busy || ask.isPending;
  const file = heldFile(item.id);

  const send = (text: string) =>
    ask.mutate({ id: item.id, message: text.trim() }, { onSuccess: () => setMessage('') });
  const onKey = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && message.trim()) {
      event.preventDefault();
      send(message);
    }
  };

  return (
    <section className={cx(ui.card, styles.ask)} aria-labelledby="assistant-title">
      <h2 id="assistant-title" className={ui.title}>
        <Sparkles aria-hidden="true" size={16} className={styles.askIcon} />
        {t('as_title')}
      </h2>
      <p className={ui.sub}>{t('as_sub')}</p>
      {turns.length > 0 && (
        <ol className={styles.thread} aria-label={t('as_title')}>
          {turns.map((turn, i) => (
            <TurnView
              key={i}
              item={item}
              turn={turn}
              busy={thinking}
              last={i === turns.length - 1}
              onAnswer={send}
            />
          ))}
        </ol>
      )}
      {thinking && (
        <p className={styles.thinking} role="status">
          <Loader2 aria-hidden="true" size={15} className={styles.spin} />
          {t('as_thinking')}
        </p>
      )}
      {notice && !thinking && (
        <p className={styles.bad} role="alert">
          {t('as_failed', { reason: t(codeMessageKey(notice)) })}
        </p>
      )}
      <textarea
        className={ui.input}
        rows={2}
        maxLength={1000}
        value={message}
        placeholder={t('as_placeholder')}
        aria-label={t('as_message')}
        onChange={(event) => setMessage(event.target.value)}
        onKeyDown={onKey}
      />
      <div className={styles.askActions}>
        <Button
          variant="primary"
          icon={Send}
          disabled={!message.trim() || thinking}
          onClick={() => send(message)}
        >
          {t('as_send')}
        </Button>
        {turns.length === 0 && (
          <Button icon={Sparkles} disabled={thinking} onClick={() => send('')}>
            {t('as_look')}
          </Button>
        )}
        <Button
          icon={FileSearch}
          disabled={!message.trim() || !file || thinking}
          onClick={() => {
            if (!file) return;
            dropFile(item.id);
            discard.mutate(item.id);
            startImport(file, { note: message.trim() });
          }}
        >
          {t('imp_reread')}
        </Button>
        <span className={styles.askHint}>{file ? t('as_hint') : t('imp_reread_unavailable')}</span>
      </div>
      {ask.isError && (
        <p className={styles.bad} role="alert">
          {t(errorMessageKey(ask.error))}
        </p>
      )}
    </section>
  );
}
