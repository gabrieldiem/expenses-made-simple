"""Domain exception → HTTP error with a machine-readable code (`{"detail": {"code": ...}}`)."""

from fastapi import Request, status
from fastapi.responses import JSONResponse

from services import errors as e

_STATUS_AND_CODE: dict[type[Exception], tuple[int, str]] = {
    e.NotAuthenticated: (status.HTTP_401_UNAUTHORIZED, "not_authenticated"),
    e.SignUpClosed: (status.HTTP_403_FORBIDDEN, "sign_up_closed"),
    e.DeleteNotConfirmed: (status.HTTP_422_UNPROCESSABLE_CONTENT, "delete_not_confirmed"),
    e.UnknownCurrency: (status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_currency"),
    e.UnknownCategory: (status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_category"),
    e.CategoryNotFound: (status.HTTP_404_NOT_FOUND, "category_not_found"),
    e.CategoryNameTaken: (status.HTTP_409_CONFLICT, "category_name_taken"),
    e.InvalidMonth: (status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_month"),
    e.InvalidAmount: (status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_amount"),
    e.DateOutOfRange: (status.HTTP_422_UNPROCESSABLE_CONTENT, "date_out_of_range"),
    e.TransactionNotFound: (status.HTTP_404_NOT_FOUND, "transaction_not_found"),
    e.MerchantNotFound: (status.HTTP_404_NOT_FOUND, "merchant_not_found"),
    e.PaymentMethodNotFound: (status.HTTP_404_NOT_FOUND, "payment_method_not_found"),
    e.PaymentMethodNameTaken: (status.HTTP_409_CONFLICT, "payment_method_name_taken"),
    e.RuleNotFound: (status.HTTP_404_NOT_FOUND, "rule_not_found"),
    e.TooManyRules: (status.HTTP_409_CONFLICT, "too_many_rules"),
    e.ImportNotFound: (status.HTTP_404_NOT_FOUND, "import_not_found"),
    e.ImportNotReady: (status.HTTP_409_CONFLICT, "import_not_ready"),
    e.ImportRowNotFound: (status.HTTP_404_NOT_FOUND, "import_row_not_found"),
    e.AssistantBusy: (status.HTTP_409_CONFLICT, "assistant_busy"),
    e.ProposalNotFound: (status.HTTP_404_NOT_FOUND, "proposal_not_found"),
    e.FileTooLarge: (status.HTTP_413_CONTENT_TOO_LARGE, "file_too_large"),
    e.FileNotSupported: (status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "file_not_supported"),
    e.UnknownModel: (status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_model"),
    e.UnknownProvider: (status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_provider"),
    e.AiNotConfigured: (status.HTTP_409_CONFLICT, "ai_not_configured"),
    e.AiKeyRejected: (status.HTTP_422_UNPROCESSABLE_CONTENT, "ai_key_rejected"),
    e.AiBusy: (status.HTTP_429_TOO_MANY_REQUESTS, "ai_busy"),
    e.AiAnswerUnreadable: (status.HTTP_502_BAD_GATEWAY, "ai_answer_unreadable"),
    e.AiUnavailable: (status.HTTP_503_SERVICE_UNAVAILABLE, "ai_unavailable"),
    e.AiRefused: (status.HTTP_422_UNPROCESSABLE_CONTENT, "ai_refused"),
    e.AiRequestRejected: (status.HTTP_422_UNPROCESSABLE_CONTENT, "ai_request_rejected"),
    e.StatementUnreadable: (status.HTTP_422_UNPROCESSABLE_CONTENT, "statement_unreadable"),
    e.AiZdrUnconfirmed: (status.HTTP_409_CONFLICT, "ai_zdr_unconfirmed"),
    e.TooManyImports: (status.HTTP_429_TOO_MANY_REQUESTS, "too_many_imports"),
    e.PdfPasswordNeeded: (status.HTTP_422_UNPROCESSABLE_CONTENT, "pdf_password_needed"),
    e.PdfPasswordWrong: (status.HTTP_422_UNPROCESSABLE_CONTENT, "pdf_password_wrong"),
    e.FileUnreadable: (status.HTTP_422_UNPROCESSABLE_CONTENT, "file_unreadable"),
    e.CannotMergeIntoItself: (status.HTTP_422_UNPROCESSABLE_CONTENT, "cannot_merge_into_itself"),
    e.ImageTooLarge: (status.HTTP_413_CONTENT_TOO_LARGE, "image_too_large"),
    e.ImageNotSupported: (status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "image_not_supported"),
    e.InvalidEmoji: (status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_emoji"),
    e.AiKeysNotUsed: (status.HTTP_409_CONFLICT, "ai_keys_not_used"),
    e.AdminOnly: (status.HTTP_404_NOT_FOUND, "not_found"),
    e.AiRetentionNotNone: (status.HTTP_409_CONFLICT, "ai_retention_not_none"),
}


async def handle_domain_error(_request: Request, error: Exception) -> JSONResponse:
    """Registered on the app for DomainError. Unmapped domain errors are a bug: re-raise."""
    mapped = _STATUS_AND_CODE.get(type(error))
    if mapped is None:
        raise error
    status_code, code = mapped
    return JSONResponse(status_code=status_code, content={"detail": {"code": code}})


def error_code(error: Exception) -> str | None:
    """The machine code a domain error answers with, or None if it isn't mapped."""
    mapped = _STATUS_AND_CODE.get(type(error))
    return mapped[1] if mapped else None
