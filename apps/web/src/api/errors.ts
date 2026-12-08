import type { MessageKey } from '../i18n/en';
import { ApiError } from './client';

/** API error codes (`{"detail": {"code": ...}}`) and the copy each one shows. */
const CODE_MESSAGES: Record<string, MessageKey> = {
  sign_up_closed: 'err_sign_up_closed',
  delete_not_confirmed: 'err_delete_not_confirmed',
  unknown_currency: 'err_unknown_currency',
  unknown_category: 'err_generic',
  invalid_month: 'err_invalid_month',
  invalid_amount: 'err_invalid_amount',
  date_out_of_range: 'err_date_out_of_range',
  payment_method_name_taken: 'err_payment_method_name_taken',
  too_many_rules: 'err_too_many_rules',
  import_not_ready: 'err_import_not_ready',
  file_too_large: 'err_file_too_large',
  file_not_supported: 'err_file_not_supported',
  unknown_model: 'err_unknown_model',
  ai_not_configured: 'err_ai_not_configured',
  ai_key_rejected: 'err_ai_key_rejected',
  ai_busy: 'err_ai_busy',
  ai_unavailable: 'err_ai_unavailable',
  ai_refused: 'err_ai_refused',
  ai_request_rejected: 'err_ai_request_rejected',
  statement_unreadable: 'err_statement_unreadable',
  ai_zdr_unconfirmed: 'err_ai_zdr_unconfirmed',
  too_many_imports: 'err_too_many_imports',
  pdf_password_needed: 'err_pdf_password_needed',
  pdf_password_wrong: 'err_pdf_password_wrong',
  file_unreadable: 'err_file_unreadable',
  cannot_merge_into_itself: 'err_cannot_merge_into_itself',
  image_too_large: 'err_image_too_large',
  image_not_supported: 'err_image_not_supported',
  invalid_emoji: 'err_invalid_emoji',
  ai_keys_not_used: 'err_ai_keys_not_used',
  model_reads_text_only: 'err_model_reads_text_only',
  merchant_not_found: 'err_merchant_not_found',
  unexpected: 'err_generic',
};

export function errorCode(error: unknown): string | null {
  if (!(error instanceof ApiError)) return null;
  const detail = (error.body as { detail?: unknown } | null)?.detail;
  if (detail && typeof detail === 'object' && 'code' in detail) {
    return String((detail as { code: unknown }).code);
  }
  return null;
}

/** The message key for an error code the api sent, or stored on a failed import. */
export function codeMessageKey(code: string | null): MessageKey {
  return (code && CODE_MESSAGES[code]) || 'err_generic';
}

/** The message key for any error thrown by an API hook. */
export function errorMessageKey(error: unknown): MessageKey {
  if (!(error instanceof ApiError)) return 'err_network';
  const code = errorCode(error);
  if (code && CODE_MESSAGES[code]) return CODE_MESSAGES[code];
  if (error.status === 422) return 'err_invalid_input';
  return 'err_generic';
}
