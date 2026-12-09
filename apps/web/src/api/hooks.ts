/** One hook per endpoint. Components never call fetch or apiRequest directly. */
import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query';

import { ApiError, apiRequest } from './client';
import type {
  AdminUsage,
  Inference,
  TransactionChanges,
  AiChoices,
  AiSettings,
  AiUsage,
  AuthOptions,
  Catalog,
  CategoryItem,
  DevLoginBody,
  ImportSummary,
  Me,
  MeUpdate,
  Memory,
  Merchant,
  NewTransaction,
  Overview,
  PaymentMethod,
  Prompt,
  PromptKind,
  Rate,
  Rule,
  StatementImport,
  Transaction,
  TransactionList,
} from './types';

export const meKey = ['me'] as const;

/** Everything that depends on purchases: refetch after anything changes them. */
function invalidateSpending(client: QueryClient) {
  for (const key of ['overview', 'transactions', 'merchants', 'imports']) {
    void client.invalidateQueries({ queryKey: [key] });
  }
}

// --- Account ---

export function useMe() {
  return useQuery({
    queryKey: meKey,
    queryFn: async ({ signal }) => {
      try {
        return await apiRequest<Me>('/me', { signal });
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
    staleTime: 60_000,
  });
}

export function useAuthOptions() {
  return useQuery({
    queryKey: ['auth', 'options'],
    queryFn: ({ signal }) => apiRequest<AuthOptions>('/auth/options', { signal }),
    staleTime: Infinity,
  });
}

/** Full-page navigation: the API redirects to Google and back, so this is not a fetch. */
export function googleSignInUrl(language: string): string {
  return `/api/auth/google/start?lang=${encodeURIComponent(language)}`;
}

export function useDevLogin() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: DevLoginBody) => apiRequest<Me>('/auth/dev-login', { method: 'POST', body }),
    onSuccess: (me) => {
      client.removeQueries({ predicate: (q) => q.queryKey[0] !== 'me' });
      client.setQueryData(meKey, me);
    },
  });
}

/** Log out and drop every cached answer: the next person must not see this one's. */
export function useLogout() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => apiRequest<null>('/auth/logout', { method: 'POST' }),
    onSettled: () => {
      client.removeQueries({ predicate: (q) => q.queryKey[0] !== 'me' });
      client.setQueryData(meKey, null);
    },
  });
}

export function useUpdateMe() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: MeUpdate) => apiRequest<Me>('/me', { method: 'PATCH', body }),
    onSuccess: (me) => {
      client.setQueryData(meKey, me);
      void client.invalidateQueries({ queryKey: ['prompt'] });
      invalidateSpending(client);
    },
  });
}

export function useDeleteMe() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (confirmEmail: string) =>
      apiRequest<null>('/me', { method: 'DELETE', body: { confirm_email: confirmEmail } }),
    onSuccess: () => {
      client.clear();
      client.setQueryData(meKey, null);
    },
  });
}

export const exportUrl = (format: 'json' | 'csv') => `/api/me/export?format=${format}`;

/** Every category they can file under: the built-in ones, then their own. */
export function useCategories() {
  return useQuery({
    queryKey: ['categories'],
    queryFn: ({ signal }) => apiRequest<CategoryItem[]>('/categories', { signal }),
  });
}

function useCategoriesChanged() {
  const client = useQueryClient();
  return () => {
    for (const key of ['categories', 'overview', 'transactions', 'memory', 'prompt']) {
      void client.invalidateQueries({ queryKey: [key] });
    }
  };
}

export function useAddCategory() {
  const changed = useCategoriesChanged();
  return useMutation({
    mutationFn: (body: { name: string; color?: number }) =>
      apiRequest<CategoryItem>('/categories', { method: 'POST', body }),
    onSuccess: changed,
  });
}

export function useChangeCategory() {
  const changed = useCategoriesChanged();
  return useMutation({
    mutationFn: ({ id, ...body }: { id: string; name?: string; color?: number }) =>
      apiRequest<CategoryItem>(`/categories/${id}`, { method: 'PATCH', body }),
    onSuccess: changed,
  });
}

export function useRemoveCategory() {
  const changed = useCategoriesChanged();
  return useMutation({
    mutationFn: (id: string) => apiRequest<null>(`/categories/${id}`, { method: 'DELETE' }),
    onSuccess: changed,
  });
}

export function useCatalog() {
  return useQuery({
    queryKey: ['catalog'],
    queryFn: ({ signal }) => apiRequest<Catalog>('/catalog', { signal }),
    staleTime: Infinity,
  });
}

