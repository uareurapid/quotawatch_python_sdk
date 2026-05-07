# quotawatch

Python SDK for [QuotaWatch](https://quotawatch.io) — passive API usage monitoring.

**Never get surprised by a rate limit again.**

## Installation

```bash
pip install quotawatch
```

## Quick start

```python
from quotawatch import QuotaWatch
from quotawatch.types import QuotaWatchConfig, ApiConfig, ApiLimits

QuotaWatch.init(QuotaWatchConfig(
    api_key="qw_live_your_key_here",
    environment="production",
    apis=[
        ApiConfig(
            name="OpenAI",
            base_url="https://api.openai.com",
            limits=ApiLimits(
                requests_per_minute=60,
                requests_per_day=10_000,
            ),
        ),
    ],
))

# Your existing requests/httpx calls are now monitored — no other changes needed.
import requests
response = requests.get("https://api.openai.com/v1/models", headers={...})
```

## Requirements

- Python 3.9+
- Optional: `requests`, `httpx` (wraps whichever is installed)

## Documentation

Full docs at [quotawatch.io/docs/python](https://quotawatch.io/docs/python)

## License

MIT
