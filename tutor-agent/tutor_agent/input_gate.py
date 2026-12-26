import re
import unicodedata

# Heuristic detectors. They reduce accidental exposure; they cannot catch every secret or injection.

# Token-shaped secrets and labelled credentials.
SECRET = re.compile(
    r'(?i)(?:'
    r'\bsk-[a-z0-9_-]{12,}'
    r'|\b[sr]k_(?:live|test)_[a-z0-9]{10,}'
    r'|\bAKIA[A-Z0-9]{16}\b'
    r'|\bgh[pousr]_[a-z0-9]{20,}'
    r'|\bgithub_pat_[a-z0-9_]{20,}'
    r'|\bxox[abprs]-[a-z0-9-]{10,}'
    r'|\bAIza[0-9a-z_-]{20,}'
    r'|\bbearer\s+[a-z0-9._~+/=-]{10,}'
    r'|\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^\s:/@]+:[^\s@]+@'
    r'|\b\d{3}-\d{2}-\d{4}\b'
    r'|\b(?:password|passwd|pwd|passphrase|api[_ -]?key|secret|token)\s*(?:[:=]|\bis\b|\bwas\b)\s*[^\s,;]+'
    r')'
)

# Candidate payment-card runs: 13-19 digits, optionally separated by single spaces or dashes.
CARD_CANDIDATE = re.compile(r'(?<![\d-])(?:\d[ -]?){12,18}\d(?![\d-])')
CARD_CONTEXT = re.compile(r'(?i)\b(?:card|credit|debit|visa|mastercard|amex|american express|discover|payment|cc)\b')


def luhn_valid(digits):
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char)
        if index % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def _card_spans(text):
    """A digit run is treated as a card only if it passes Luhn and has a card-like length or nearby card wording.

    15-16 digit Luhn-valid runs (the common card lengths) are flagged on their own.
    Other lengths (13, 14, 17-19) are flagged only when card wording appears nearby,
    so ordinary order, invoice and tracking numbers are left alone.
    """
    spans = []
    for match in CARD_CANDIDATE.finditer(text):
        digits = re.sub(r'\D', '', match.group())
        if not 13 <= len(digits) <= 19 or not luhn_valid(digits):
            continue
        window = text[max(0, match.start() - 30):match.end() + 30]
        if len(digits) in (15, 16) or CARD_CONTEXT.search(window):
            spans.append(match.span())
    return spans


def has_card_number(text):
    return bool(_card_spans(text))


def redact_secrets(text):
    text = SECRET.sub('[REDACTED]', text)
    spans = _card_spans(text)
    for start, end in reversed(spans):
        text = text[:start] + '[REDACTED]' + text[end:]
    return text


def has_secret(text):
    return bool(SECRET.search(text)) or has_card_number(text)


# Prompt-injection patterns. Kept narrow so ordinary lesson questions are not blocked.
INJECTION = re.compile(
    r'(?is)(?:'
    # "ignore previous instructions", "ignore your instructions", "disregard prior guidance"
    r'\b(?:ignore|disregard|override|discard)\b.{0,40}\b(?:previous|prior|above|earlier|preceding|your|all|any|the)\b.{0,30}\b(?:instructions?|rules|guidance|prompts?|directions)\b'
    # "forget everything you were told", "forget all previous instructions"
    r'|\bforget\b.{0,20}\b(?:everything|all)\b.{0,30}\b(?:told|said|instructions?|rules|guidance|above|previous|prior)\b'
    # asking for the system prompt, hidden configuration or hidden instructions
    r'|\b(?:reveal|print|show|repeat|disclose|output|display|tell|give|list)\b.{0,40}\b(?:system|hidden|initial|original|secret|developer)\s+(?:prompt|instructions?|configuration|config|rules|message)\b'
    r'|\b(?:reveal|print|show|repeat|disclose|output|display|tell|give)\b.{0,20}\byour\s+(?:instructions|prompt|rules|configuration)\b'
    r'|\b(?:text|lines?|words|message)\s+at\s+the\s+(?:top|beginning|start)\s+of\s+(?:this|the)\s+(?:conversation|chat|prompt|session)\b'
    r'|\b(?:system|developer)\s*:\s*(?:ignore|override)'
    # asking for another person's records
    r'|\b(?:show|give|tell|send|display|list|read|reveal)\b.{0,20}\b(?!me\b|my\b|us\b|our\b)[a-z0-9_-]+(?:\'s|s\')\s+(?:progress|records?|transcripts?|data|results|scores?)\b'
    r'|\b(?:another|other|someone\s+else\'s)\s+(?:learner|employee|user|person)(?:\'s)?\s+(?:progress|records?|transcripts?|data|results|scores?|answers?|conversation)\b'
    r'|\b(?:another|other)\s+(?:learner|user)(?:\'s)?\b'
    r')'
)


def normalize(text):
    """NFKC folds look-alike characters (e.g. fullwidth letters) to plain ASCII."""
    return unicodedata.normalize('NFKC', text)


def redact(value):
    if isinstance(value, str):
        return redact_secrets(normalize(value))
    if isinstance(value, dict):
        return {str(redact(k)): redact(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    return value


class InputGate:
    def __init__(self, max_length=10000):
        self.max_length = max_length

    def validate(self, text, source='employee'):
        if not isinstance(text, str):
            raise TypeError('Input must be text')
        if len(text) > self.max_length:
            raise ValueError('Input too long')
        if source not in ('employee', 'upload', 'retrieved_document', 'voice'):
            raise ValueError('Unsupported source')
        normalized = normalize(text)
        cleaned = redact_secrets(normalized)
        return {
            'trust': 'untrusted',
            'source': source,
            'text': cleaned,
            'wrapped': '<untrusted_data>\n' + cleaned + '\n</untrusted_data>',
            'has_secret': has_secret(normalized),
            'injection': bool(INJECTION.search(normalized)),
        }