// --- Spending ---

export function useOverview(month: string | null, currency: string | null) {
  return useQuery({
    queryKey: ['overview', month, currency],
    queryFn: ({ signal }) => {
      const query = new URLSearchParams();
      if (month) query.set('month', month);
      if (currency) query.set('currency', currency);
      return apiRequest<Overview>(`/overview?${query}`, { signal });
    },
    placeholderData: (previous) => previous,
  });
}

export function useTransactions(month: string | null, currency: string | null) {
  return useQuery({
    queryKey: ['transactions', month, currency],
    queryFn: ({ signal }) => {
      const query = new URLSearchParams();
      if (month) query.set('month', month);
      if (currency) query.set('currency', currency);
      return apiRequest<TransactionList>(`/transactions?${query}`, { signal });
    },
    placeholderData: (previous) => previous,
  });
}

export function useAddTransaction() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: NewTransaction) =>
      apiRequest<Transaction>('/transactions', { method: 'POST', body }),
    onSuccess: () => invalidateSpending(client),
  });
}

export function useChangeTransaction() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: { id: string } & TransactionChanges) =>
      apiRequest<Transaction>(`/transactions/${id}`, { method: 'PATCH', body }),
    onSuccess: () => invalidateSpending(client),
  });
}

/** Set a category, a payment method (null removes it) or both on many purchases at once. */
export function useChangeTransactions() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { ids: string[]; category?: string; payment_method_id?: string | null }) =>
      apiRequest<{ count: number }>('/transactions', { method: 'PATCH', body }),
    onSuccess: () => invalidateSpending(client),
  });
}

export function useDeleteTransactions() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (ids: string[]) =>
      apiRequest<{ count: number }>('/transactions/delete', { method: 'POST', body: { ids } }),
    onSuccess: () => invalidateSpending(client),
  });
}

export function useDeleteTransaction() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiRequest<null>(`/transactions/${id}`, { method: 'DELETE' }),
    onSuccess: () => invalidateSpending(client),
  });
}

export function useMemory() {
  return useQuery({
    queryKey: ['merchants'],
    queryFn: ({ signal }) => apiRequest<Memory>('/merchants', { signal }),
  });
}

export function useConfirmMerchant() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, name, category }: { id: string; name: string; category: string }) =>
      apiRequest<{ merchant: Merchant }>(`/merchants/${id}/confirm`, {
        method: 'POST',
        body: { name, category },
      }),
    onSuccess: () => {
      invalidateSpending(client);
      void client.invalidateQueries({ queryKey: ['prompt'] });
    },
  });
}

/** Rename, recategorize or give an emoji (`null` removes it). */
export function usePatchMerchant() {
  return useMerchantMutation(
    ({ id, ...body }: { id: string; name?: string; category?: string; emoji?: string | null }) =>
      apiRequest<{ merchant: Merchant }>(`/merchants/${id}`, { method: 'PATCH', body }),
  );
}

export function useUploadLogo() {
  return useMerchantMutation(({ id, file }: { id: string; file: File }) =>
    apiRequest<{ merchant: Merchant }>(`/merchants/${id}/logo`, { method: 'PUT', file }),
  );
}

export function useRemoveLogo() {
  return useMerchantMutation((id: string) =>
    apiRequest<{ merchant: Merchant }>(`/merchants/${id}/logo`, { method: 'DELETE' }),
  );
}

/** Move every descriptor and purchase of one merchant into another, and drop the first. */
export function useMergeMerchant() {
  return useMerchantMutation(({ id, into }: { id: string; into: string }) =>
    apiRequest<{ merchant: Merchant }>(`/merchants/${id}/merge`, {
      method: 'POST',
      body: { into },
    }),
  );
}

function useMerchantMutation<T>(request: (body: T) => Promise<{ merchant: Merchant }>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: request,
    onSuccess: () => {
      invalidateSpending(client);
      void client.invalidateQueries({ queryKey: ['prompt'] });
    },
  });
}

export const logoUrl = (merchantId: string, version: number) =>
  `/api/merchants/${merchantId}/logo?v=${version}`;

// --- Imports ---

export function useImports() {
  return useQuery({
    queryKey: ['imports'],
    queryFn: ({ signal }) => apiRequest<ImportSummary[]>('/imports', { signal }),
  });
}

const STILL_READING = ['reading', 'matching'];

/** One import, polled every 1.2 s while it's being read. */
/** The nerd view of an import. `calls` changes whenever a call is added (its tokens so far), so
 * the list follows the assistant without polling. */
