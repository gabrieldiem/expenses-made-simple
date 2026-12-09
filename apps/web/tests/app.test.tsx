import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import overview from './fixtures/overview.json';
import { EMPTY_MEMORY, makeMe, mockApi, renderApp, SIGNED_OUT } from './renderApp';

const SIGNED_IN = {
  'GET /api/me': [200, makeMe()] as [number, unknown],
  'GET /api/merchants': [200, EMPTY_MEMORY] as [number, unknown],
  'GET /api/overview': [200, overview] as [number, unknown],
};

describe('signing in', () => {
  it('sends the signed out to the login page, which offers the dev sign-in', async () => {
    const fetchMock = mockApi({
      'GET /api/me': SIGNED_OUT,
      'GET /api/auth/options': [200, { google: false, dev_login: true }],
      'POST /api/auth/dev-login': [200, makeMe()],
    });
    renderApp('/overview');
    await userEvent.type(await screen.findByLabelText('Email'), 'gabi@example.com');
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    const login = fetchMock.mock.calls.find(([url]) => url === '/api/auth/dev-login');
    expect(JSON.parse(String(login?.[1]?.body))).toEqual({
      email: 'gabi@example.com',
      language: 'en',
    });
  });

  it('shows why a Google sign-in was refused', async () => {
    mockApi({
      'GET /api/me': SIGNED_OUT,
      'GET /api/auth/options': [200, { google: true, dev_login: false }],
    });
    renderApp('/login?auth_error=closed');
    expect(await screen.findByRole('alert')).toHaveTextContent('only lets certain accounts in');
    expect(await screen.findByRole('link', { name: 'Continue with Google' })).toHaveAttribute(
      'href',
      '/api/auth/google/start?lang=en',
    );
  });

  it('links the privacy policy from sign-in, and shows it without an account', async () => {
    mockApi({
      'GET /api/me': SIGNED_OUT,
      'GET /api/auth/options': [200, { google: true, dev_login: false }],
    });
    renderApp('/login');
    await userEvent.click(await screen.findByRole('link', { name: 'Privacy policy' }));
    expect(await screen.findByRole('heading', { name: 'Limited Use' })).toBeInTheDocument();
  });
});

describe('overview', () => {
  it('leads with the month total, the comparison and every chart card', async () => {
    mockApi(SIGNED_IN);
    renderApp('/overview');
    expect(await screen.findByText('Spent in December so far')).toBeInTheDocument();
    for (const title of [
      'By currency',
      'By card',
      'Fixed vs everyday',
      'Who identified it',
      'Where it went',
      'Month by month',
      'Every day',
      'Top merchants',
      'Weekly rhythm',
      'Recurring charges',
    ]) {
      expect(screen.getByRole('region', { name: title })).toBeInTheDocument();
    }
    const recurring = screen.getByRole('region', { name: 'Recurring charges' });
    expect(within(recurring).getByText('Netflix')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Clarify them' })).toHaveAttribute(
      'href',
      '/merchants',
    );
  });

  it('switches currency from the top bar and asks the api for it', async () => {
    const fetchMock = mockApi({
      ...SIGNED_IN,
      'GET /api/overview?currency=USD': [200, { ...overview, currency: 'USD' }],
    });
    renderApp('/overview');
    await userEvent.click(await screen.findByRole('radio', { name: 'USD' }));
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([url]) => url === '/api/overview?currency=USD')).toBe(true),
    );
  });

  it('invites an empty account to add or import something', async () => {
    mockApi({
      ...SIGNED_IN,
      'GET /api/overview': [
        200,
        { ...overview, days: overview.days.map((d) => ({ ...d, value: 0, count: 0 })) },
      ],
    });
    renderApp('/overview');
    expect(await screen.findByText('Nothing here yet')).toBeInTheDocument();
  });
});

