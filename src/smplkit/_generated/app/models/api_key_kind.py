from typing import Literal, cast

ApiKeyKind = Literal["PRIVATE", "PUBLIC"]

API_KEY_KIND_VALUES: set[ApiKeyKind] = {
    "PRIVATE",
    "PUBLIC",
}


def check_api_key_kind(value: str) -> ApiKeyKind:
    if value in API_KEY_KIND_VALUES:
        return cast(ApiKeyKind, value)
    raise TypeError(f"Unexpected value {value!r}. Expected one of {API_KEY_KIND_VALUES!r}")
