"""RSA-2048 key exchange (OAEP) and AES-256-GCM message encryption."""

import base64
import os
import threading
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KEYS_DIR = Path("/tmp/netchat/keys") if os.getenv("VERCEL") else Path("keys")
PRIVATE_KEY_PATH = KEYS_DIR / "private.pem"
PUBLIC_KEY_PATH = KEYS_DIR / "public.pem"

_key_lock = threading.Lock()
_private_key: rsa.RSAPrivateKey | None = None
_public_pem: str | None = None


def ensure_rsa_keys() -> None:
    """Generate and persist an RSA-2048 key pair in keys/ once if not present."""
    global _private_key, _public_pem
    with _key_lock:
        if _private_key is not None and _public_pem is not None:
            return
        KEYS_DIR.mkdir(parents=True, exist_ok=True)
        if PRIVATE_KEY_PATH.exists() and PUBLIC_KEY_PATH.exists():
            _private_key = serialization.load_pem_private_key(
                PRIVATE_KEY_PATH.read_bytes(), password=None
            )
            _public_pem = PUBLIC_KEY_PATH.read_text(encoding="utf-8")
            return

        # Generate RSA-2048 key pair (used ONLY for AES session key exchange).
        _private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        priv_bytes = _private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        pub_bytes = _private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        PRIVATE_KEY_PATH.write_bytes(priv_bytes)
        PUBLIC_KEY_PATH.write_bytes(pub_bytes)
        _public_pem = pub_bytes.decode("utf-8")


def get_public_pem() -> str:
    """Return the server's RSA public key in PEM format."""
    ensure_rsa_keys()
    assert _public_pem is not None
    return _public_pem


def decrypt_session_key(enc_key_b64: str) -> bytes:
    """Decrypt a base64-encoded RSA-OAEP encrypted AES-256 session key."""
    ensure_rsa_keys()
    assert _private_key is not None
    ciphertext = base64.b64decode(enc_key_b64)
    return _private_key.decrypt(
        ciphertext,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )


def encrypt_session_key(pubkey_pem: str, aes_key: bytes) -> str:
    """Client helper: encrypt a 32-byte AES key with the server RSA public key (OAEP)."""
    pub = serialization.load_pem_public_key(pubkey_pem.encode("utf-8"))
    ct = pub.encrypt(
        aes_key,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )
    return base64.b64encode(ct).decode("ascii")


def generate_aes_key() -> bytes:
    """Generate a fresh 256-bit (32-byte) random AES session key."""
    return os.urandom(32)


def encrypt_aes_gcm(aes_key: bytes, plaintext: str) -> dict[str, str]:
    """Encrypt UTF-8 text with AES-256-GCM using a fresh random 96-bit nonce."""
    nonce = os.urandom(12)  # Fresh random nonce per message; never reuse (key, nonce).
    ct = AESGCM(aes_key).encrypt(nonce, plaintext.encode("utf-8"), None)
    return {
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ct": base64.b64encode(ct).decode("ascii"),
    }


def decrypt_aes_gcm(aes_key: bytes, nonce_b64: str, ct_b64: str) -> str:
    """Decrypt base64 AES-256-GCM nonce + ciphertext back into UTF-8 plaintext."""
    nonce = base64.b64decode(nonce_b64)
    ct = base64.b64decode(ct_b64)
    pt = AESGCM(aes_key).decrypt(nonce, ct, None)
    return pt.decode("utf-8")
