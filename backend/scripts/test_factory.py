import argparse

from app.llm.factory import LLMAdapterFactory
from app.llm.types import LLMRequest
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

    args = parser.parse_args()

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

        print(
            response.model_dump_json(indent=2)
        )

    except LLMError as exc:

        print("Error type:", type(exc).__name__)
        print("Message:", str(exc))
        print("Retryable:", exc.retryable)

        raise SystemExit(1)


if __name__ == "__main__":
    main()