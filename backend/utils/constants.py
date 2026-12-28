API_RATE_LIMIT = "5/minute"
AUTH_RATE_LIMIT = "10/minute"
# every page load refreshes once, a few tabs open stays well under this
REFRESH_RATE_LIMIT = "30/minute"
# three people behind one office or campus ip, at 5 ai calls each
AI_IP_RATE_LIMIT = "15/day"

REFRESH_COOKIE_NAME = "refresh_token"
REFRESH_COOKIE_PATH = "/api/auth"

# a whole resume is a few KB of text
JSON_MAX_BYTES = 256 * 1024
