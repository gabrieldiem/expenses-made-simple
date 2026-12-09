/** The API contract, mirrored from apps/api/src/models. Money is always integer minor units. */

export type Language = 'en' | 'es';
export type Trust = 'you' | 'ai' | 'review';
export type RateKind = 'official' | 'mep' | 'card' | 'own';
export type NumberFormat = 'es-AR' | 'en-US';

export type Me = {
  id: string;
  email: string;
  display_name: string;
  language: Language;
  main_currency: string;
  city: string;
  statement_language: string;
  banks: string;
  about: string;
  rate_kind: RateKind;
  number_format: NumberFormat;
  /** Sees the backoffice (ADMIN_EMAILS on the server). */
  is_admin?: boolean;
};

export type MeUpdate = Partial<Omit<Me, 'id' | 'email' | 'is_admin'>>;

export type AuthOptions = { google: boolean; dev_login: boolean };
export type DevLoginBody = { email: string; language?: Language; display_name?: string };

export type Category = { id: string; color: number };
/** A category as one person has it: `name` is theirs for their own, null for a built-in one
 * (named with `cat_<id>`). */
export type CategoryItem = Category & { name: string | null; own: boolean };
export type Pricing = {
  input_per_mtok: string;
  output_per_mtok: string;
  long_context_tokens: number;
  long_input_per_mtok: string;
  long_output_per_mtok: string;
};
export type AiModel = { id: string; label: string; prices: Pricing };
export type AiProvider = {
  id: string;
  name: string;
  key_hint: string;
  /** False when the server signs in on its own (Google Cloud): no key box in Settings. */
  takes_keys: boolean;
  /** What a person can pick from; the first is the default unless `default_model` says. */
  models: AiModel[];
  default_model: string;
  server_key: boolean;
  server_key_has_zdr: boolean;
};
export type Catalog = {
  categories: Category[];
  unsorted: Category;
  currencies: string[];
  providers: AiProvider[];
  max_file_mb: number;
  require_zdr: boolean;
};

export type PaymentMethod = { id: string; name: string; kind: 'card' | 'account' | 'cash' };
export type Rate = { month: string; currency: string; per_usd: string };

/** Who a merchant looks like: a logo (served at /api/merchants/{id}/logo?v=), an emoji, or
 * neither (the first letter). */
export type MerchantLook = { emoji: string | null; logo_version: number | null };
export type MerchantRef = MerchantLook & {
  id: string;
  name: string;
  status: string;
  confidence: number;
};
export type Transaction = {
  id: string;
  occurred_on: string;
  amount_minor: number;
  currency: string;
  value: number | null;
  merchant: MerchantRef;
  descriptor: string | null;
  category: string;
  trust: Trust;
  payment_method_id: string | null;
  note: string;
  source: string;
};
export type TransactionList = {
  /** Null when it lists every month (`month=all`). */
  month: string | null;
  currency: string;
  total: number;
  items: Transaction[];
};
export type NewTransaction = {
  occurred_on: string;
  amount_minor: number;
  currency: string;
  category: string;
  merchant_id?: string;
  merchant_name?: string;
  payment_method_id?: string;
  note?: string;
};

/** What to change on one purchase; `payment_method_id: null` removes it. */
export type TransactionChanges = Partial<
  Omit<NewTransaction, 'payment_method_id' | 'merchant_id' | 'merchant_name'>
> & { payment_method_id?: string | null };

export type Descriptor = { id: string; descriptor: string };
export type Merchant = MerchantLook & {
  id: string;
  descriptors: Descriptor[];
  name: string;
  category: string;
  status: 'confirmed' | 'guessed' | 'unknown';
  confidence: number;
  reason: string;
  purchases: number;
  total: number;
  trust: Trust;
  needs_review: boolean;
};
export type Memory = { currency: string; ask_below: number; review: Merchant[]; known: Merchant[] };

export type ImportStatus = 'reading' | 'matching' | 'ready' | 'added' | 'failed';
export type ImportMatch = 'memory' | 'pattern' | 'name' | 'ai' | 'unknown' | 'duplicate' | 'edited';
export type ImportHow = 'table' | 'text' | 'vision';
export type TokenUsage = { input_tokens: number; output_tokens: number; cost_usd: string };
export type ImportRow = {
  index: number;
  occurred_on: string;
  descriptor: string;
  currency: string;
  amount_minor: number;
  match: ImportMatch;
  merchant_id: string | null;
  name: string;
  category: string;
  confidence: number;
  reason: string;
  kind: 'purchase' | 'installment';
  /** For an installment: which of how many, how many are left, and about what the purchase
   * comes to (the api's sum). */
  installment: { number: number; count: number; left: number; total_minor: number } | null;
  /** Whether it goes in when the import is added, and the note kept with the purchase. */
  included: boolean;
  note: string;
};
export type ActionType =
  | 'set_category'
  | 'set_merchant'
  | 'leave_out'
  | 'put_back'
  | 'add_note'
  | 'use_payment_method'
  | 'new_payment_method'
  | 'new_category'
  | 'add_rule';
/** A change the assistant proposes. `value`: a category id or new:<name>, a merchant name, a
 * note, a payment method id or new:<name>, a new name, or a rule. `why` is the assistant's own
 * words. */
