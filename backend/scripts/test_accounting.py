import argparse
from decimal import Decimal

from app.llm.factory import LLMAdapterFactory
from app.llm.types import LLMRequest
from app.llm.accounting import apply_cost_accounting
from app.llm.exceptions import LLMError


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--provider",
        required=True,
        choices=["gemini", "groq", "ollama"],
    )

    parser.add_argument(
        "--model",
        required=True,
    )

    parser.add_argument(
        "--input-price",
        type=Decimal,
        default=None,
    )

    parser.add_argument(
        "--output-price",
        type=Decimal,
        default=None,
    )

    args = parser.parse_args()

    for price in (args.input_price, args.output_price):
        if price is not None:
            if not price.is_finite() or price < 0:
                parser.error("Prices must be finite and non-negative")

    try:

        adapter = LLMAdapterFactory.create(
            provider=args.provider,
            model_identifier=args.model,
        )

        request = LLMRequest(
            prompt="What is TCP?",
            system_prompt="Answer in one concise sentence.",
            temperature=0.2,
            max_tokens=1024,
            timeout_seconds=60,
        )

        response = adapter.generate(request)

        response = apply_cost_accounting(
            response=response,
            input_cost_per_million=args.input_price,
            output_cost_per_million=args.output_price,
        )

        print(response.model_dump_json(indent=2))

    except LLMError as exc:

        print("Error type:", type(exc).__name__)
        print("Message:", str(exc))
        print("Retryable:", exc.retryable)

        raise SystemExit(1)


if __name__ == "__main__":
    main()