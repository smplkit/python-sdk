from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="RegisterRequest")


@_attrs_define
class RegisterRequest:
    """Body for registering with an email address and password.

    Example:
        {'email': 'jane@example.com', 'load_sample_data': True, 'organization_name': 'Acme', 'password': 'correct-horse-
            battery-staple'}

    Attributes:
        email (str): Email address that becomes the new user's login identifier.
        password (str): Password for the new account. Must be at least 8 characters.
        organization_name (None | str | Unset): Name of the organization to create. Defaults to a name based on the
            email address. Ignored when `invitation_token` is given.
        load_sample_data (bool | Unset): Whether to fill the new organization with example data. Ignored when
            `invitation_token` is given. Default: True.
        invitation_token (None | str | Unset): Token from an invitation link. The new user joins the inviting
            organization with the invited role and groups. Required unless sign-up is open. The email must match the
            invitation.
    """

    email: str
    password: str
    organization_name: str | Unset | None = UNSET
    load_sample_data: bool | Unset = True
    invitation_token: str | Unset | None = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        email = self.email

        password = self.password

        organization_name: str | Unset | None
        if isinstance(self.organization_name, Unset):
            organization_name = UNSET
        else:
            organization_name = self.organization_name

        load_sample_data = self.load_sample_data

        invitation_token: str | Unset | None
        if isinstance(self.invitation_token, Unset):
            invitation_token = UNSET
        else:
            invitation_token = self.invitation_token

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "email": email,
                "password": password,
            }
        )
        if organization_name is not UNSET:
            field_dict["organization_name"] = organization_name
        if load_sample_data is not UNSET:
            field_dict["load_sample_data"] = load_sample_data
        if invitation_token is not UNSET:
            field_dict["invitation_token"] = invitation_token

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        email = d.pop("email")

        password = d.pop("password")

        def _parse_organization_name(data: object) -> str | Unset | None:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        organization_name = _parse_organization_name(d.pop("organization_name", UNSET))

        load_sample_data = d.pop("load_sample_data", UNSET)

        def _parse_invitation_token(data: object) -> str | Unset | None:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        invitation_token = _parse_invitation_token(d.pop("invitation_token", UNSET))

        register_request = cls(
            email=email,
            password=password,
            organization_name=organization_name,
            load_sample_data=load_sample_data,
            invitation_token=invitation_token,
        )

        register_request.additional_properties = d
        return register_request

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
