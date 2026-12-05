from decimal import Decimal

import pytest

from app.llm.accounting import (
    calculate_cost,
    apply_cost_accounting,
)

from app.llm.types import (
    TokenUsage,
    LLMResponse,
)


def test_normal_cost_calculation():

    usage = TokenUsage(
        input_tokens=84,
        output_tokens=116,
        total_tokens=200,
    )

    cost = calculate_cost(
        usage,
        Decimal("0.10"),
        Decimal("0.50"),
    )

    assert cost == Decimal("0.0000664")


def test_zero_pricing():

    usage = TokenUsage(
        input_tokens=23,
        output_tokens=19,
    )

    assert calculate_cost(
        usage,
        Decimal("0"),
        Decimal("0"),
    ) == Decimal("0")


@pytest.mark.parametrize(
    "input_price,output_price",
    [
        (None, Decimal("0.50")),
        (Decimal("0.10"), None),
        (None, None),
    ],
)
def test_missing_pricing(
    input_price,
    output_price,
):

    usage = TokenUsage(
        input_tokens=10,
        output_tokens=20,
    )

    assert calculate_cost(
        usage,
        input_price,
        output_price,
    ) is None


@pytest.mark.parametrize(
    "usage",
    [
        TokenUsage(),
        TokenUsage(input_tokens=10),
        TokenUsage(output_tokens=20),
    ],
)
def test_missing_token_usage(usage):

    assert calculate_cost(
        usage,
        Decimal("0.10"),
        Decimal("0.50"),
    ) is None


@pytest.mark.parametrize(
    "price",
    [
        Decimal("-1"),
        Decimal("NaN"),
        Decimal("Infinity"),
    ],
)
def test_invalid_pricing(price):

    with pytest.raises(ValueError):

        calculate_cost(
            TokenUsage(
                input_tokens=10,
                output_tokens=20,
            ),
            price,
            Decimal("0.50"),
        )


def test_accounting_does_not_mutate_response():

    response = LLMResponse(
        provider="groq",
        model_identifier="test-model",
        text="Test response",
        usage=TokenUsage(
            input_tokens=100,
            output_tokens=50,
        ),
        latency_ms=100,
    )

    updated = apply_cost_accounting(
        response,
        Decimal("1"),
        Decimal("2"),
    )

    assert updated.cost_usd == Decimal("0.0002")

    assert response.cost_usd is None

    assert updated.text == response.text

    assert updated.latency_ms == response.latency_ms