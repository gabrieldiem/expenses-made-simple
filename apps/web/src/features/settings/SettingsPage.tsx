import { Download, LogOut, Moon, ShieldCheck, Sparkles, Sun, Trash2 } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router';

import { errorMessageKey } from '../../api/errors';
import {
  exportUrl,
  useAddCategory,
  useAddPaymentMethod,
  useAddRule,
  useAiSettings,
  useAiUsage,
  useCatalog,
  useCategories,
  useChangeCategory,
  useChangePaymentMethod,
  useCheckAi,
  useChooseAi,
  useDeleteMe,
  useForgetAiKey,
  useLogout,
  useMe,
  usePaymentMethods,
  usePrompt,
  usePutRate,
  useRates,
  useRemoveCategory,
  useRemovePaymentMethod,
  useRemoveRule,
  useRules,
  useSaveAiKey,
  useUpdateMe,
} from '../../api/hooks';
import type {
  AiSettings,
  Catalog,
  CategoryItem,
  Me,
  MeUpdate,
  PaymentMethod,
  PromptKind,
  RateKind,
  UsageTotals,
} from '../../api/types';
import { Button } from '../../components/Button';
import { categoryLabel } from '../../components/categoryColor';
import { cx } from '../../components/cx';
import { LoadingBlock } from '../../components/QueryState';
import { Segmented } from '../../components/Segmented';
import { useTheme } from '../../components/useTheme';
import { useToast } from '../../components/toast';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import type { MessageKey } from '../../i18n/en';
import { formatMoney, formatUsdCost, monthName, todayIso, usdAmount } from '../../i18n/format';
import type { Language, NumberFormat } from '../../i18n/translate';
import { useChangeLanguage } from '../useProfileLanguage';
import styles from './Settings.module.css';

