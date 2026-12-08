/** The API contract, mirrored from apps/api/src/models. Money is always integer minor units. */

export type Language = 'en' | 'es';
export type Trust = 'you' | 'ai' | 'review';
export type RateKind = 'official' | 'mep' | 'card' | 'own';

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
};

export type MeUpdate = Partial<Omit<Me, 'id' | 'email'>>;

export type AuthOptions = { google: boolean; dev_login: boolean };
export type DevLoginBody = { email: string; language?: Language; display_name?: string };

export type Category = { id: string; color: number };
export type AiModel = { id: string; label: string; tier: 'fast' | 'balanced' | 'capable' };
export type AiProvider = {
  id: string;
  name: string;
  key_hint: string;
  models: AiModel[];
  server_key: boolean;
};
export type Catalog = {
  categories: Category[];
  unsorted: Category;
  currencies: string[];
  providers: AiProvider[];
  max_file_mb: number;
};

export type PaymentMethod = { id: string; name: string; kind: 'card' | 'account' | 'cash' };
export type Rate = { month: string; currency: string; per_usd: string };

export type MerchantRef = {
  id: string;
  name: string;
  descriptor: string | null;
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
  category: string;
  trust: Trust;
  payment_method_id: string | null;
  note: string;
  source: string;
};
export type TransactionList = {
  month: string;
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

export type Merchant = {
  id: string;
  descriptor: string | null;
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
export type ImportMatch = 'memory' | 'pattern' | 'ai' | 'unknown' | 'duplicate';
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
};
export type StatementImport = {
  id: string;
  file_name: string;
  media_type: string;
  size_bytes: number;
  status: ImportStatus;
  error_code: string | null;
  markdown: string;
  rows: ImportRow[];
  added_count: number;
  reading_model: string;
  created_at: string;
  finished_at: string | null;
};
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
  reading_model: string;
  merchant_model: string;
  ask_below: number;
  key_source: 'yours' | 'server' | 'none';
  key_hint: string | null;
  key_unreadable: boolean;
};
export type AiChoices = Pick<
  AiSettings,
  'provider' | 'reading_model' | 'merchant_model' | 'ask_below'
>;
export type PromptKind = 'reading' | 'merchant';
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
  top_merchants: {
    merchant_id: string;
    name: string;
    category: string;
    value: number;
    count: number;
  }[];
  others: number;
  weekdays: { weekday: number; average: number; days: number }[];
  recurring: {
    merchant_id: string;
    name: string;
    category: string;
    day_of_month: number;
    amount_minor: number;
    currency: string;
    value: number | null;
    next_on: string;
  }[];
  insights: Insight[];
};
