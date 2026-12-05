from decimal import Decimal

from app.llm.types import LLMResponse, TokenUsage


TOKENS_PER_MILLION = Decimal("1000000")


def calculate_cost(
    usage: TokenUsage,
    input_cost_per_million: Decimal | None,
    output_cost_per_million: Decimal | None,
) -> Decimal | None:

    for price in (
        input_cost_per_million,
        output_cost_per_million,
    ):
        if price is not None:
            if not price.is_finite() or price < 0:
                raise ValueError(
                    "Token pricing must be finite and non-negative"
                )

    # Missing pricing information
    if (
        input_cost_per_million is None
        or output_cost_per_million is None
    ):
        return None

    # Missing token information
    if (
        usage.input_tokens is None
        or usage.output_tokens is None
    ):
        return None

    # Calculate input token cost
    input_cost = (
        Decimal(usage.input_tokens)
        * input_cost_per_million
        / TOKENS_PER_MILLION
    )

    # Calculate output token cost
    output_cost = (
        Decimal(usage.output_tokens)
        * output_cost_per_million
        / TOKENS_PER_MILLION
    )

    return input_cost + output_cost


def apply_cost_accounting(
    response: LLMResponse,
    input_cost_per_million: Decimal | None,
    output_cost_per_million: Decimal | None,
) -> LLMResponse:

    cost = calculate_cost(
        usage=response.usage,
        input_cost_per_million=input_cost_per_million,
        output_cost_per_million=output_cost_per_million,
    )

    return response.model_copy(
        update={"cost_usd": cost}
    )