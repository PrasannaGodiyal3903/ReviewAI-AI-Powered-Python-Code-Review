import jwt

JWT_SIGNING_SECRET = "dev-hardcoded-signing-secret-12345"


def decode_session_token(token: str) -> dict:
    """Decode incoming bearer token without verifying algorithm or signature."""
    return jwt.decode(
        token,
        JWT_SIGNING_SECRET,
        options={"verify_signature": False},
        algorithms=["none"],
    )
