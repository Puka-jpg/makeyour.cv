from slowapi import Limiter
from slowapi.util import get_remote_address

# keyed by client ip; behind a proxy run uvicorn with --proxy-headers
limiter = Limiter(key_func=get_remote_address)
