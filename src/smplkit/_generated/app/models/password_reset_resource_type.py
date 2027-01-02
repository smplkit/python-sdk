from typing import Literal, cast

PasswordResetResourceType = Literal["password_reset"]

PASSWORD_RESET_RESOURCE_TYPE_VALUES: set[PasswordResetResourceType] = {
    "password_reset",
}


def check_password_reset_resource_type(value: str) -> PasswordResetResourceType:
    if value in PASSWORD_RESET_RESOURCE_TYPE_VALUES:
        return cast(PasswordResetResourceType, value)
    raise TypeError(f"Unexpected value {value!r}. Expected one of {PASSWORD_RESET_RESOURCE_TYPE_VALUES!r}")
