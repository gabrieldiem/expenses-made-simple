import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import type { StatementImport } from '../src/api/types';
import { EMPTY_MEMORY, makeMe, mockApi, renderApp } from './renderApp';

const row = (index: number, overrides: object) => ({
  index,
  occurred_on: '2026-12-02',
  descriptor: 'COTO CICSA SUC 112',
  currency: 'ARS',
  amount_minor: 1_000_000,
  match: 'memory',
  merchant_id: 'm1',
  name: 'Coto',
  category: 'groceries',
  confidence: 100,
  reason: '',
  ...overrides,
});

function anImport(overrides: Partial<StatementImport>): StatementImport {
  return {
    id: 'i1',
    file_name: 'resumen.pdf',
    media_type: 'application/pdf',
    size_bytes: 1000,
    status: 'ready',
    error_code: null,
    markdown:
      '| Date | Description | Cur | Amount |\n|---|---|---|---|\n| 02/12 | COTO CICSA SUC 112 | ARS | 10.000,00 |',
    rows: [
      row(0, {}),
      row(1, {
        descriptor: 'CURSOR, AI POWERED IDE',
        currency: 'USD',
        amount_minor: 2000,
        match: 'ai',
        merchant_id: null,
        name: 'Cursor',
        category: 'subscriptions',
        confidence: 93,
        reason: 'A code editor.',
      }),
      row(2, { match: 'duplicate' }),
    ],
    added_count: 0,
    notice: null,
    how: 'text',
    model: 'Claude Haiku 5.5',
    skipped: { payment: 1 },
    usage: { input_tokens: 12000, output_tokens: 800, cost_usd: '0.00160000' },
    created_at: '2026-12-08T10:00:00Z',
    finished_at: '2026-12-08T10:00:20Z',
    ...overrides,
  } as StatementImport;
}

const BASE = {
  'GET /api/me': [200, makeMe()] as [number, unknown],
  'GET /api/merchants': [200, EMPTY_MEMORY] as [number, unknown],
  'GET /api/payment-methods': [200, [{ id: 'p1', name: 'Visa Galicia', kind: 'card' }]] as [
    number,
    unknown,
  ],
};

describe('import', () => {
  it('shows what the model wrote and how each row matched, and adds the ones left ticked', async () => {
    const fetchMock = mockApi({
      ...BASE,
      'GET /api/imports/i1': [200, anImport({})],
      'POST /api/imports/i1/add': [200, { added: 1 }],
    });
    renderApp('/import?id=i1');
    expect(await screen.findByText('From memory')).toBeInTheDocument();
    expect(screen.getByText('AI guess 93%')).toBeInTheDocument();
    expect(screen.getByText('Already added')).toBeInTheDocument();
    expect(screen.getByText(/\| 02\/12 \| COTO CICSA SUC 112/)).toBeInTheDocument();
    expect(screen.getByText(/got only the text of the PDF/)).toBeInTheDocument();
    expect(screen.getByText('Left out: payments (1)')).toBeInTheDocument();
    expect(screen.getByText(/US\$ 0\.0016/)).toBeInTheDocument();
    expect(screen.getByLabelText('Include Coto', { selector: ':disabled' })).not.toBeChecked();
    await userEvent.click(screen.getByLabelText('Include Cursor'));
    await userEvent.selectOptions(screen.getByLabelText('Paid with'), 'p1');
    await userEvent.click(screen.getByRole('button', { name: 'Add to my spending' }));
    const call = fetchMock.mock.calls.find(([url]) => url === '/api/imports/i1/add');
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({ skip: [1], payment_method_id: 'p1' });
  });

  it('explains a failure and points to the AI settings when the key is the problem', async () => {
    mockApi({
      ...BASE,
      'GET /api/imports/i1': [
        200,
        anImport({ status: 'failed', error_code: 'ai_not_configured', rows: [], markdown: '' }),
      ],
    });
    renderApp('/import?id=i1');
    expect(await screen.findByText(/no AI key yet/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Open AI settings' })).toBeInTheDocument();
  });

  it('uploads a chosen file with its name and type', async () => {
    const fetchMock = mockApi({
      ...BASE,
      'GET /api/imports': [200, []],
      'POST /api/imports': [202, anImport({ status: 'reading', rows: [], markdown: '' })],
      'GET /api/imports/i1': [200, anImport({ status: 'reading', rows: [], markdown: '' })],
    });
    const { container } = renderApp('/import');
    await screen.findByText('Drop a statement anywhere');
    const input = container.querySelector<HTMLInputElement>('input[type=file]');
    const file = new File(['%PDF'], 'resumen dic.pdf', { type: 'application/pdf' });
    await userEvent.upload(input as HTMLInputElement, file);
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(
          ([url, init]) => url === '/api/imports' && init?.method === 'POST',
        ),
      ).toBe(true),
    );
    const [, init] =
      fetchMock.mock.calls.find(([url, i]) => url === '/api/imports' && i?.method === 'POST') ?? [];
    expect(init?.headers).toMatchObject({
      'Content-Type': 'application/pdf',
      'X-File-Name': 'resumen%20dic.pdf',
    });
    expect(await screen.findByText('Reading the statement…')).toBeInTheDocument();
  });
});

describe('merchant memory', () => {
  it('confirms a guess with the name and category chosen', async () => {
    const waiting = {
      id: 'm9',
      descriptors: [{ id: 'd1', descriptor: 'MERPAGO*4417QR' }],
      emoji: null,
      logo_version: null,
      name: 'Corner kiosk',
      category: 'unsorted',
      status: 'unknown',
      confidence: 38,
      reason: 'A QR payment with only a number.',
      purchases: 3,
      total: 1_500_000,
      trust: 'review',
      needs_review: true,
    };
    const fetchMock = mockApi({
      ...BASE,
      'GET /api/merchants': [200, { ...EMPTY_MEMORY, review: [waiting], known: [waiting] }],
      'POST /api/merchants/m9/confirm': [200, { merchant: { ...waiting, status: 'confirmed' } }],
    });
    renderApp('/merchants');
    const name = await screen.findByLabelText('What should I call it?');
    await userEvent.clear(name);
    await userEvent.type(name, 'Kiosco Pepe');
    await userEvent.click(screen.getByRole('radio', { name: 'Groceries' }));
    await userEvent.click(screen.getByRole('button', { name: 'Confirm and remember' }));
    const call = fetchMock.mock.calls.find(([url]) => url === '/api/merchants/m9/confirm');
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({
      name: 'Kiosco Pepe',
      category: 'groceries',
    });
  });
});
