"""The only file with this app's own values.

The SDK knows ONE address: production. Every other server (a local stack, prod-local, a test
server) is passed in as `api_url`, or set in ADVERTCAFE_API_URL.
"""

#: The app's name as people write it, used in messages.
APP_NAME = "advert.cafe"

#: The production API, the default `api_url` (without /api/v1: the transport adds it).
API_URL = "https://api.advert.cafe"

#: from_env reads <ENV_PREFIX>_API_KEY, and <ENV_PREFIX>_API_URL / _CLIENT_ID when set.
ENV_PREFIX = "ADVERTCAFE"

#: What the app's API keys start with. Only used in messages: any key is sent the same way.
KEY_PREFIX = "advertcafe-key_"

#: Sent with every request.
USER_AGENT = "advertcafe-sdk-python"
