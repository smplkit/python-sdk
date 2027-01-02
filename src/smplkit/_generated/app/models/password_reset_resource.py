from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.password_reset_resource_type import PasswordResetResourceType, check_password_reset_resource_type
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.password_reset import PasswordReset


T = TypeVar("T", bound="PasswordResetResource")


@_attrs_define
class PasswordResetResource:
    """JSON:API resource envelope for a password reset.

    Example:
        {'attributes': {'expires_at': '2026-04-21T11:02:16.616Z', 'url': 'https://smplkit.example.com/reset-
            password#token=TOKEN-FROM-THE-LINK'}, 'id': '5f0c7f5e-8b0e-4f0c-9a53-0d2a5c6c1b7e', 'type': 'password_reset'}

    Attributes:
        type_ (PasswordResetResourceType):
        attributes (PasswordReset): A one-time link with which a user chooses a new password.
        id (None | str | Unset):
    """

    type_: PasswordResetResourceType
    attributes: PasswordReset
    id: str | Unset | None = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        type_: str = self.type_

        attributes = self.attributes.to_dict()

        id: str | Unset | None
        if isinstance(self.id, Unset):
            id = UNSET
        else:
            id = self.id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "type": type_,
                "attributes": attributes,
            }
        )
        if id is not UNSET:
            field_dict["id"] = id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.password_reset import PasswordReset

        d = dict(src_dict)
        type_ = check_password_reset_resource_type(d.pop("type"))

        attributes = PasswordReset.from_dict(d.pop("attributes"))

        def _parse_id(data: object) -> str | Unset | None:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        id = _parse_id(d.pop("id", UNSET))

        password_reset_resource = cls(
            type_=type_,
            attributes=attributes,
            id=id,
        )

        password_reset_resource.additional_properties = d
        return password_reset_resource

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
