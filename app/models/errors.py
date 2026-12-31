from pydantic import ValidationError


def describe_validation_error(error: ValidationError) -> str:
    """Name the invalid fields without the values they hold, which may not be public."""
    details = "; ".join(
        f"{'.'.join(str(part) for part in item['loc'])}: {item['type']}"
        for item in error.errors(include_input=False, include_url=False)
    )
    return f"{type(error).__name__} ({details})"
