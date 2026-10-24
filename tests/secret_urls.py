"""URLs that leaked a secret past an earlier version of the redaction rule (reviews of Task 12)."""

# I-1 of the round-3 review: a name whose '=' is encoded, with another '=' or '%3D' after it.
ENCODED_DELIMITER_TWICE = [
    "api_key%3DSUPERSECRET%26page%3D2",
    "next=https%3A%2F%2Fx.com%2Fcb%3Ftoken%3DSUPERSECRET%26state%3D1",
    "next=%3Fapi_key%3DSUPERSECRET%26page%3D2",
    "next=%3Fapi_key%3DSUPERSECRET%3D%3D",
    "api_key%3D%3DSUPERSECRET",
    "token%3DSUPERSECRET%26a%3D1",
    "api%5Fkey%3DSUPERSECRET%26x%3D1",
]
# I-2 of the round-3 review: a lone or malformed '%' right before the name.
LONE_PERCENT_BEFORE_THE_NAME = [
    "a=%zzapi_key=SUPERSECRET",
    "%api_key=SUPERSECRET",
    "a=100%api_key=SUPERSECRET",
    "a%%key=SUPERSECRET",
    "a%=b&%key=SUPERSECRET",
    "a%41%key=SUPERSECRET",
    "x=1%api_token=SUPERSECRET",
    "a%2key=SUPERSECRET",
    "a%4key=SUPERSECRET",
    "a%G1key=SUPERSECRET",
]
# Encoded more than once: the delimiter only shows after two or three decodings.
ENCODED_SEVERAL_TIMES = [
    "api_key%253DSUPERSECRET",
    "next=%253Fapi_key%25253DSUPERSECRET%252526b%25253D2",
    "api%25255Fkey%2525253DSUPERSECRET",
]
LEAKY_URLS = ([f"https://e.com/doc?{q}" for q in ENCODED_DELIMITER_TWICE + LONE_PERCENT_BEFORE_THE_NAME
               + ENCODED_SEVERAL_TIMES] + ["https://e.com/doc#a=%zzaccess_token=SUPERSECRET"])
