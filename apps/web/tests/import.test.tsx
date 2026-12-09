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
  included: true,
  note: '',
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
    card: '',
    payment_method_id: null,
    assistant: { busy: false, notice: null, turns: [] },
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
  it('shows what the model wrote and how each row matched, and saves each change as it goes', async () => {
    const fetchMock = mockApi({
      ...BASE,
      'GET /api/imports/i1': [200, anImport({})],
      'PATCH /api/imports/i1/rows/1': [200, anImport({})],
      'PUT /api/imports/i1/payment-method': [200, anImport({ payment_method_id: 'p1' })],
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
    const bodies = (url: string) =>
      fetchMock.mock.calls
        .filter(([u]) => u === url)
        .map(([, init]) => JSON.parse(String(init?.body)) as unknown);
    await waitFor(() =>
      expect(bodies('/api/imports/i1/rows/1')).toEqual([
        { category: 'shopping' },
        { included: false },
      ]),
    );
    await waitFor(() =>
      expect(bodies('/api/imports/i1/payment-method')).toEqual([{ payment_method_id: 'p1' }]),
    );
    await userEvent.click(screen.getByRole('button', { name: 'Add to my spending' }));
    expect(bodies('/api/imports/i1/add')).toEqual([
      { skip: [], payment_method_id: 'p1', categories: {} },
    ]);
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

const PROPOSED = anImport({
  assistant: {
    busy: false,
    notice: null,
    turns: [
      {
        role: 'assistant',
        text: 'Cursor looks like a cloud bill.',
        proposal: {
          id: 'pr1',
          state: 'open',
          actions: [
            {
              id: 'a1',
              type: 'new_category',
              rows: [],
              value: 'Cloud',
              detail: '',
              why: 'You asked for it',
              state: 'proposed',
            },
            {
              id: 'a2',
              type: 'set_category',
              rows: [1],
              value: 'new:Cloud',
              detail: '',
              why: '',
              state: 'proposed',
            },
            {
              id: 'a3',
              type: 'use_payment_method',
              rows: [],
              value: 'p1',
              detail: '',
              why: 'The card line ends in 4821',
              state: 'proposed',
            },
          ],
          questions: [{ id: 'q1', text: 'Is Zara a gift?', options: ['Yes', 'No'] }],
        },
      },
    ],
  },
});

describe('the AI assistant', () => {
  it('shows its proposal in plain words and applies only the changes left ticked', async () => {
    const fetchMock = mockApi({
      ...BASE,
      'GET /api/imports/i1': [200, PROPOSED],
      'POST /api/imports/i1/assistant/proposals/pr1': [200, anImport({})],
    });
    renderApp('/import?id=i1');
    expect(await screen.findByText('Cursor looks like a cloud bill.')).toBeInTheDocument();
    expect(screen.getByText(/^New category: Cloud/)).toBeInTheDocument();
    expect(screen.getByText('CURSOR, AI POWERED IDE → Cloud')).toBeInTheDocument();
    expect(await screen.findByText(/^Paid with Visa Galicia/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('checkbox', { name: /Paid with Visa Galicia/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Apply (2)' }));
    const call = fetchMock.mock.calls.find(
      ([url]) => url === '/api/imports/i1/assistant/proposals/pr1',
    );
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({ actions: ['a1', 'a2'] });
  });

  it('answers a question with one click, and sends what you write', async () => {
    const fetchMock = mockApi({
      ...BASE,
      'GET /api/imports/i1': [200, PROPOSED],
      'POST /api/imports/i1/assistant': [202, PROPOSED],
    });
    renderApp('/import?id=i1');
    await userEvent.click(await screen.findByRole('button', { name: 'Yes' }));
    await userEvent.type(
      screen.getByRole('textbox', { name: 'Message to the AI' }),
      'EXPRESS is Carrefour Express',
    );
    await userEvent.click(screen.getByRole('button', { name: 'Send' }));
    const sent = fetchMock.mock.calls
      .filter(([url]) => url === '/api/imports/i1/assistant')
      .map(([, init]) => JSON.parse(String(init?.body)) as unknown);
    expect(sent).toEqual([
      { message: 'Is Zara a gift? Yes' },
      { message: 'EXPRESS is Carrefour Express' },
    ]);
  });

  it('keeps its questions after the changes are applied', async () => {
    const applied = {
      ...PROPOSED,
      assistant: {
        ...PROPOSED.assistant,
        turns: PROPOSED.assistant.turns.map((turn) => ({
          ...turn,
          proposal: turn.proposal && {
            ...turn.proposal,
            state: 'answered' as const,
            actions: turn.proposal.actions.map((a) => ({ ...a, state: 'applied' as const })),
          },
        })),
      },
    };
    const fetchMock = mockApi({
      ...BASE,
      'GET /api/imports/i1': [200, applied],
      'POST /api/imports/i1/assistant': [202, applied],
    });
    renderApp('/import?id=i1');
    expect(await screen.findByText('Is Zara a gift?')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Yes' }));
    const call = fetchMock.mock.calls.find(([url]) => url === '/api/imports/i1/assistant');
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({ message: 'Is Zara a gift? Yes' });
  });

  it('renames a line’s merchant on the spot', async () => {
    const fetchMock = mockApi({
      ...BASE,
      'GET /api/imports/i1': [200, anImport({})],
      'PATCH /api/imports/i1/rows/1': [200, anImport({})],
    });
    renderApp('/import?id=i1');
    await userEvent.click(
      await screen.findByRole('button', { name: 'Say who CURSOR, AI POWERED IDE is' }),
    );
    const input = screen.getByRole('textbox', { name: 'Say who CURSOR, AI POWERED IDE is' });
    await userEvent.clear(input);
    await userEvent.type(input, 'Cursor Pro{Enter}');
    const call = fetchMock.mock.calls.find(([url]) => url === '/api/imports/i1/rows/1');
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({ merchant_name: 'Cursor Pro' });
  });
});

describe('the nerd view', () => {
  it('shows each AI call with its system prompt and raw answer, on request', async () => {
    mockApi({
      ...BASE,
      'GET /api/imports/i1': [200, anImport({})],
      'GET /api/imports/i1/inferences': [
        200,
        [
          {
            job: 'reading',
            model: 'moonshotai.kimi-k2.5',
            answered_by: 'moonshotai.kimi-k2.5',
            effort: 'low',
            max_tokens: 16000,
            key_source: 'server',
            at: '2026-12-08T10:00:05Z',
            duration_ms: 4210,
            input_tokens: 12000,
            output_tokens: 800,
            cached_tokens: 0,
            cost_usd: '0.00160000',
            stop_reason: 'stop',
            request_id: 'chatcmpl-1',
            request: {
              model: 'moonshotai.kimi-k2.5',
              messages: [
                { role: 'system', content: 'You copy the transactions on card statements.' },
                { role: 'user', content: [{ type: 'text', text: 'Copy every charge.' }] },
              ],
            },
            response: '| Date | Description | Cur | Amount | Kind |',
          },
        ],
      ],
    });
    renderApp('/import?id=i1');
    expect(screen.queryByText('Raw answer')).not.toBeInTheDocument();
    await userEvent.click(await screen.findByRole('button', { name: 'Nerd view' }));
    expect(await screen.findByText('1. Reading statements')).toBeInTheDocument();
    expect(screen.getByText('You copy the transactions on card statements.')).toBeInTheDocument();
    expect(screen.getByText('| Date | Description | Cur | Amount | Kind |')).toBeVisible();
    expect(screen.getByText('chatcmpl-1')).toBeInTheDocument();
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
