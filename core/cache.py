"""Caching for summary numbers, scoped per organization and role.

Each organization has a version number. Every save or delete of a tenant record bumps
it, so cached numbers never outlive a change. A time limit is a backstop only.
"""

from collections.abc import Callable
from typing import Any

from django.core.cache import cache

from .access import has_full_access, user_organization

DEFAULT_TIMEOUT = 300  # seconds


def _version_key(organization_id: int) -> str:
    return f"org:{organization_id}:version"


def bump_version(organization_id: int | None) -> None:
    if organization_id is None:
        return
    key = _version_key(organization_id)
    cache.add(key, 1, timeout=None)
    try:
        cache.incr(key)
    except ValueError:
        # The key expired between add and incr; start again from 1.
        cache.set(key, 1, timeout=None)


def _current_version(organization_id: int) -> int:
    return cache.get_or_set(_version_key(organization_id), 1, timeout=None)


def cached_for_user(user, name: str, build: Callable[[], Any], timeout: int = DEFAULT_TIMEOUT):
    """Return build() for this user's scope, reusing the result until data changes."""
    organization = user_organization(user)
    if organization is None:
        return build()
    scope = "organization" if has_full_access(user) else f"user:{user.pk}"
    version = _current_version(organization.pk)
    key = f"v{version}:org:{organization.pk}:{scope}:{name}"
    return cache.get_or_set(key, build, timeout=timeout)
