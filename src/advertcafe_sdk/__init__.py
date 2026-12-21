"""Python SDK for advert.cafe's API: one key, typed errors, one namespace per backend domain.

    from advertcafe_sdk import AdvertcafeApiClient

    sdk = AdvertcafeApiClient.from_env()     # production unless ADVERTCAFE_API_URL says otherwise
    sdk.health()                             # the server answers and the key is accepted
"""

from advertcafe_sdk.client import AdvertcafeApiClient
from advertcafe_sdk.config import API_URL
from advertcafe_sdk.errors import (
    AdvertcafeAuthError,
    AdvertcafeError,
    AdvertcafeNotFound,
    AdvertcafeServerError,
    AdvertcafeValidationError,
)

__version__ = "0.1.1"

__all__ = [
    "AdvertcafeApiClient",
    "API_URL",
    "AdvertcafeError",
    "AdvertcafeAuthError",
    "AdvertcafeNotFound",
    "AdvertcafeValidationError",
    "AdvertcafeServerError",
]
