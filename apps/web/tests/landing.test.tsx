import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import { makeMe, mockApi, renderApp, SIGNED_OUT } from './renderApp';

const GUEST: Parameters<typeof mockApi>[0] = {
  'GET /api/me': SIGNED_OUT,
  'GET /api/auth/options': [200, { google: true, dev_login: false }],
};

describe('landing page', () => {
  it('pitches the app to the signed out, with Google sign-in and the legal links', async () => {
    mockApi(GUEST);
    renderApp('/');
    expect(
      await screen.findByRole('heading', { level: 1, name: 'See where your money goes.' }),
    ).toBeInTheDocument();
    const signIns = await screen.findAllByRole('link', { name: 'Continue with Google' });
    expect(signIns[0]).toHaveAttribute('href', '/api/auth/google/start?lang=en');
    const footer = screen.getByRole('contentinfo');
    expect(within(footer).getByRole('link', { name: 'Privacy policy' })).toHaveAttribute(
      'href',
      '/privacy',
    );
  });

  it('reads the sample statement on the page, without the api', async () => {
    mockApi(GUEST);
    renderApp('/');
    await userEvent.click(await screen.findByRole('button', { name: 'Read the sample statement' }));
    const demo = screen.getByRole('region', { name: 'Try it' });
    expect(within(demo).getByText(/6 purchases copied/)).toBeInTheDocument();
    expect(within(demo).getByText('La Parrilla de Juan')).toBeInTheDocument();
  });

  it('sends a member straight to the overview', async () => {
    mockApi({ 'GET /api/me': [200, makeMe()] });
    renderApp('/');
    expect(await screen.findByRole('navigation', { name: /main/i })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'See where your money goes.' })).toBeNull();
  });
});
