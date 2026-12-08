import { Navigate, Route, Routes } from 'react-router';

import { AppShell } from './components/AppShell';
import { Gate } from './features/auth/Gate';
import { LoginPage } from './features/auth/LoginPage';
import { ImportPage } from './features/import/ImportPage';
import { PrivacyPage, TermsPage } from './features/legal/LegalPages';
import { MerchantsPage } from './features/merchants/MerchantsPage';
import { NotFoundPage } from './features/NotFoundPage';
import { OverviewPage } from './features/overview/OverviewPage';
import { SettingsPage } from './features/settings/SettingsPage';
import { TransactionsPage } from './features/transactions/TransactionsPage';

export function App() {
  return (
    <Routes>
      <Route index element={<Navigate to="/overview" replace />} />
      <Route path="privacy" element={<PrivacyPage />} />
      <Route path="terms" element={<TermsPage />} />
      <Route element={<Gate allow="guest" />}>
        <Route path="login" element={<LoginPage />} />
      </Route>
      <Route element={<Gate allow="member" />}>
        <Route element={<AppShell />}>
          <Route path="overview" element={<OverviewPage />} />
          <Route path="transactions" element={<TransactionsPage />} />
          <Route path="import" element={<ImportPage />} />
          <Route path="merchants" element={<MerchantsPage />} />
          <Route path="settings/:section?" element={<SettingsPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  );
}
