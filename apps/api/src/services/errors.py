"""Domain exceptions. Services raise these; routes map them to HTTP status codes."""


class DomainError(Exception):
    """Base class for every expected business-rule failure."""


class GoogleSignInFailed(DomainError):
    """The Google sign-in couldn't be completed. The message is for the log, never the user."""


class NotAuthenticated(DomainError):
    """No valid session."""


class SignUpClosed(DomainError):
    """This server only lets the emails in ALLOWED_EMAILS create an account."""


class DeleteNotConfirmed(DomainError):
    """The confirmation typed doesn't match the account's email."""


class UnknownCurrency(DomainError):
    """Not one of the currencies this server knows (settings money.currencies)."""


class UnknownCategory(DomainError):
    """Neither a built-in category (resources/categories.json) nor one of yours."""


class CategoryNotFound(DomainError):
    """No such category of yours."""


class CategoryNameTaken(DomainError):
    """You already have a category with this name."""


class InvalidMonth(DomainError):
    """A month is YYYY-MM, and not in the future."""


class InvalidAmount(DomainError):
    """An amount must be above zero and below a trillion."""


class DateOutOfRange(DomainError):
    """Purchases can't be in the future or more than ten years back."""


class TransactionNotFound(DomainError):
    """No such purchase of yours."""


class MerchantNotFound(DomainError):
    """No such merchant of yours."""


class PaymentMethodNotFound(DomainError):
    """No such card or account of yours."""


class PaymentMethodNameTaken(DomainError):
    """You already have a card or account with this name."""


class RuleNotFound(DomainError):
    """No such rule of yours."""


class TooManyRules(DomainError):
    """There's a limit to how many rules go into the prompt."""


class ImportNotFound(DomainError):
    """No such import of yours."""


class AiAnswerUnreadable(DomainError):
    """The model's answer wasn't the JSON it was asked for."""


class AssistantBusy(DomainError):
    """The assistant is still answering the last message."""


class ProposalNotFound(DomainError):
    """No such proposal on this import, or it was already answered."""


class ImportRowNotFound(DomainError):
    """The import has no line with that index."""


class ImportNotReady(DomainError):
    """The import is still being read, was already added, or was discarded."""


class FileTooLarge(DomainError):
    """The statement is bigger than the AI provider accepts."""


class FileNotSupported(DomainError):
    """Not a PDF, JPEG, PNG, WebP or GIF."""


class UnknownModel(DomainError):
    """Not a model this server offers for that provider."""


class UnknownProvider(DomainError):
    """Not an AI provider this server supports."""


class AiNotConfigured(DomainError):
    """No API key: neither one saved in Settings nor a server-wide one."""


class AiKeyRejected(DomainError):
    """The provider refused the API key, or it can't use that model."""


class AiBusy(DomainError):
    """The provider says to slow down, or the account is out of credit."""


class AiUnavailable(DomainError):
    """The provider didn't answer."""


class AiRefused(DomainError):
    """The model declined the request."""


class AiRequestRejected(DomainError):
    """The provider rejected the request itself, for example a file it can't read."""


class StatementUnreadable(DomainError):
    """The model answered, but not with a table of purchases."""


class PdfPasswordNeeded(DomainError):
    """The PDF is protected; Argentine banks usually use the holder's DNI."""


class PdfPasswordWrong(DomainError):
    """The password given doesn't open the PDF."""


class FileUnreadable(DomainError):
    """The file is damaged, or isn't what its name says."""


class AiZdrUnconfirmed(DomainError):
    """Nobody has confirmed that the Anthropic organization behind the key has Zero Data
    Retention, and this server requires it."""


class TooManyImports(DomainError):
    """Too many imports waiting to be added or discarded."""


class CannotMergeIntoItself(DomainError):
    """A merchant can only be merged into a different one."""


class ImageTooLarge(DomainError):
    """The logo is bigger than allowed."""


class ImageNotSupported(DomainError):
    """The logo isn't a PNG, JPEG, WebP or GIF picture."""


class InvalidEmoji(DomainError):
    """A merchant's emoji is one visible character (an emoji, maybe with modifiers)."""


class AdminOnly(DomainError):
    """The backoffice, for someone not in ADMIN_EMAILS. Answered as if it didn't exist."""


class AiKeysNotUsed(DomainError):
    """This server signs in to its AI provider on its own (Google Cloud): there's no key to save."""


class AiRetentionNotNone(DomainError):
    """The provider says this model would retain what's sent (its retention mode isn't "none"),
    so nothing is sent. The message is the mode it reported."""
