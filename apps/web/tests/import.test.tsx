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
  kind: 'purchase',
  installment: null,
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
      row(3, {
        descriptor: 'ZARA ALTO PALERMO C.02/06',
        amount_minor: 3_166_667,
        match: 'ai',
        name: 'Zara',
        category: 'shopping',
        kind: 'installment',
        installment: { number: 2, count: 6, left: 4, total_minor: 19_000_002 },
      }),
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
    expect(screen.getByRole('cell', { name: 'COTO CICSA SUC 112' })).toBeInTheDocument();
    expect(
      screen.getByText(
        /AI for this import \(Claude Haiku 5\.5\): 12\.000 tokens in · 800 out · US\$ 0,0016/,
      ),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole('radio', { name: 'Text' }));
    expect(screen.getByText(/\| 02\/12 \| COTO CICSA SUC 112/)).toBeInTheDocument();
    expect(
      screen.getByText(/Installment 2 of 6 · 4 to go · whole purchase ≈ \$ 190\.000/),
    ).toBeInTheDocument();
    await userEvent.selectOptions(
      screen.getByLabelText('Category for CURSOR, AI POWERED IDE'),
      'shopping',
    );
    expect(screen.getByText(/got only the text of the PDF/)).toBeInTheDocument();
    expect(screen.getByText('Left out: payments (1)')).toBeInTheDocument();
    expect(screen.getByLabelText('Include Coto', { selector: ':disabled' })).not.toBeChecked();
    await userEvent.click(screen.getByLabelText('Include Cursor'));
    await userEvent.selectOptions(screen.getByLabelText('Paid with'), 'p1');
    await userEvent.click(screen.getByRole('button', { name: 'Add to my spending' }));
    const call = fetchMock.mock.calls.find(([url]) => url === '/api/imports/i1/add');
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({
      skip: [1],
      payment_method_id: 'p1',
      categories: { 1: 'shopping' },
    });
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

  it('holds a chosen file until Read it, then sends it with its name, type and note', async () => {
    const fetchMock = mockApi({
      ...BASE,
      'GET /api/imports': [200, []],
      'GET /api/ai': [
        200,
        {
          provider: 'anthropic',
          model: 'claude-haiku-5-5',
          ask_below: 90,
          key_source: 'server',
          key_hint: null,
          key_unreadable: false,
          zdr_confirmed: true,
          zdr_required: true,
          zdr_ok: true,
        },
      ],
      'POST /api/imports': [202, anImport({ status: 'reading', rows: [], markdown: '' })],
      'GET /api/imports/i1': [200, anImport({ status: 'reading', rows: [], markdown: '' })],
    });
    const { container } = renderApp('/import');
    await screen.findByText('Drop a statement anywhere');
    const input = container.querySelector<HTMLInputElement>('input[type=file]');
    const file = new File(['%PDF'], 'resumen dic.pdf', { type: 'application/pdf' });
    await userEvent.upload(input as HTMLInputElement, file);
    expect(await screen.findByText('Ready to read')).toBeInTheDocument();
    const posted = () =>
      fetchMock.mock.calls.filter(
        ([url, init]) => url === '/api/imports' && init?.method === 'POST',
      );
    expect(posted()).toHaveLength(0);
    await userEvent.type(
      screen.getByLabelText('Anything the AI should know (optional)'),
      'US dates',
    );
    await userEvent.click(screen.getByRole('button', { name: 'Read it' }));
    await waitFor(() => expect(posted()).toHaveLength(1));
    expect(posted()[0]?.[1]?.headers).toMatchObject({
      'Content-Type': 'application/pdf',
      'X-File-Name': 'resumen%20dic.pdf',
      'X-Read-Note': 'US%20dates',
    });
    expect(await screen.findByText('Reading the statement…')).toBeInTheDocument();
  });
});

describe('working out merchants', () => {
  it('says so while merchants and categories are being worked out', async () => {
    mockApi({ ...BASE, 'GET /api/imports/i1': [200, anImport({ status: 'matching', rows: [] })] });
    renderApp('/import?id=i1');
    expect(await screen.findByText('Working out merchants and categories…')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Add to my spending' })).not.toBeInTheDocument();
  });
});

describe('asking the AI again', () => {
  it('sends the note to guess categories again, and can keep it as a rule', async () => {
    const fetchMock = mockApi({
      ...BASE,
      'GET /api/imports/i1': [200, anImport({})],
      'POST /api/imports/i1/recategorize': [200, anImport({})],
    });
    renderApp('/import?id=i1');
    const note = await screen.findByRole('textbox', { name: 'Not quite right? Tell the AI' });
    await userEvent.type(note, 'Cursor is a subscription');
    await userEvent.click(screen.getByLabelText('Keep it as a rule for next time'));
    await userEvent.click(screen.getByRole('button', { name: 'Guess categories again' }));
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([url]) => url === '/api/imports/i1/recategorize')).toBe(
        true,
      ),
    );
    const call = fetchMock.mock.calls.find(([url]) => url === '/api/imports/i1/recategorize');
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({
      note: 'Cursor is a subscription',
      remember: true,
    });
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
