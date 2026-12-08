import { QueryClient } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { vi } from 'vitest';

import type { Me } from '../src/api/types';
import { App } from '../src/App';
import { Providers } from '../src/Providers';
import catalog from './fixtures/catalog.json';

/** Render the whole app at `path`, with a fresh query client that never retries. */
export function renderApp(path = '/') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const view = render(
    <Providers client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </Providers>,
  );
  return { ...view, client };
}

export function jsonResponse(status: number, body: unknown): Response {
  return new Response(body === null ? null : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

export function mockFetchJson(status: number, body: unknown) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async () => jsonResponse(status, body));
}

type Reply = [number, unknown] | ((body: unknown) => [number, unknown]);

/**
 * Route fetch calls by "METHOD /api/path" (query string included when the key has one, else
 * ignored). Health and the catalog always answer; anything else unlisted is a 404.
 */
export function mockApi(routes: Record<string, Reply>) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    const reply = routes[`${method} ${url}`] ?? routes[`${method} ${url.split('?')[0]}`];
    if (!reply) {
      if (url === '/api/health') return jsonResponse(200, { status: 'running', database: 'up' });
      if (url === '/api/catalog') return jsonResponse(200, catalog);
      return jsonResponse(404, { detail: 'Not Found' });
    }
    const body = typeof init?.body === 'string' ? (JSON.parse(init.body) as unknown) : undefined;
    const [status, payload] = typeof reply === 'function' ? reply(body) : reply;
    return jsonResponse(status, payload);
  });
}

export function makeMe(overrides: Partial<Me> = {}): Me {
  return {
    id: 'u1',
    email: 'gabi@example.com',
    display_name: 'Gabi',
    language: 'en',
    number_format: 'es-AR',
    main_currency: 'ARS',
    city: 'Buenos Aires',
    statement_language: 'Spanish',
    banks: '',
    about: '',
    rate_kind: 'official',
    ...overrides,
  };
}

export const SIGNED_OUT: [number, unknown] = [401, { detail: { code: 'not_authenticated' } }];
export const EMPTY_MEMORY = { currency: 'ARS', ask_below: 90, review: [], known: [] };
