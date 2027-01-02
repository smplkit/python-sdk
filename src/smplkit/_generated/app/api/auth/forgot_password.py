from http import HTTPStatus
from typing import Any, cast

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.error_response import ErrorResponse
from ...models.forgot_password_request import ForgotPasswordRequest
from ...types import Response


def _get_kwargs(
    *,
    body: ForgotPasswordRequest,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/api/v1/auth/forgot_password",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(*, client: AuthenticatedClient | Client, response: httpx.Response) -> Any | ErrorResponse | None:
    if response.status_code == 204:
        response_204 = cast(Any, None)
        return response_204

    if response.status_code == 400:
        response_400 = ErrorResponse.from_dict(response.json())

        return response_400

    if response.status_code == 401:
        response_401 = ErrorResponse.from_dict(response.json())

        return response_401

    if response.status_code == 404:
        response_404 = ErrorResponse.from_dict(response.json())

        return response_404

    if response.status_code == 429:
        response_429 = ErrorResponse.from_dict(response.json())

        return response_429

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(*, client: AuthenticatedClient | Client, response: httpx.Response) -> Response[Any | ErrorResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: ForgotPasswordRequest,
) -> Response[Any | ErrorResponse]:
    """Forgot Password

     Email a link for choosing a new password to the user with this email address. The link works once
    and expires after 1 hour.

    The response is the same whether or not the user exists. No email is sent to a user who signs in
    through an identity provider, or when the install has no mail server; an administrator can create a
    link instead.

    Args:
        body (ForgotPasswordRequest): Body for requesting a password-reset email. Example:
            {'email': 'jane@example.com'}.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | ErrorResponse]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    body: ForgotPasswordRequest,
) -> Any | ErrorResponse | None:
    """Forgot Password

     Email a link for choosing a new password to the user with this email address. The link works once
    and expires after 1 hour.

    The response is the same whether or not the user exists. No email is sent to a user who signs in
    through an identity provider, or when the install has no mail server; an administrator can create a
    link instead.

    Args:
        body (ForgotPasswordRequest): Body for requesting a password-reset email. Example:
            {'email': 'jane@example.com'}.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | ErrorResponse
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: ForgotPasswordRequest,
) -> Response[Any | ErrorResponse]:
    """Forgot Password

     Email a link for choosing a new password to the user with this email address. The link works once
    and expires after 1 hour.

    The response is the same whether or not the user exists. No email is sent to a user who signs in
    through an identity provider, or when the install has no mail server; an administrator can create a
    link instead.

    Args:
        body (ForgotPasswordRequest): Body for requesting a password-reset email. Example:
            {'email': 'jane@example.com'}.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | ErrorResponse]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    body: ForgotPasswordRequest,
) -> Any | ErrorResponse | None:
    """Forgot Password

     Email a link for choosing a new password to the user with this email address. The link works once
    and expires after 1 hour.

    The response is the same whether or not the user exists. No email is sent to a user who signs in
    through an identity provider, or when the install has no mail server; an administrator can create a
    link instead.

    Args:
        body (ForgotPasswordRequest): Body for requesting a password-reset email. Example:
            {'email': 'jane@example.com'}.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | ErrorResponse
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