describe('adding an expense by hand', () => {
  it('sends the amount in minor units with the merchant name, category and day', async () => {
    const fetchMock = mockApi({
      ...SIGNED_IN,
      'GET /api/payment-methods': [200, []],
      'GET /api/rates': [200, [{ month: '2026-12', currency: 'ARS', per_usd: '1450' }]],
      'POST /api/transactions': (body) => [201, { ...(body as object), id: 't1' }],
    });
    renderApp('/overview');
    await userEvent.click(await screen.findByRole('button', { name: 'Add expense' }));
    const dialog = await screen.findByRole('dialog', { name: 'Add an expense' });
    await userEvent.type(within(dialog).getByLabelText('Amount'), '14.500');
    expect(within(dialog).getByText(/US\$ 10 at \$ 1\.450 per US\$/)).toBeInTheDocument();
    await userEvent.type(within(dialog).getByLabelText('Where'), 'Feria del barrio');
    await userEvent.click(within(dialog).getByRole('radio', { name: 'Dining' }));
    await userEvent.click(within(dialog).getByRole('button', { name: 'Add expense' }));
    const call = fetchMock.mock.calls.find(
      ([url, init]) => url === '/api/transactions' && init?.method === 'POST',
    );
    expect(JSON.parse(String(call?.[1]?.body))).toMatchObject({
      amount_minor: 1_450_000,
      currency: 'ARS',
      category: 'dining',
      merchant_name: 'Feria del barrio',
    });
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  });

  it('refuses to send without an amount', async () => {
    const fetchMock = mockApi({
      ...SIGNED_IN,
      'GET /api/payment-methods': [200, []],
      'GET /api/rates': [200, []],
    });
    renderApp('/overview');
    await userEvent.click(await screen.findByRole('button', { name: 'Add expense' }));
    await userEvent.click(
      within(await screen.findByRole('dialog')).getByRole('button', { name: 'Add expense' }),
    );
    expect(screen.getByText('Type an amount above zero.')).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([url]) => url === '/api/transactions')).toBe(false);
  });
});

const purchase = (id: string, name: string, card: string | null) => ({
  id,
  occurred_on: '2026-11-03',
  amount_minor: 1_000_000,
  currency: 'ARS',
  value: 1_000_000,
  merchant: {
    id: `m-${id}`,
    name,
    status: 'confirmed',
    confidence: 100,
    emoji: null,
    logo_version: null,
  },
  descriptor: null,
  category: 'groceries',
  trust: 'you',
  payment_method_id: card,
  note: '',
  source: 'import',
});

describe('changing many purchases at once', () => {
  it('gives every purchase shown without a card the card picked, in every month', async () => {
    const fetchMock = mockApi({
      ...SIGNED_IN,
      'GET /api/payment-methods': [200, [{ id: 'p1', name: 'Visa Galicia', kind: 'card' }]],
      'GET /api/transactions': [
        200,
        {
          month: null,
          currency: 'ARS',
          total: 3_000_000,
          items: [
            purchase('t1', 'Coto', null),
            purchase('t2', 'Farmacity', 'p1'),
            purchase('t3', 'YPF', null),
          ],
        },
      ],
      'PATCH /api/transactions': [200, { count: 2 }],
    });
    renderApp('/transactions?month=all');
    expect(await screen.findByText(/All months/)).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText('Paid with'), 'none');
    await userEvent.click(screen.getByLabelText('Select every purchase shown'));
    expect(screen.getByText('2 selected')).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText('Set card…'), 'p1');
    const call = fetchMock.mock.calls.find(
      ([url, init]) => url === '/api/transactions' && init?.method === 'PATCH',
    );
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({
      ids: ['t1', 't3'],
      payment_method_id: 'p1',
    });
    expect(await screen.findByText('Card set on 2 purchases')).toBeInTheDocument();
  });
});

describe('editing a payment method in Settings', () => {
  const AI = {
    provider: 'anthropic',
    model: 'claude-haiku-5-5',
    ask_below: 90,
    key_source: 'server',
    key_hint: null,
    key_unreadable: false,
    zdr_confirmed: true,
    zdr_required: true,
    zdr_ok: true,
  };

  it('changes the kind, and puts a name already taken back with why', async () => {
    const fetchMock = mockApi({
      ...SIGNED_IN,
      'GET /api/ai': [200, AI],
      'GET /api/payment-methods': [
        200,
        [
          { id: 'pm1', name: 'Visa', kind: 'card' },
          { id: 'pm2', name: 'Amex', kind: 'card' },
        ],
      ],
      'PATCH /api/payment-methods/pm1': (body) =>
        (body as { name?: string }).name
          ? [409, { detail: { code: 'payment_method_name_taken' } }]
          : [200, { id: 'pm1', name: 'Visa', kind: 'account' }],
    });
    renderApp('/settings');
    await userEvent.selectOptions(await screen.findByLabelText('What Visa is'), 'account');
    const name = screen.getByLabelText('Rename Visa');
    await userEvent.clear(name);
    await userEvent.type(name, ' amex ');
    await userEvent.tab();

    const sent = fetchMock.mock.calls
      .filter(([url, init]) => url === '/api/payment-methods/pm1' && init?.method === 'PATCH')
      .map(([, init]) => JSON.parse(String(init?.body)) as unknown);
    expect(sent).toEqual([{ kind: 'account' }, { name: 'amex' }]);
    expect(await screen.findByText('You already have one with that name.')).toBeInTheDocument();
    expect(name).toHaveValue('Visa');
  });
});
