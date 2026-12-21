"""Can the SDK talk to advert.cafe with this key? One call, two checks.

    ADVERTCAFE_API_KEY=advertcafe-key_… python examples/health.py                  # production
    ADVERTCAFE_API_KEY=… ADVERTCAFE_API_URL=http://api.advertcafe.local python examples/health.py

Prints the server's status and who the key is; exits 1 with the reason when either fails.
"""

import sys

from advertcafe_sdk import AdvertcafeApiClient, AdvertcafeError


def main() -> int:
    try:
        sdk = AdvertcafeApiClient.from_env()
        result = sdk.health()
    except AdvertcafeError as error:
        print(f"FAILED: {error.message}", file=sys.stderr)
        return 1
    for name, value in result.items():
        print(f"{name:8} {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
