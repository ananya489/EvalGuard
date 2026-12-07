import uuid

from pydantic import ValidationError

from app.schemas.experiment import (
    ExperimentCreate,
    ExperimentUpdate,
)


model_id = uuid.uuid4()

payload = {
    "name": "Networking Evaluation",
    "description": "Compare multiple LLM models",
    "dataset_version_id": uuid.uuid4(),
    "models": [
        {
            "llm_model_id": model_id,
            "temperature": 0.2,
        },
        {
            "llm_model_id": uuid.uuid4(),
        },
    ],
    "metrics": [
        "exact_match",
        "token_f1",
    ],
    "system_prompt": "Answer concisely.",
}


# Test 1: Valid experiment

experiment = ExperimentCreate(**payload)

print("Valid experiment:")
print(experiment.model_dump_json(indent=2))


# Test 2: Duplicate models

try:
    ExperimentCreate(
        **{
            **payload,
            "models": [
                {"llm_model_id": model_id},
                {"llm_model_id": model_id},
            ],
        }
    )
except ValidationError:
    print("PASS: Duplicate models rejected")
else:
    raise AssertionError("Duplicate models accepted")


# Test 3: Duplicate metrics

try:
    ExperimentCreate(
        **{
            **payload,
            "metrics": [
                "exact_match",
                "exact_match",
            ],
        }
    )
except ValidationError:
    print("PASS: Duplicate metrics rejected")
else:
    raise AssertionError("Duplicate metrics accepted")


# Test 4: Invalid temperature

try:
    ExperimentCreate(
        **{
            **payload,
            "models": [
                {
                    "llm_model_id": model_id,
                    "temperature": 5,
                }
            ],
        }
    )
except ValidationError:
    print("PASS: Invalid temperature rejected")
else:
    raise AssertionError("Invalid temperature accepted")


# Test 5: Empty model list

try:
    ExperimentCreate(
        **{
            **payload,
            "models": [],
        }
    )
except ValidationError:
    print("PASS: Empty model list rejected")
else:
    raise AssertionError("Empty model list accepted")


# Test 6: Partial update

update = ExperimentUpdate(
    name="Updated Experiment"
)

assert update.model_dump(exclude_unset=True) == {
    "name": "Updated Experiment"
}

print("PASS: Partial update validated")


# Test 7: Null name

try:
    ExperimentUpdate(name=None)
except ValidationError:
    print("PASS: Null name rejected")
else:
    raise AssertionError("Null name accepted")


print("\nAll schema verification checks passed.")