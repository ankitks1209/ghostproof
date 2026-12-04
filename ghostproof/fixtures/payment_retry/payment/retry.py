"""Synthetic payment retry policy. GhostProof fixture code, not real payment code."""

DEFAULT_MAX_ATTEMPTS = 3
TRANSIENT_CODES = frozenset({"timeout", "network", "rate_limited"})


class PaymentError(Exception):
    """A failed payment attempt: a short code, whether it is permanent, and an HTTP-style status."""

    def __init__(self, code, permanent=False, status=0):
        super().__init__(code)
        self.code = code
        self.permanent = permanent
        self.status = status


class RetryPolicy:
    def __init__(self, max_attempts=DEFAULT_MAX_ATTEMPTS):
        self.max_attempts = max_attempts

    def is_transient(self, error):
        if error.permanent:
            return False
        return error.code in TRANSIENT_CODES or 500 <= error.status < 600

    def should_retry(self, attempt, error):
        if attempt >= self.max_attempts:
            return False
        return self.is_transient(error)