export function SettingsPage() {
  const { t } = useI18n();
  const me = useMe().data;
  const catalog = useCatalog().data;
  const ai = useAiSettings().data;
  const { section } = useParams();

  useEffect(() => {
    if (section)
      document
        .getElementById(`settings-${section}`)
        ?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, [section, ai]);

  if (!me || !catalog || !ai) return <LoadingBlock rows={6} />;
  return (
    <>
      <p className="muted" style={{ marginBottom: 14 }}>
        {t('set_sub')}
      </p>
      <div className={styles.layout}>
        <div className={styles.column}>
          <ProfileCard me={me} />
          <MoneyCard me={me} catalog={catalog} />
          <AiCard ai={ai} catalog={catalog} />
          <UsageCard />
          <RulesCard />
          <CardsCard />
          <CategoriesCard />
          <DataCard me={me} />
        </div>
        <PromptCard />
      </div>
    </>
  );
}

function Section({
  id,
  title,
  sub,
  index,
  children,
}: {
  id: string;
  title: MessageKey;
  sub: MessageKey;
  index: number;
  children: React.ReactNode;
}) {
  const { t } = useI18n();
  return (
    <section
      id={`settings-${id}`}
      className={ui.card}
      style={{ ['--i' as string]: index, scrollMarginTop: 90 }}
      aria-labelledby={`settings-${id}-title`}
    >
      <h2 id={`settings-${id}-title`} className={ui.title} style={{ fontSize: 15 }}>
        {t(title)}
      </h2>
      <p className={ui.sub} style={{ marginBottom: 6 }}>
        {t(sub)}
      </p>
      {children}
    </section>
  );
}

/** Saves a field 700 ms after the last keystroke, so the prompt preview follows along. */
function useAutosave() {
  const update = useUpdateMe();
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const [saved, setSaved] = useState(false);
  const save = (changes: MeUpdate) => {
    setSaved(false);
    clearTimeout(timer.current);
    timer.current = setTimeout(
      () => update.mutate(changes, { onSuccess: () => setSaved(true) }),
      700,
    );
  };
  return { save, saved, error: update.error };
}

function ProfileCard({ me }: { me: Me }) {
  const { t, lang } = useI18n();
  const changeLanguage = useChangeLanguage();
  const { save, saved } = useAutosave();
  const [values, setValues] = useState({
    display_name: me.display_name,
    city: me.city,
    statement_language: me.statement_language,
    banks: me.banks,
    about: me.about,
  });
  const field = (key: keyof typeof values) => ({
    id: `profile-${key}`,
    className: ui.input,
    value: values[key],
    onChange: (event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
      const next = { ...values, [key]: event.target.value };
      setValues(next);
      if (key !== 'display_name' || next.display_name.trim()) save({ [key]: event.target.value });
    },
  });
  return (
    <Section id="profile" title="set_profile" sub="set_profile_sub" index={0}>
      <div className={styles.two}>
        <div>
          <label className={ui.field} htmlFor="profile-display_name">
            {t('set_name')}
          </label>
          <input {...field('display_name')} maxLength={40} />
        </div>
        <div>
          <label className={ui.field} htmlFor="profile-city">
            {t('set_city')}
          </label>
          <input {...field('city')} maxLength={80} />
        </div>
        <div>
          <label className={ui.field} htmlFor="profile-statement_language">
            {t('set_statement_language')}
          </label>
          <input {...field('statement_language')} maxLength={40} />
        </div>
        <div>
          <label className={ui.field} htmlFor="profile-banks">
            {t('set_banks')}
          </label>
          <input {...field('banks')} maxLength={120} />
        </div>
      </div>
      <label className={ui.field} htmlFor="profile-about">
        {t('set_about')}
      </label>
      <textarea {...field('about')} rows={3} maxLength={1000} />
      <span className={ui.field}>{t('set_app_language')}</span>
      <div className={styles.row}>
        <Segmented<Language>
          label={t('set_app_language')}
          value={lang}
          onChange={changeLanguage}
          options={[
            { value: 'en', label: 'English' },
            { value: 'es', label: 'Español' },
          ]}
        />
        {saved && <span className={styles.saved}>{t('saved')}</span>}
      </div>
    </Section>
  );
}

function lastMonths(count: number): string[] {
  const today = todayIso();
  const [y, m] = [Number(today.slice(0, 4)), Number(today.slice(5, 7))];
  return Array.from({ length: count }, (_, i) => {
    const index = y * 12 + (m - 1) - (count - 1 - i);
    return `${Math.floor(index / 12)}-${String((index % 12) + 1).padStart(2, '0')}`;
  });
}

function MoneyCard({ me, catalog }: { me: Me; catalog: Catalog }) {
  const { t, lang, setNumbers } = useI18n();
  const update = useUpdateMe();
  const rates = useRates().data ?? [];
  const putRate = usePutRate();
  const toast = useToast();
  const months = lastMonths(6);
  const rateCurrencies = [
    ...new Set(['ARS', me.main_currency, ...rates.map((r) => r.currency)]),
  ].filter((c) => c !== 'USD' && catalog.currencies.includes(c));
  const kinds: { value: RateKind; label: MessageKey }[] = [
    { value: 'official', label: 'rate_official' },
    { value: 'mep', label: 'rate_mep' },
    { value: 'card', label: 'rate_card' },
    { value: 'own', label: 'rate_own' },
  ];
  return (
    <Section id="money" title="set_money" sub="set_money_sub" index={1}>
      <span className={ui.field}>{t('set_main_currency')}</span>
      <Segmented
        label={t('set_main_currency')}
        value={me.main_currency}
        onChange={(value) => update.mutate({ main_currency: value })}
        options={catalog.currencies.map((c) => ({ value: c, label: c }))}
      />
      <p className={styles.help}>{t('set_main_currency_help')}</p>
      <span className={ui.field}>{t('set_numbers')}</span>
      <Segmented<NumberFormat>
        label={t('set_numbers')}
        value={me.number_format}
        onChange={(value) => {
          setNumbers(value);
          update.mutate({ number_format: value });
        }}
        options={[
          { value: 'es-AR', label: '1.234,50' },
          { value: 'en-US', label: '1,234.50' },
        ]}
      />
      <p className={styles.help}>{t('set_numbers_help')}</p>
      <label className={ui.field} htmlFor="rate-kind">
        {t('set_rate_kind')}
      </label>
      <select
        id="rate-kind"
        className={ui.input}
        value={me.rate_kind}
        onChange={(event) => update.mutate({ rate_kind: event.target.value as RateKind })}
      >
        {kinds.map((k) => (
          <option key={k.value} value={k.value}>
            {t(k.label)}
          </option>
        ))}
      </select>
      {rateCurrencies.map((currency) => (
        <div key={currency}>
          <span className={ui.field}>{t('set_rates', { currency })}</span>
          <div className={styles.rates}>
            {months.map((month) => {
              const current =
                rates.find((r) => r.month === month && r.currency === currency)?.per_usd ?? '';
              return (
                <div key={`${month}-${current}`}>
                  <label htmlFor={`rate-${currency}-${month}`}>
                    {monthName(month, lang, 'short')}
                  </label>
                  <input
                    id={`rate-${currency}-${month}`}
                    className={ui.input}
                    inputMode="decimal"
                    defaultValue={current}
                    onBlur={(event) => {
                      const value = event.target.value.trim().replace(',', '.');
                      if (value && value !== current && Number(value) > 0) {
                        putRate.mutate(
                          { month, currency, perUsd: value },
                          { onSuccess: () => toast(t('saved')) },
                        );
                      }
                    }}
                  />
                </div>
              );
            })}
          </div>
        </div>
      ))}
      <p className={styles.help}>{t('set_rates_help')}</p>
    </Section>
  );
}

const ZDR_DOCS: Record<string, string> = {
  anthropic: 'https://platform.claude.com/docs/en/manage-claude/api-and-data-retention',
  bedrock: 'https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html',
  vertex:
    'https://docs.cloud.google.com/vertex-ai/generative-ai/docs/vertex-ai-zero-data-retention',
};

/** The same message, worded for the provider: on Bedrock, retention is the AWS account's
 * setting and Anthropic never sees the request. */
const forProvider = (key: string, provider: string) => {
  // Every Bedrock model (Claude, Kimi) shares the Bedrock wording.
  const family = provider.startsWith('bedrock') ? 'bedrock' : provider;
  return (family === 'anthropic' ? key : `${key}_${family}`) as MessageKey;
};

function AiCard({ ai, catalog }: { ai: AiSettings; catalog: Catalog }) {
  const { t, numbers } = useI18n();
  const choose = useChooseAi();
  const saveKey = useSaveAiKey();
  const forget = useForgetAiKey();
  const check = useCheckAi();
  const [ask, setAsk] = useState(ai.ask_below);
  const provider = catalog.providers.find((p) => p.id === ai.provider) ?? catalog.providers[0];
  const model = provider?.models.find((m) => m.id === ai.model) ?? provider?.models[0];
  if (!provider || !model) return null;
  const choice = provider.models.length > 1;
  const keyStatus: MessageKey = !provider.takes_keys
    ? ai.key_source === 'server'
      ? 'key_signed_in'
      : 'key_not_signed_in'
    : ai.key_unreadable
      ? 'key_unreadable'
      : ai.key_source === 'yours'
        ? 'key_yours'
        : ai.key_source === 'server'
          ? 'key_server'
          : 'key_none';
  return (
    <Section id="ai" title="set_ai" sub="set_ai_sub" index={2}>
      <div className={styles.model}>
        <Sparkles aria-hidden="true" />
        <div>
          <b>{model.label}</b>
          {!choice && <span className={styles.only}>{t('ai_model_only')}</span>}
          <p>{t(choice ? 'ai_model_pick_note' : 'ai_model_note')}</p>
          {choice && (
            <select
              className={cx(ui.input, styles.modelPick)}
              aria-label={t('ai_model_pick')}
              value={model.id}
              onChange={(event) => choose.mutate({ model: event.target.value })}
            >
              {provider.models.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </select>
          )}
          <p>{t(forProvider('ai_runs_on', provider.id), { provider: provider.name })}</p>
          <p className={styles.help}>
            {t('ai_price', {
              input: usdAmount(model.prices.input_per_mtok, numbers),
              output: usdAmount(model.prices.output_per_mtok, numbers),
            })}
          </p>
        </div>
      </div>
      {provider.takes_keys && (
        <KeyForm
          hint={provider.key_hint}
          saving={saveKey.isPending}
          onSave={(value, done) => saveKey.mutate(value, { onSuccess: done })}
        />
      )}
      <p className={styles.status} role="status">
        {t(keyStatus, { hint: ai.key_hint ?? '', provider: provider.name })}
      </p>
      <div className={styles.row} style={{ marginTop: 8 }}>
        <Button
          size="small"
          disabled={ai.key_source === 'none' || check.isPending}
          onClick={() => check.mutate()}
        >
          {t('set_key_check')}
        </Button>
        {ai.key_source === 'yours' && (
          <Button size="small" variant="quiet" onClick={() => forget.mutate()}>
            {t('set_key_forget')}
          </Button>
        )}
        <span
          className={cx(styles.status, check.isSuccess && styles.ok, check.isError && styles.bad)}
          role="status"
          style={{ marginTop: 0 }}
        >
          {check.isPending
            ? t('key_checking')
            : check.isSuccess
              ? t('key_ok')
              : check.isError
                ? t(errorMessageKey(check.error))
                : ''}
        </span>
      </div>
      <ZdrBlock ai={ai} onConfirm={(value) => choose.mutate({ zdr_confirmed: value })} />
      <AskAndPrivacy
        ai={ai}
        ask={ask}
        setAsk={setAsk}
        choose={(v) => choose.mutate({ ask_below: v })}
      />
    </Section>
  );
}

/** Where a person pastes their own key, for providers that take one. */
function KeyForm({
  hint,
  saving,
  onSave,
}: {
  hint: string;
  saving: boolean;
  onSave: (key: string, done: () => void) => void;
}) {
  const { t } = useI18n();
  const [key, setKey] = useState('');
  const [show, setShow] = useState(false);
  return (
    <>
      <label className={ui.field} htmlFor="ai-key">
        {t('set_key')}
      </label>
      <form
        className={styles.row}
        onSubmit={(event) => {
          event.preventDefault();
          if (key.trim().length >= 8) onSave(key.trim(), () => setKey(''));
        }}
      >
        <input
          id="ai-key"
          className={cx(ui.input, 'mono')}
          style={{ flex: 1, minWidth: 180, fontSize: 12.5 }}
          type={show ? 'text' : 'password'}
          autoComplete="off"
          spellCheck={false}
          placeholder={hint}
          value={key}
          onChange={(event) => setKey(event.target.value)}
        />
        <Button onClick={() => setShow((s) => !s)}>
          {t(show ? 'set_key_hide' : 'set_key_show')}
        </Button>
        <Button type="submit" variant="primary" disabled={key.trim().length < 8 || saving}>
          {t('set_key_save')}
        </Button>
      </form>
    </>
  );
}

function AskAndPrivacy({
  ai,
  ask,
  setAsk,
  choose,
}: {
  ai: AiSettings;
  ask: number;
  setAsk: (value: number) => void;
  choose: (value: number) => void;
}) {
  const { t } = useI18n();
  return (
    <>
      <div className={styles.task}>
        <b>{t('set_ask')}</b>
        <p>{t('set_ask_body')}</p>
        <div className={styles.row}>
          <input
            className={styles.range}
            type="range"
            min={50}
            max={99}
            value={ask}
            aria-label={t('set_ask')}
            onChange={(event) => setAsk(Number(event.target.value))}
            onPointerUp={() => ask !== ai.ask_below && choose(ask)}
            onKeyUp={() => ask !== ai.ask_below && choose(ask)}
          />
          <b className="num" style={{ minWidth: 80, textAlign: 'right' }}>
            {t('set_ask_value', { pct: ask })}
          </b>
        </div>
      </div>
      <div className={styles.task}>
        <b>
          <ShieldCheck aria-hidden="true" className={styles.inlineIcon} />
          {t('privacy_title')}
        </b>
        <p>{t('privacy_body')}</p>
      </div>
    </>
  );
}

/** Zero Data Retention: required before any statement goes to the model. Your own key needs
 * your confirmation; the server's key needs the operator's (ANTHROPIC_KEY_HAS_ZDR). */
function ZdrBlock({ ai, onConfirm }: { ai: AiSettings; onConfirm: (value: boolean) => void }) {
  const { t } = useI18n();
  const k = (key: string) => forProvider(key, ai.provider);
  const status: MessageKey = !ai.zdr_required
    ? 'zdr_not_required'
    : ai.key_source === 'server'
      ? ai.zdr_ok
        ? k('zdr_server_ok')
        : k('zdr_server_missing')
      : ai.zdr_ok
        ? 'zdr_ok'
        : k('zdr_missing');
  return (
    <div className={cx(styles.task, styles.zdr)}>
      <b>{t(k('zdr_title'))}</b>
      <p>{t(k('zdr_body'))}</p>
      {ai.zdr_required && ai.key_source === 'yours' && (
        <label className={styles.check}>
          <input
            type="checkbox"
            checked={ai.zdr_confirmed}
            onChange={(event) => onConfirm(event.target.checked)}
          />
          <span>{t(k('zdr_confirm'))}</span>
        </label>
      )}
      <p
        className={cx(styles.status, ai.zdr_ok ? styles.ok : styles.bad)}
        role="status"
        data-testid="zdr-status"
      >
        {t(status)}
      </p>
      <a
        className={styles.link}
        href={
          ZDR_DOCS[ai.provider.startsWith('bedrock') ? 'bedrock' : ai.provider] ??
          ZDR_DOCS.anthropic
        }
        target="_blank"
        rel="noreferrer"
      >
        {t(k('zdr_link'))}
      </a>
    </div>
  );
}

function UsageCard() {
  const { t, n, lang, numbers } = useI18n();
  const usage = useAiUsage().data;
  const admin = useMe().data?.is_admin ?? false;
  if (!usage) return null;
  const totals = (label: MessageKey, u: UsageTotals, main: number | null) => (
    <div className={styles.usageTile}>
      <span>{t(label)}</span>
      <b className="num">{formatUsdCost(u.cost_usd, numbers)}</b>
      {main !== null && (
        <small>
          {t('usage_main', {
            amount: formatMoney(main, usage.main_currency, numbers, { cents: true }),
          })}
        </small>
      )}
      <small>{t('usage_tokens', { input: u.input_tokens, output: u.output_tokens })}</small>
      <small>{t('usage_calls', { count: u.calls })}</small>
    </div>
  );
  const busiest = Math.max(...usage.months.map((m) => Number(m.totals.cost_usd)), 0);
  return (
    <Section id="usage" title="set_usage" sub="set_usage_sub" index={3}>
      {usage.all_time.calls === 0 ? (
        <p className="muted" style={{ marginTop: 10 }}>
          {t('usage_empty')}
        </p>
      ) : (
        <>
          <div className={styles.usageTiles}>
            {totals('usage_this_month', usage.this_month, usage.this_month_main)}
            {totals('usage_all_time', usage.all_time, usage.all_time_main)}
          </div>
          <span className={ui.field}>{t('usage_by_job')}</span>
          {(['reading', 'merchants'] as const).map((job) => {
            const u = usage.by_job[job];
            if (!u) return null;
            return (
              <div key={job} className={styles.rule}>
                <span>{t(job === 'reading' ? 'usage_job_reading' : 'usage_job_merchants')}</span>
                <span className="num muted">
                  {n(u.input_tokens + u.output_tokens)} tok · {formatUsdCost(u.cost_usd, numbers)}
                </span>
              </div>
            );
          })}
          <span className={ui.field}>{t('usage_months')}</span>
          <table className={styles.usageMonths}>
            <tbody>
              {usage.months.map((m) => {
                const cost = Number(m.totals.cost_usd);
                return (
                  <tr key={m.month}>
                    <th scope="row">{monthName(m.month, lang, 'short')}</th>
                    <td aria-hidden="true">
                      <i style={{ width: busiest ? `${(cost / busiest) * 100}%` : 0 }} />
                    </td>
                    <td className="num">{n(m.totals.input_tokens + m.totals.output_tokens)}</td>
                    <td className="num">{formatUsdCost(m.totals.cost_usd, numbers)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </>
      )}
      <p className={styles.help}>
        {t('usage_note', {
          model: usage.model_label,
          input: usdAmount(usage.input_per_mtok, numbers),
          output: usdAmount(usage.output_per_mtok, numbers),
        })}
      </p>
      {admin && (
        <p className={styles.help}>
          <Link to="/admin">{t('adm_link')}</Link>
        </p>
      )}
    </Section>
  );
}

function RulesCard() {
  const { t } = useI18n();
  const rules = useRules().data ?? [];
  const add = useAddRule();
  const remove = useRemoveRule();
  const [text, setText] = useState('');
  return (
    <Section id="rules" title="set_rules" sub="set_rules_sub" index={4}>
      <div style={{ marginTop: 10 }}>
        {rules.length === 0 && <p className="muted">{t('set_rules_empty')}</p>}
        {rules.map((rule) => (
          <div key={rule.id} className={styles.rule}>
            <span>{rule.text}</span>
            <button
              type="button"
              className={styles.remove}
              aria-label={t('set_rules_remove')}
              onClick={() => remove.mutate(rule.id)}
            >
              ×
            </button>
          </div>
        ))}
      </div>
      <form
        className={styles.row}
        style={{ marginTop: 8 }}
        onSubmit={(event) => {
          event.preventDefault();
          if (text.trim().length >= 3) add.mutate(text.trim(), { onSuccess: () => setText('') });
        }}
      >
        <input
          className={ui.input}
          style={{ flex: 1, minWidth: 200 }}
          maxLength={300}
          placeholder={t('set_rules_placeholder')}
          aria-label={t('set_rules_placeholder')}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <Button type="submit" disabled={text.trim().length < 3}>
          {t('set_rules_add')}
        </Button>
      </form>
      {add.isError && (
        <p className={cx(styles.status, styles.bad)}>{t(errorMessageKey(add.error))}</p>
      )}
    </Section>
  );
}

const KINDS: PaymentMethod['kind'][] = ['card', 'account', 'cash'];

function KindOptions() {
  const { t } = useI18n();
  return KINDS.map((kind) => (
    <option key={kind} value={kind}>
      {t(`kind_${kind}`)}
    </option>
  ));
}

/** One payment method: rename it (on leaving the field), change its kind, or delete it.
 * Its purchases follow, since they point at it. */
function PaymentMethodRow({ method, onRemove }: { method: PaymentMethod; onRemove: () => void }) {
  const { t } = useI18n();
  const change = useChangePaymentMethod();
  const [name, setName] = useState(method.name);
  return (
    <>
      <div className={cx(styles.rule, styles.centered)}>
        <input
          className={styles.inlineName}
          value={name}
          maxLength={40}
          aria-label={t('set_cards_rename', { name: method.name })}
          onChange={(event) => setName(event.target.value)}
          onBlur={() => {
            if (name.trim() && name.trim() !== method.name)
              change.mutate(
                { id: method.id, name: name.trim() },
                { onError: () => setName(method.name) },
              );
            else setName(method.name);
          }}
        />
        <select
          className={styles.inlineKind}
          value={method.kind}
          aria-label={t('set_cards_kind', { name: method.name })}
          onChange={(event) =>
            change.mutate({ id: method.id, kind: event.target.value as PaymentMethod['kind'] })
          }
        >
          <KindOptions />
        </select>
        <button
          type="button"
          className={styles.remove}
          aria-label={`${t('remove')} ${method.name}`}
          onClick={onRemove}
        >
          ×
        </button>
      </div>
      {change.isError && (
        <p className={cx(styles.status, styles.bad)}>{t(errorMessageKey(change.error))}</p>
      )}
    </>
  );
}

function CardsCard() {
  const { t } = useI18n();
  const methods = usePaymentMethods().data ?? [];
  const add = useAddPaymentMethod();
  const remove = useRemovePaymentMethod();
  const [name, setName] = useState('');
  const [kind, setKind] = useState<'card' | 'account' | 'cash'>('card');
  return (
    <Section id="cards" title="set_cards" sub="set_cards_sub" index={5}>
      <div style={{ marginTop: 10 }}>
        {methods.map((m) => (
          <PaymentMethodRow
            key={`${m.id}-${m.name}`}
            method={m}
            onRemove={() => remove.mutate(m.id)}
          />
        ))}
      </div>
      <form
        className={styles.row}
        style={{ marginTop: 8 }}
        onSubmit={(event) => {
          event.preventDefault();
          if (name.trim())
            add.mutate({ name: name.trim(), kind }, { onSuccess: () => setName('') });
        }}
      >
        <input
          className={ui.input}
          style={{ flex: 1, minWidth: 160 }}
          maxLength={40}
          placeholder={t('set_cards_name')}
          aria-label={t('set_cards_name')}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <select
          className={ui.input}
          style={{ width: 'auto' }}
          value={kind}
          aria-label={t('add_paid_with')}
          onChange={(event) => setKind(event.target.value as typeof kind)}
        >
          <KindOptions />
        </select>
        <Button type="submit" disabled={!name.trim()}>
          {t('set_cards_add')}
        </Button>
      </form>
      {add.isError && (
        <p className={cx(styles.status, styles.bad)}>{t(errorMessageKey(add.error))}</p>
      )}
    </Section>
  );
}

const SLOTS = [1, 2, 3, 4, 5, 6, 7, 8];

/** One category of theirs: rename it, give it another of the chart colors, or delete it
 * (asked twice: its merchants become Unsorted). */
function OwnCategoryRow({ category }: { category: CategoryItem }) {
  const { t } = useI18n();
  const change = useChangeCategory();
  const remove = useRemoveCategory();
  const [name, setName] = useState(category.name ?? '');
  const [confirming, setConfirming] = useState(false);
  const next = SLOTS[(SLOTS.indexOf(category.color) + 1) % SLOTS.length] ?? 1;
  return (
    <div className={styles.rule}>
      <button
        type="button"
        className={styles.swatchButton}
        aria-label={t('set_categories_color', { name: category.name ?? '' })}
        onClick={() => change.mutate({ id: category.id, color: next })}
      >
        <i className="swatch" style={{ background: `var(--c${category.color})` }} />
      </button>
      <input
        className={styles.inlineName}
        value={name}
        maxLength={40}
        aria-label={t('set_categories_rename', { name: category.name ?? '' })}
        onChange={(event) => setName(event.target.value)}
        onBlur={() => {
          if (name.trim() && name.trim() !== category.name)
            change.mutate({ id: category.id, name: name.trim() });
          else setName(category.name ?? '');
        }}
      />
      {confirming ? (
        <Button size="small" variant="danger" onClick={() => remove.mutate(category.id)}>
          {t('set_categories_delete')}
        </Button>
      ) : (
        <button
          type="button"
          className={styles.remove}
          aria-label={`${t('remove')} ${category.name ?? ''}`}
          onClick={() => setConfirming(true)}
        >
          ×
        </button>
      )}
    </div>
  );
}

function CategoriesCard() {
  const { t } = useI18n();
  const categories = useCategories().data ?? [];
  const add = useAddCategory();
  const [name, setName] = useState('');
  const own = categories.filter((c) => c.own);
  const builtIn = categories.filter((c) => !c.own);
  return (
    <Section id="categories" title="set_categories" sub="set_categories_sub" index={6}>
      <p className={styles.help}>
        {t('set_categories_built_in', {
          list: builtIn.map((c) => categoryLabel(c.id, t)).join(', '),
        })}
      </p>
      <div style={{ marginTop: 10 }}>
        {own.map((c) => (
          <OwnCategoryRow key={`${c.id}-${c.name}`} category={c} />
        ))}
      </div>
      <form
        className={styles.row}
        style={{ marginTop: 8 }}
        onSubmit={(event) => {
          event.preventDefault();
          if (name.trim()) add.mutate({ name: name.trim() }, { onSuccess: () => setName('') });
        }}
      >
        <input
          className={ui.input}
          style={{ flex: 1, minWidth: 160 }}
          maxLength={40}
          placeholder={t('set_categories_name')}
          aria-label={t('set_categories_name')}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <Button type="submit" disabled={!name.trim()}>
          {t('set_categories_add')}
        </Button>
      </form>
      {add.isError && (
        <p className={cx(styles.status, styles.bad)}>{t(errorMessageKey(add.error))}</p>
      )}
    </Section>
  );
}

function DataCard({ me }: { me: Me }) {
  const { t } = useI18n();
  const [theme, toggle] = useTheme();
  const logout = useLogout();
  const remove = useDeleteMe();
  const [confirm, setConfirm] = useState('');
  return (
    <Section id="data" title="set_data" sub="set_data_sub" index={7}>
      <div className={styles.row} style={{ marginTop: 10 }}>
        <a className={ui.button} href={exportUrl('json')} download>
          <Download aria-hidden="true" />
          {t('set_export_json')}
        </a>
        <a className={ui.button} href={exportUrl('csv')} download>
          <Download aria-hidden="true" />
          {t('set_export_csv')}
        </a>
        <Button icon={theme === 'dark' ? Sun : Moon} onClick={toggle}>
          {t(theme === 'dark' ? 'theme_light' : 'theme_dark')}
        </Button>
        <Button icon={LogOut} onClick={() => logout.mutate()}>
          {t('log_out')}
        </Button>
      </div>
      <div className={styles.danger}>
        <b>{t('set_delete')}</b>
        <p className={styles.help}>{t('set_delete_body', { email: me.email })}</p>
        <form
          className={styles.row}
          style={{ marginTop: 8 }}
          onSubmit={(event) => {
            event.preventDefault();
            remove.mutate(confirm);
          }}
        >
          <input
            className={ui.input}
            style={{ flex: 1, minWidth: 200 }}
            type="email"
            aria-label={t('set_delete')}
            placeholder={me.email}
            value={confirm}
            onChange={(event) => setConfirm(event.target.value)}
          />
          <Button
            type="submit"
            variant="danger"
            icon={Trash2}
            disabled={confirm.trim().toLowerCase() !== me.email}
          >
            {t('set_delete_confirm')}
          </Button>
        </form>
        {remove.isError && (
          <p className={cx(styles.status, styles.bad)}>{t(errorMessageKey(remove.error))}</p>
        )}
      </div>
    </Section>
  );
}

function PromptCard() {
  const { t } = useI18n();
  const toast = useToast();
  const [kind, setKind] = useState<PromptKind>('merchant');
  const prompt = usePrompt(kind).data;
  const text = prompt?.segments.map((s) => s.text).join('') ?? '';
  return (
    <section
      className={cx(ui.card, styles.promptCard)}
      style={{ ['--i' as string]: 1 }}
      aria-labelledby="prompt-title"
    >
      <h2 id="prompt-title" className={ui.title} style={{ fontSize: 15 }}>
        {t('prompt_title')}
      </h2>
      <p className={ui.sub}>{t('prompt_sub')}</p>
      <div style={{ marginTop: 10 }}>
        <Segmented<PromptKind>
          label={t('prompt_title')}
          value={kind}
          onChange={setKind}
          options={[
            { value: 'reading', label: t('prompt_reading') },
            { value: 'merchant', label: t('prompt_merchant') },
            { value: 'assistant', label: t('prompt_assistant') },
          ]}
        />
      </div>
      <div className={styles.prompt} aria-live="polite">
        {prompt ? (
          prompt.segments.map((s, i) =>
            s.personal ? (
              <mark key={`${i}-${s.text}`}>{s.text}</mark>
            ) : (
              <span key={i}>{s.text}</span>
            ),
          )
        ) : (
          <LoadingBlock rows={4} />
        )}
      </div>
      <div className={styles.promptFoot}>
        <span>{prompt && t('prompt_meta', { model: prompt.model, chars: prompt.characters })}</span>
        <Button
          size="small"
          onClick={() =>
            void navigator.clipboard
              ?.writeText(text)
              .then(() => toast(t('prompt_copied')))
              .catch(() => undefined)
          }
        >
          {t('prompt_copy')}
        </Button>
      </div>
    </section>
  );
}
