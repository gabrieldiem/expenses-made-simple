import { Download, LogOut, Moon, Sun, Trash2 } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useParams } from 'react-router';

import { errorMessageKey } from '../../api/errors';
import {
  exportUrl,
  useAddPaymentMethod,
  useAddRule,
  useAiSettings,
  useCatalog,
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
  useRemovePaymentMethod,
  useRemoveRule,
  useRules,
  useSaveAiKey,
  useUpdateMe,
} from '../../api/hooks';
import type { AiSettings, Catalog, Me, MeUpdate, PromptKind, RateKind } from '../../api/types';
import { Button } from '../../components/Button';
import { cx } from '../../components/cx';
import { LoadingBlock } from '../../components/QueryState';
import { Segmented } from '../../components/Segmented';
import { useTheme } from '../../components/useTheme';
import { useToast } from '../../components/toast';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import type { MessageKey } from '../../i18n/en';
import { monthName, todayIso } from '../../i18n/format';
import type { Language } from '../../i18n/translate';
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
          <RulesCard />
          <CardsCard />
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
  const { t, lang } = useI18n();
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

const TIER_NOTES: Record<string, MessageKey> = {
  fast: 'tier_fast',
  balanced: 'tier_balanced',
  capable: 'tier_capable',
};

function AiCard({ ai, catalog }: { ai: AiSettings; catalog: Catalog }) {
  const { t } = useI18n();
  const choose = useChooseAi();
  const saveKey = useSaveAiKey();
  const forget = useForgetAiKey();
  const check = useCheckAi();
  const [key, setKey] = useState('');
  const [show, setShow] = useState(false);
  const [ask, setAsk] = useState(ai.ask_below);
  const provider = catalog.providers.find((p) => p.id === ai.provider) ?? catalog.providers[0];
  if (!provider) return null;
  const update = (changes: Partial<AiSettings>) =>
    choose.mutate({
      provider: ai.provider,
      reading_model: ai.reading_model,
      merchant_model: ai.merchant_model,
      ask_below: ai.ask_below,
      ...changes,
    });
  const keyStatus: MessageKey = ai.key_unreadable
    ? 'key_unreadable'
    : ai.key_source === 'yours'
      ? 'key_yours'
      : ai.key_source === 'server'
        ? 'key_server'
        : 'key_none';
  const jobs: { id: 'reading_model' | 'merchant_model'; title: MessageKey; body: MessageKey }[] = [
    { id: 'reading_model', title: 'job_reading', body: 'job_reading_body' },
    { id: 'merchant_model', title: 'job_merchant', body: 'job_merchant_body' },
  ];
  return (
    <Section id="ai" title="set_ai" sub="set_ai_sub" index={2}>
      <span className={ui.field}>{t('set_provider')}</span>
      <Segmented
        label={t('set_provider')}
        value={ai.provider}
        onChange={(id) => update({ provider: id })}
        options={catalog.providers.map((p) => ({ value: p.id, label: p.name }))}
      />
      <label className={ui.field} htmlFor="ai-key">
        {t('set_key')}
      </label>
      <form
        className={styles.row}
        onSubmit={(event) => {
          event.preventDefault();
          if (key.trim().length >= 8) saveKey.mutate(key.trim(), { onSuccess: () => setKey('') });
        }}
      >
        <input
          id="ai-key"
          className={cx(ui.input, 'mono')}
          style={{ flex: 1, minWidth: 180, fontSize: 12.5 }}
          type={show ? 'text' : 'password'}
          autoComplete="off"
          spellCheck={false}
          placeholder={provider.key_hint}
          value={key}
          onChange={(event) => setKey(event.target.value)}
        />
        <Button onClick={() => setShow((s) => !s)}>
          {t(show ? 'set_key_hide' : 'set_key_show')}
        </Button>
        <Button
          type="submit"
          variant="primary"
          disabled={key.trim().length < 8 || saveKey.isPending}
        >
          {t('set_key_save')}
        </Button>
      </form>
      <p className={styles.status} role="status">
        {t(keyStatus, { hint: ai.key_hint ?? '' })}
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
      {jobs.map((job) => {
        const model = provider.models.find((m) => m.id === ai[job.id]);
        return (
          <div key={job.id} className={styles.task}>
            <b>{t(job.title)}</b>
            <p>{t(job.body)}</p>
            <Segmented
              label={t(job.title)}
              value={ai[job.id]}
              onChange={(id) => update({ [job.id]: id })}
              options={provider.models.map((m) => ({ value: m.id, label: m.label }))}
            />
            {model && <p className={styles.help}>{t(TIER_NOTES[model.tier] ?? 'tier_fast')}</p>}
          </div>
        );
      })}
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
            onPointerUp={() => ask !== ai.ask_below && update({ ask_below: ask })}
            onKeyUp={() => ask !== ai.ask_below && update({ ask_below: ask })}
          />
          <b className="num" style={{ minWidth: 80, textAlign: 'right' }}>
            {t('set_ask_value', { pct: ask })}
          </b>
        </div>
      </div>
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
    <Section id="rules" title="set_rules" sub="set_rules_sub" index={3}>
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

function CardsCard() {
  const { t } = useI18n();
  const methods = usePaymentMethods().data ?? [];
  const add = useAddPaymentMethod();
  const remove = useRemovePaymentMethod();
  const [name, setName] = useState('');
  const [kind, setKind] = useState<'card' | 'account' | 'cash'>('card');
  return (
    <Section id="cards" title="set_cards" sub="set_cards_sub" index={4}>
      <div style={{ marginTop: 10 }}>
        {methods.map((m) => (
          <div key={m.id} className={styles.rule}>
            <span>
              {m.name} <span className="muted">· {t(`kind_${m.kind}` as MessageKey)}</span>
            </span>
            <button
              type="button"
              className={styles.remove}
              aria-label={`${t('remove')} ${m.name}`}
              onClick={() => remove.mutate(m.id)}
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
          <option value="card">{t('kind_card')}</option>
          <option value="account">{t('kind_account')}</option>
          <option value="cash">{t('kind_cash')}</option>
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

function DataCard({ me }: { me: Me }) {
  const { t } = useI18n();
  const [theme, toggle] = useTheme();
  const logout = useLogout();
  const remove = useDeleteMe();
  const [confirm, setConfirm] = useState('');
  return (
    <Section id="data" title="set_data" sub="set_data_sub" index={5}>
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
