/**
 * The landing page's sample statement: made-up purchases, and what reading it gives back. The
 * totals are written out here the way the api would send them, because the web never adds money.
 */
export type SampleLine = {
  date: string;
  descriptor: string;
  currency: string;
  amount_minor: number;
  merchant: string;
  category: string;
  /** How the app knew: merchant memory already had it, or the AI guessed it. */
  how: 'memory' | 'ai';
};

export const SAMPLE_LINES: SampleLine[] = [
  {
    date: '2026-11-02',
    descriptor: 'COTO CICSA SUC 145',
    currency: 'ARS',
    amount_minor: 9_248_055,
    merchant: 'Coto',
    category: 'groceries',
    how: 'memory',
  },
  {
    date: '2026-11-05',
    descriptor: 'NETFLIX.COM',
    currency: 'USD',
    amount_minor: 1_399,
    merchant: 'Netflix',
    category: 'subscriptions',
    how: 'memory',
  },
  {
    date: '2026-11-08',
    descriptor: 'ZARA UNICENTER C.03/06',
    currency: 'ARS',
    amount_minor: 4_583_333,
    merchant: 'Zara',
    category: 'shopping',
    how: 'ai',
  },
  {
    date: '2026-11-12',
    descriptor: 'RAPPI*TURBO',
    currency: 'ARS',
    amount_minor: 2_315_000,
    merchant: 'Rappi Turbo',
    category: 'groceries',
    how: 'ai',
  },
  {
    date: '2026-11-14',
    descriptor: 'MERPAGO*LAPARRILLADEJUAN',
    currency: 'ARS',
    amount_minor: 7_350_000,
    merchant: 'La Parrilla de Juan',
    category: 'dining',
    how: 'ai',
  },
  {
    date: '2026-11-20',
    descriptor: 'UBER *TRIP',
    currency: 'ARS',
    amount_minor: 894_000,
    merchant: 'Uber',
    category: 'transport',
    how: 'memory',
  },
];

/** The month in pesos, by category, with the dollar line converted at the sample month's rate. */
export const SAMPLE_BY_CATEGORY: { category: string; amount_minor: number }[] = [
  { category: 'groceries', amount_minor: 11_563_055 },
  { category: 'dining', amount_minor: 7_350_000 },
  { category: 'shopping', amount_minor: 4_583_333 },
  { category: 'subscriptions', amount_minor: 1_637_000 },
  { category: 'transport', amount_minor: 894_000 },
];

export const SAMPLE_TOTAL_MINOR = 26_027_388;

/** Odd card descriptors and what memory files them under: more than one can name the same place. */
export const SAMPLE_MEMORY: { descriptor: string; merchant: string; category: string }[] = [
  { descriptor: 'DLO*SPOTIFY', merchant: 'Spotify', category: 'subscriptions' },
  { descriptor: 'MERPAGO*KIOSCOELTANO', merchant: 'Kiosco El Tano', category: 'groceries' },
  { descriptor: 'AMZN Mktp US*9F31KX', merchant: 'Amazon', category: 'shopping' },
  { descriptor: 'UBER *TRIP', merchant: 'Uber', category: 'transport' },
  { descriptor: 'PAYU*AR*UBER', merchant: 'Uber', category: 'transport' },
  { descriptor: 'FARMACITY 102', merchant: 'Farmacity', category: 'health' },
];
