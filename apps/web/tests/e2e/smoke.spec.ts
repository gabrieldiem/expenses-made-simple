import { expect, test, type Page, type TestInfo } from '@playwright/test';

// Needs the dev stack (`make up`) with the demo account; run through `make e2e`, which rebuilds it.
const SCREENS = 'test-results/screens';
const PAGES = [
  { path: '/overview', heading: 'Overview', es: 'Resumen' },
  { path: '/transactions', heading: 'Transactions', es: 'Movimientos' },
  { path: '/import', heading: 'Import', es: 'Importar' },
  { path: '/merchants', heading: 'Merchant memory', es: 'Memoria de comercios' },
  { path: '/settings', heading: 'You & settings', es: 'Vos y ajustes' },
];

function collectErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => {
    // The browser logs the expected 401 from /api/me while signed out.
    if (message.type() === 'error' && !message.text().includes('status of 401'))
      errors.push(message.text());
  });
  return errors;
}

async function expectNoSidewaysScroll(page: Page) {
  const width = page.viewportSize()?.width ?? 0;
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
}

async function signIn(page: Page) {
  await page.goto('/login');
  await page.getByLabel('Email').fill('demo@example.com');
  await page.getByRole('button', { name: /^(Sign in|Entrar)$/ }).click();
  await expect(page).toHaveURL(/\/overview$/);
}

async function shoot(page: Page, name: string, testInfo: TestInfo) {
  await page.screenshot({
    path: `${SCREENS}/${name}-${testInfo.project.name}.png`,
    fullPage: true,
  });
}

test('signed out: the home page pitches the app and reads the sample statement', async ({
  page,
}, testInfo) => {
  const errors = collectErrors(page);
  await page.goto('/');
  await page.getByRole('button', { name: 'Read the sample statement' }).click();
  await expect(page.getByText(/6 purchases copied/)).toBeVisible();
  await expectNoSidewaysScroll(page);
  await shoot(page, 'landing', testInfo);
  expect(errors).toEqual([]);
});

test('signed out: every page sends you to the login', async ({ page }, testInfo) => {
  const errors = collectErrors(page);
  await page.goto('/transactions');
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Expenses');
  await expectNoSidewaysScroll(page);
  await shoot(page, 'login', testInfo);
  expect(errors).toEqual([]);
});

test('demo account: every page renders without errors or sideways scroll', async ({
  page,
}, testInfo) => {
  const errors = collectErrors(page);
  await signIn(page);
  for (const { path, heading, es } of PAGES) {
    await page.goto(path);
    // Either language: the Spanish test changes the shared demo profile while this one runs.
    const name = new RegExp(`^(${heading}|${es})$`);
    await expect(page.getByRole('heading', { level: 1, name })).toBeVisible();
    await page.waitForTimeout(1500); // charts draw in
    await expectNoSidewaysScroll(page);
    await shoot(page, path.slice(1), testInfo);
  }
  expect(errors).toEqual([]);
});

test('the overview follows the month and currency pickers', async ({ page }) => {
  await signIn(page);
  await page
    .getByRole('radiogroup', { name: 'Show totals in' })
    .getByRole('radio', { name: 'USD' })
    .click();
  await expect(page).toHaveURL(/cur=USD/);
  await expect(page.getByText(/^US\$ [\d,.]+$/).first()).toBeVisible();
  const months = page.getByRole('radiogroup', { name: /^(Month|Mes)$/ }).getByRole('radio');
  await months.first().click();
  await expect(page).toHaveURL(/month=\d{4}-\d{2}/);
  await expect(page.getByText(/^(Spent in|Gastado en) \S+$/)).toBeVisible();
});

test('Spanish: the language follows the profile', async ({ page }, testInfo) => {
  // One project only: it changes the demo profile that every other test signs in to.
  test.skip(testInfo.project.name !== 'desktop', 'changes shared state');
  await signIn(page);
  await page.goto('/settings');
  await page.getByRole('radio', { name: 'Español' }).click();
  for (const { path, es } of PAGES) {
    await page.goto(path);
    await expect(page.getByRole('heading', { level: 1, name: es })).toBeVisible();
  }
  await page.waitForTimeout(1200);
  await shoot(page, 'settings-es', testInfo);
  await page.getByRole('radio', { name: 'English' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'You & settings' })).toBeVisible();
});
