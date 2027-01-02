from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.auth_token_response import AuthTokenResponse
from ...models.error_response import ErrorResponse
from ...models.register_request import RegisterRequest
from ...types import Response


def _get_kwargs(
    *,
    body: RegisterRequest,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/api/v1/auth/register",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AuthTokenResponse | ErrorResponse | None:
    if response.status_code == 200:
        response_200 = AuthTokenResponse.from_dict(response.json())

        return response_200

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


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[AuthTokenResponse | ErrorResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: RegisterRequest,
) -> Response[AuthTokenResponse | ErrorResponse]:
    """Register

     Create a user with an email address and password and return an authentication token.

    On a new install, the first user registered sets it up and owns its organization. After that,
    registering takes an `invitation_token`, and the user joins the inviting organization. Where the
    install allows open sign-up, a user without an invitation gets an organization of their own.

    Returns `403` when an invitation is needed or was sent to a different email address, `400` or `410`
    when the invitation can no longer be used, and `409` when the email address is taken.

    Args:
        body (RegisterRequest): Body for registering with an email address and password. Example:
            {'email': 'jane@example.com', 'load_sample_data': True, 'organization_name': 'Acme',
            'password': 'correct-horse-battery-staple'}.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AuthTokenResponse | ErrorResponse]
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
    body: RegisterRequest,
) -> AuthTokenResponse | ErrorResponse | None:
    """Register

     Create a user with an email address and password and return an authentication token.

    On a new install, the first user registered sets it up and owns its organization. After that,
    registering takes an `invitation_token`, and the user joins the inviting organization. Where the
    install allows open sign-up, a user without an invitation gets an organization of their own.

    Returns `403` when an invitation is needed or was sent to a different email address, `400` or `410`
    when the invitation can no longer be used, and `409` when the email address is taken.

    Args:
        body (RegisterRequest): Body for registering with an email address and password. Example:
            {'email': 'jane@example.com', 'load_sample_data': True, 'organization_name': 'Acme',
            'password': 'correct-horse-battery-staple'}.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AuthTokenResponse | ErrorResponse
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: RegisterRequest,
) -> Response[AuthTokenResponse | ErrorResponse]:
    """Register

     Create a user with an email address and password and return an authentication token.

    On a new install, the first user registered sets it up and owns its organization. After that,
    registering takes an `invitation_token`, and the user joins the inviting organization. Where the
    install allows open sign-up, a user without an invitation gets an organization of their own.

    Returns `403` when an invitation is needed or was sent to a different email address, `400` or `410`
    when the invitation can no longer be used, and `409` when the email address is taken.

    Args:
        body (RegisterRequest): Body for registering with an email address and password. Example:
            {'email': 'jane@example.com', 'load_sample_data': True, 'organization_name': 'Acme',
            'password': 'correct-horse-battery-staple'}.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AuthTokenResponse | ErrorResponse]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    body: RegisterRequest,
) -> AuthTokenResponse | ErrorResponse | None:
    """Register

     Create a user with an email address and password and return an authentication token.

    On a new install, the first user registered sets it up and owns its organization. After that,
    registering takes an `invitation_token`, and the user joins the inviting organization. Where the
    install allows open sign-up, a user without an invitation gets an organization of their own.

    Returns `403` when an invitation is needed or was sent to a different email address, `400` or `410`
    when the invitation can no longer be used, and `409` when the email address is taken.

    Args:
        body (RegisterRequest): Body for registering with an email address and password. Example:
            {'email': 'jane@example.com', 'load_sample_data': True, 'organization_name': 'Acme',
            'password': 'correct-horse-battery-staple'}.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AuthTokenResponse | ErrorResponse
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