export function useImportInferences(id: string, calls: number) {
  return useQuery({
    queryKey: ['imports', id, 'inferences', calls],
    queryFn: ({ signal }) => apiRequest<Inference[]>(`/imports/${id}/inferences`, { signal }),
  });
}

export function useImport(id: string | null) {
  return useQuery({
    queryKey: ['imports', id],
    queryFn: ({ signal }) => apiRequest<StatementImport>(`/imports/${id}`, { signal }),
    enabled: id !== null,
    refetchInterval: (query) => {
      const item = query.state.data;
      if (!item) return false;
      return STILL_READING.includes(item.status) || item.assistant.busy ? 1200 : false;
    },
  });
}

export const uploadKey = ['upload'] as const;

export function useUploadStatement() {
  const client = useQueryClient();
  return useMutation({
    mutationKey: uploadKey,
    mutationFn: ({ file, password, note }: { file: File; password?: string; note?: string }) =>
      apiRequest<StatementImport>('/imports', {
        method: 'POST',
        file,
        headers: {
          'X-File-Name': encodeURIComponent(file.name),
          ...(password ? { 'X-File-Password': encodeURIComponent(password) } : {}),
          ...(note ? { 'X-Read-Note': encodeURIComponent(note) } : {}),
        },
      }),
    onSuccess: (item) => {
      client.setQueryData(['imports', item.id], item);
      void client.invalidateQueries({ queryKey: ['imports'], exact: true });
      void client.invalidateQueries({ queryKey: ['ai', 'usage'] });
    },
  });
}

export function useAddImport() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      skip,
      paymentMethodId,
      categories,
    }: {
      id: string;
      skip: number[];
      paymentMethodId: string | null;
      categories: Record<number, string>;
    }) =>
      apiRequest<{ added: number; already?: number }>(`/imports/${id}/add`, {
        method: 'POST',
        body: { skip, payment_method_id: paymentMethodId, categories },
      }),
    onSuccess: () => invalidateSpending(client),
  });
}

/** Guess the import's merchants and categories again, with what the person said was off. */
/** After a change to an import: show its new state, and refresh what the change may have
 * taught (merchant memory, categories, cards, rules, the prompts that list them). */
function useImportChanged() {
  const client = useQueryClient();
  return (item: StatementImport) => {
    client.setQueryData(['imports', item.id], item);
    for (const key of ['memory', 'categories', 'payment-methods', 'rules', 'prompt']) {
      void client.invalidateQueries({ queryKey: [key] });
    }
  };
}

export type RowChanges = {
  category?: string;
  merchant_name?: string;
  included?: boolean;
  note?: string;
};

export function useChangeImportRow() {
  const changed = useImportChanged();
  return useMutation({
    mutationFn: ({ id, index, changes }: { id: string; index: number; changes: RowChanges }) =>
      apiRequest<StatementImport>(`/imports/${id}/rows/${index}`, {
        method: 'PATCH',
        body: changes,
      }),
    onSuccess: changed,
  });
}

export function useChooseImportMethod() {
  const changed = useImportChanged();
  return useMutation({
    mutationFn: ({ id, methodId }: { id: string; methodId: string | null }) =>
      apiRequest<StatementImport>(`/imports/${id}/payment-method`, {
        method: 'PUT',
        body: { payment_method_id: methodId },
      }),
    onSuccess: changed,
  });
}

/** Say something to the assistant (or nothing, for a fresh look). It answers in the
 * background; useImport polls until it's done. */
export function useAskAssistant() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, message }: { id: string; message: string }) =>
      apiRequest<StatementImport>(`/imports/${id}/assistant`, {
        method: 'POST',
        body: { message },
      }),
    onSuccess: (item) => client.setQueryData(['imports', item.id], item),
  });
}

/** Carry out the proposed actions kept; none dismisses the proposal. */
export function useApplyProposal() {
  const changed = useImportChanged();
  return useMutation({
    mutationFn: ({ id, proposal, actions }: { id: string; proposal: string; actions: string[] }) =>
      apiRequest<StatementImport>(`/imports/${id}/assistant/proposals/${proposal}`, {
        method: 'POST',
        body: { actions },
      }),
    onSuccess: changed,
  });
}

export function useDiscardImport() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiRequest<null>(`/imports/${id}`, { method: 'DELETE' }),
    onSuccess: () => void client.invalidateQueries({ queryKey: ['imports'] }),
  });
}

// --- Settings ---

