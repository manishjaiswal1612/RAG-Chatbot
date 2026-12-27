"""Guardrails tests — PII, advisory, performance, out-of-scope routing."""
from chatbot import guardrails


def kind(msg):
    return guardrails.classify(msg).kind


def test_pii_pan():
    assert kind("My PAN is ABCDE1234F") == "pii"


def test_pii_phone():
    assert kind("call me at 9876543210") == "pii"


def test_pii_email():
    assert kind("mail me at test@example.com") == "pii"


def test_advisory_should_invest():
    assert kind("Should I invest in HDFC Flexi Cap?") == "advisory"


def test_advisory_which_better():
    assert kind("Which fund is better, mid cap or large cap?") == "advisory"


def test_performance_returns():
    assert kind("What are the 3 year returns of HDFC ELSS?") == "performance"


def test_performance_cagr():
    assert kind("What is the CAGR of this fund?") == "performance"


def test_out_of_scope_other_amc():
    assert kind("expense ratio of SBI Bluechip Fund") == "out_of_scope"


def test_out_of_scope_unknown_fund():
    assert kind("Tell me about HDFC Quantum Fund") == "out_of_scope"


def test_factual_passes():
    assert kind("What is the expense ratio of HDFC Flexi Cap Fund?") == "factual"


def test_factual_elss_lockin():
    assert kind("lock-in period for HDFC ELSS tax saver") == "factual"


def test_generic_fund_question_not_oos():
    assert kind("What is a mutual fund?") == "factual"
