import base64, hashlib, hmac, json, os, time

SECRET = os.getenv("JWT_SECRET", "change-this-secret-in-production")


def hash_password(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)
    return "pbkdf2_sha256$%s$%s" % (base64.b64encode(salt).decode(), base64.b64encode(digest).decode())


def verify_password(password, encoded):
    try:
        _, salt_text, digest_text = encoded.split("$")
        salt = base64.b64decode(salt_text)
        expected = base64.b64decode(digest_text)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def b64(data):
    return base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode()).rstrip(b"=")


def create_token(user_id):
    header = b64({"alg":"HS256", "typ":"JWT"})
    expires = int(time.time()) + int(os.getenv("JWT_EXPIRATION_MINUTES", "1440")) * 60
    payload = b64({"sub": str(user_id), "exp": expires})
    signed = (header + b"." + payload)
    signature = base64.urlsafe_b64encode(hmac.new(SECRET.encode(), signed, hashlib.sha256).digest()).rstrip(b"=")
    return (signed + b"." + signature).decode()


def decode_token(token):
    try:
        header, payload, signature = token.split(".")
        signed = f"{header}.{payload}".encode()
        expected = base64.urlsafe_b64encode(hmac.new(SECRET.encode(), signed, hashlib.sha256).digest()).rstrip(b"=").decode()
        if not hmac.compare_digest(signature, expected):
            return None
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        if data["exp"] < time.time():
            return None
        return int(data["sub"])
    except Exception:
        return None