export type ProposedAction = {
  id: string;
  type: ActionType;
  rows: number[];
  value: string;
  detail: string;
  why: string;
  state: 'proposed' | 'applied' | 'skipped' | 'failed';
};
export type AssistantQuestion = { id: string; text: string; options: string[] };
export type Proposal = {
  id: string;
  state: 'open' | 'answered';
  actions: ProposedAction[];
  questions: AssistantQuestion[];
};
export type AssistantTurn = {
  role: 'person' | 'assistant';
  text: string;
  proposal: Proposal | null;
};
export type Assistant = { busy: boolean; notice: string | null; turns: AssistantTurn[] };
export type StatementImport = {
  id: string;
  file_name: string;
  media_type: string;
  size_bytes: number;
  status: ImportStatus;
  error_code: string | null;
  notice: string | null;
  how: ImportHow | null;
  model: string;
  markdown: string;
  /** The card the statement says it's for, and what paid (one of their payment methods). */
  card: string;
  payment_method_id: string | null;
  rows: ImportRow[];
  assistant: Assistant;
  skipped: Record<string, number>;
  added_count: number;
  usage: TokenUsage;
  /** This import may repeat another: most of its lines are on record already (content), or
   * the same file waits in another import (pending). */
  seen_before?: SeenBefore | null;
  created_at: string;
  finished_at: string | null;
};
export type SeenBefore = { kind: 'content' | 'pending'; file_name: string; lines: number };
export type ImportSummary = {
  id: string;
  file_name: string;
  status: ImportStatus;
  rows: number;
  added_count: number;
  created_at: string;
};

export type AiSettings = {
  provider: string;
  model: string;
  ask_below: number;
  key_source: 'yours' | 'server' | 'none';
  key_hint: string | null;
  key_unreadable: boolean;
  zdr_confirmed: boolean;
  zdr_required: boolean;
  zdr_ok: boolean;
};
export type AiChoices = { model?: string; ask_below?: number; zdr_confirmed?: boolean };
export type UsageTotals = TokenUsage & { calls: number };
export type AiUsage = {
  model: string;
  model_label: string;
  input_per_mtok: string;
  output_per_mtok: string;
  this_month: UsageTotals;
  all_time: UsageTotals;
  by_job: Record<string, UsageTotals>;
  by_key: Record<string, UsageTotals>;
  months: { month: string; totals: UsageTotals }[];
  main_currency: string;
  this_month_main: number | null;
  all_time_main: number | null;
};
/** One person (`label`: their email) or one key (`label`: its last four characters, empty for
 * calls from before keys were told apart). */
export type Spender = {
  id: string;
  label: string;
  source: string;
  people: number;
  totals: UsageTotals;
  this_month: UsageTotals;
  last_call: string | null;
};
export type AdminCall = TokenUsage & {
  at: string;
  email: string;
  model: string;
  job: string;
  key_source: string;
  key_hint: string | null;
};
export type AdminUsage = {
  accounts: number;
  this_month: UsageTotals;
  all_time: UsageTotals;
  months: { month: string; totals: UsageTotals; by_job: Record<string, UsageTotals> }[];
  by_job: Record<string, UsageTotals>;
  by_model: Record<string, UsageTotals>;
  people: Spender[];
  keys: Spender[];
  recent: AdminCall[];
};
/** One AI call made for an import, word for word (the nerd view). `request` is the body as
 * sent, with files left out; `request` and `response` are null when the provider gave no trace. */
export type Inference = {
  job: string;
  model: string;
  answered_by: string | null;
  effort: string;
  max_tokens: number;
  key_source: string;
  at: string;
  duration_ms: number | null;
  input_tokens: number;
  output_tokens: number;
  cached_tokens: number | null;
  cost_usd: string;
  stop_reason: string | null;
  request_id: string | null;
  request: Record<string, unknown> | null;
  response: string | null;
};
export type PromptKind = 'reading' | 'merchant' | 'assistant';
export type Prompt = {
  kind: PromptKind;
  model: string;
  segments: { text: string; personal: boolean }[];
  characters: number;
};
export type Rule = { id: string; text: string };

export type Slice = {
  key: string;
  value: number;
  count: number;
  label: string | null;
  original: number | null;
};
export type Insight = { key: string; vars: Record<string, string | number> };
export type Overview = {
  month: string;
  currency: string;
  today: string;
  months: string[];
  in_progress: boolean;
  days_counted: number;
  days_in_month: number;
  total: number;
  previous_month: string | null;
  previous_total: number | null;
  rates: Record<string, string>;
  missing_rates: string[];
  cumulative: number[];
  previous_cumulative: number[];
  tiles: {
    month: string;
    daily_average: number;
    purchases: number;
    largest: number;
    recurring: number;
  }[];
  largest: { merchant_name: string; value: number; occurred_on: string } | null;
  charged_in: Slice[];
  categories: { category: string; value: number; previous_value: number; count: number }[];
  payment_methods: Slice[];
  fixed: Slice[];
  trust: Slice[];
  history: {
    month: string;
    total: number;
    in_progress: boolean;
    by_category: Record<string, number>;
  }[];
  days: { day: string; value: number; count: number }[];
  top_merchants: (MerchantLook & {
    merchant_id: string;
    name: string;
    category: string;
    value: number;
    count: number;
  })[];
  others: number;
  weekdays: { weekday: number; average: number; days: number }[];
  recurring: (MerchantLook & {
    merchant_id: string;
    name: string;
    category: string;
    day_of_month: number;
    amount_minor: number;
    currency: string;
    value: number | null;
    next_on: string;
  })[];
  insights: Insight[];
};
