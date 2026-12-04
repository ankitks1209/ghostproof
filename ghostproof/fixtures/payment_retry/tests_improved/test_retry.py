import pytest

from payment.retry import PaymentError, RetryPolicy


@pytest.mark.req("PAY-001")
def test_timeout_is_transient():
    assert RetryPolicy().is_transient(PaymentError("timeout")) is True


@pytest.mark.req("PAY-001")
def test_permanent_error_is_not_transient():
    assert RetryPolicy().is_transient(PaymentError("card_declined", permanent=True)) is False


@pytest.mark.req("PAY-001")
def test_permanent_flag_wins_over_transient_code():
    assert RetryPolicy().is_transient(PaymentError("timeout", permanent=True)) is False


@pytest.mark.req("PAY-001")
def test_unknown_code_with_client_status_is_not_transient():
    assert RetryPolicy().is_transient(PaymentError("bad_request", status=400)) is False


@pytest.mark.req("PAY-001")
@pytest.mark.parametrize("status,expected", [(499, False), (500, True), (599, True), (600, False)])
def test_server_status_range_is_transient(status, expected):
    assert RetryPolicy().is_transient(PaymentError("server_error", status=status)) is expected


@pytest.mark.req("PAY-003")
def test_first_failure_is_retried():
    assert RetryPolicy().should_retry(1, PaymentError("timeout")) is True


@pytest.mark.req("PAY-003")
def test_permanent_failure_is_not_retried():
    assert RetryPolicy().should_retry(1, PaymentError("card_declined", permanent=True)) is False


@pytest.mark.req("PAY-003")
def test_last_allowed_attempt_is_still_retried():
    assert RetryPolicy().should_retry(2, PaymentError("timeout")) is True


@pytest.mark.req("PAY-003")
def test_attempt_limit_stops_retries():
    assert RetryPolicy().should_retry(3, PaymentError("timeout")) is False


@pytest.mark.req("PAY-003")
def test_custom_limit_is_respected_at_the_boundary():
    policy = RetryPolicy(max_attempts=5)
    assert policy.should_retry(4, PaymentError("network")) is True
    assert policy.should_retry(5, PaymentError("network")) is False
