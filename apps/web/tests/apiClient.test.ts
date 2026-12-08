import { describe, expect, it, vi } from 'vitest';

import { ApiError, apiRequest, isConnectionError } from '../src/api/client';
import { mockFetchJson } from './renderApp';

describe('apiRequest', () => {
  it('requests the /api path on the same origin with the session cookie', async () => {
    const fetchMock = mockFetchJson(200, { ok: true });
    await expect(apiRequest('/me')).resolves.toEqual({ ok: true });
    const [url, init] = fetchMock.mock.calls[0] ?? [];
    expect(url).toBe('/api/me');
    expect(init).toMatchObject({ method: 'GET', credentials: 'same-origin' });
  });

  it('sends JSON bodies', async () => {
    const fetchMock = mockFetchJson(201, { id: 1 });
    await apiRequest('/things', { method: 'POST', body: { a: 1 } });
    const init = fetchMock.mock.calls[0]?.[1];
    expect(init?.body).toBe('{"a":1}');
    expect(init?.headers).toMatchObject({ 'Content-Type': 'application/json' });
  });

  it('throws ApiError with the status and parsed body', async () => {
    mockFetchJson(422, { detail: 'bad' });
    const error = await apiRequest('/x').catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 422, body: { detail: 'bad' } });
  });

  it('accepts empty responses', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status: 204 }));
    await expect(apiRequest('/x', { method: 'DELETE' })).resolves.toBeNull();
  });
});

describe('A request with no answer', () => {
  /** A fetch that hangs until its signal gives up, like one bar of signal. */
  function hangingFetch() {
    return vi.spyOn(globalThis, 'fetch').mockImplementation(
      (_input, init) =>
        new Promise((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => reject(init.signal?.reason));
        }),
    );
  }

  /** Stands in for AbortSignal.timeout, so the test decides when time is up. */
  function controlTimeouts() {
    const timers: { ms: number; controller: AbortController }[] = [];
    vi.spyOn(AbortSignal, 'timeout').mockImplementation((ms) => {
      const controller = new AbortController();
      timers.push({ ms, controller });
      return controller.signal;
    });
    return timers;
  }

  it('gives up after 15 seconds, as a connection error worth retrying', async () => {
    hangingFetch();
    const timers = controlTimeouts();
    const request = apiRequest('/me').catch((e: unknown) => e);
    expect(timers.map((t) => t.ms)).toEqual([15_000]);
    timers[0]?.controller.abort(new DOMException('timed out', 'TimeoutError'));
    const error = await request;
    expect(error).toMatchObject({ name: 'TimeoutError' });
    expect(isConnectionError(error)).toBe(true);
  });

  it('gives an upload a minute, and still stops when the caller does', async () => {
    hangingFetch();
    const timers = controlTimeouts();
    const caller = new AbortController();
    const file = new Blob(['x'], { type: 'image/png' });
    const request = apiRequest('/me/avatar', { method: 'PUT', file, signal: caller.signal }).catch(
      (e: unknown) => e,
    );
    expect(timers.map((t) => t.ms)).toEqual([60_000]);
    caller.abort(new DOMException('left the page', 'AbortError'));
    expect(await request).toMatchObject({ name: 'AbortError' });
  });
});