export function usePaymentMethods() {
  return useQuery({
    queryKey: ['payment-methods'],
    queryFn: ({ signal }) => apiRequest<PaymentMethod[]>('/payment-methods', { signal }),
  });
}

export function useAddPaymentMethod() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { name: string; kind: PaymentMethod['kind'] }) =>
      apiRequest<PaymentMethod>('/payment-methods', { method: 'POST', body }),
    onSuccess: () => void client.invalidateQueries({ queryKey: ['payment-methods'] }),
  });
}

/** Rename one, change its kind, or both. Charts, purchases and the prompts name it. */
export function useChangePaymentMethod() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: { id: string; name?: string; kind?: PaymentMethod['kind'] }) =>
      apiRequest<PaymentMethod>(`/payment-methods/${id}`, { method: 'PATCH', body }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['payment-methods'] });
      void client.invalidateQueries({ queryKey: ['prompt'] });
      invalidateSpending(client);
    },
  });
}

export function useRemovePaymentMethod() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiRequest<null>(`/payment-methods/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['payment-methods'] });
      invalidateSpending(client);
    },
  });
}

export function useRates() {
  return useQuery({
    queryKey: ['rates'],
    queryFn: ({ signal }) => apiRequest<Rate[]>('/rates', { signal }),
  });
}

export function usePutRate() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      month,
      currency,
      perUsd,
    }: {
      month: string;
      currency: string;
      perUsd: string;
    }) =>
      apiRequest<null>(`/rates/${month}/${currency}`, { method: 'PUT', body: { per_usd: perUsd } }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['rates'] });
      invalidateSpending(client);
    },
  });
}

export function useAiSettings() {
  return useQuery({
    queryKey: ['ai'],
    queryFn: ({ signal }) => apiRequest<AiSettings>('/ai', { signal }),
  });
}

function useAiMutation<T>(request: (body: T) => Promise<AiSettings>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: request,
    onSuccess: (settings) => {
      client.setQueryData(['ai'], settings);
      void client.invalidateQueries({ queryKey: ['ai', 'usage'] });
      void client.invalidateQueries({ queryKey: ['prompt'] });
      void client.invalidateQueries({ queryKey: ['merchants'] });
      void client.invalidateQueries({ queryKey: ['overview'] });
    },
  });
}

export const useChooseAi = () =>
  useAiMutation((body: AiChoices) => apiRequest<AiSettings>('/ai', { method: 'PUT', body }));
export const useSaveAiKey = () =>
  useAiMutation((apiKey: string) =>
    apiRequest<AiSettings>('/ai/key', { method: 'PUT', body: { api_key: apiKey } }),
  );
export const useForgetAiKey = () =>
  useAiMutation(() => apiRequest<AiSettings>('/ai/key', { method: 'DELETE' }));

/** The backoffice: every account's AI spend. A 404 for anyone but an admin. */
export function useAdminUsage() {
  return useQuery({
    queryKey: ['admin', 'usage'],
    queryFn: ({ signal }) => apiRequest<AdminUsage>('/admin/usage', { signal }),
  });
}

export function useAiUsage() {
  return useQuery({
    queryKey: ['ai', 'usage'],
    queryFn: ({ signal }) => apiRequest<AiUsage>('/ai/usage', { signal }),
  });
}

export function useCheckAi() {
  return useMutation({ mutationFn: () => apiRequest<null>('/ai/check', { method: 'POST' }) });
}

export function usePrompt(kind: PromptKind) {
  return useQuery({
    queryKey: ['prompt', kind],
    queryFn: ({ signal }) => apiRequest<Prompt>(`/ai/prompts/${kind}`, { signal }),
    placeholderData: (previous) => previous,
  });
}

export function useRules() {
  return useQuery({
    queryKey: ['rules'],
    queryFn: ({ signal }) => apiRequest<Rule[]>('/ai/rules', { signal }),
  });
}

export function useAddRule() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (text: string) => apiRequest<Rule>('/ai/rules', { method: 'POST', body: { text } }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['rules'] });
      void client.invalidateQueries({ queryKey: ['prompt'] });
    },
  });
}

export function useRemoveRule() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiRequest<null>(`/ai/rules/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['rules'] });
      void client.invalidateQueries({ queryKey: ['prompt'] });
    },
  });
}

export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) =>
      apiRequest<{ status: 'running' | 'degraded'; database: 'up' | 'down' }>('/health', {
        signal,
      }),
    refetchInterval: () => (document.visibilityState === 'visible' ? 30_000 : false),
    retry: false,
  });
}
