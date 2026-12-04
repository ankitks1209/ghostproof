import pytest

from payment.retry import PaymentError, RetryPolicy


@pytest.mark.req("PAY-001")
def test_timeout_is_transient():
    assert RetryPolicy().is_transient(PaymentError("timeout")) is True


@pytest.mark.req("PAY-001")
def test_permanent_error_is_not_transient():
    assert RetryPolicy().is_transient(PaymentError("card_declined", permanent=True)) is False


@pytest.mark.req("PAY-003")
def test_first_failure_is_retried():
    assert RetryPolicy().should_retry(1, PaymentError("timeout")) is True


@pytest.mark.req("PAY-003")
def test_permanent_failure_is_not_retried():
    assert RetryPolicy().should_retry(1, PaymentError("card_declined", permanent=True)) is False
