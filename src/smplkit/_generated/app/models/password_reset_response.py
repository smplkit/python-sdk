from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.password_reset_resource import PasswordResetResource


T = TypeVar("T", bound="PasswordResetResponse")


@_attrs_define
class PasswordResetResponse:
    """JSON:API single-resource response envelope for a password reset.

    Attributes:
        data (PasswordResetResource): JSON:API resource envelope for a password reset. Example: {'attributes':
            {'expires_at': '2026-04-21T11:02:16.616Z', 'url': 'https://smplkit.example.com/reset-password#token=TOKEN-FROM-
            THE-LINK'}, 'id': '5f0c7f5e-8b0e-4f0c-9a53-0d2a5c6c1b7e', 'type': 'password_reset'}.
    """

    data: PasswordResetResource
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = self.data.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "data": data,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.password_reset_resource import PasswordResetResource

        d = dict(src_dict)
        data = PasswordResetResource.from_dict(d.pop("data"))

        password_reset_response = cls(
            data=data,
        )

        password_reset_response.additional_properties = d
        return password_reset_response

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
