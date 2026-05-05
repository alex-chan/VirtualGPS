"""Self-signed TLS material. iOS app pins the cert SHA-256 at pairing time."""
from __future__ import annotations

import datetime
import hashlib
import socket
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from ._fsutil import chown_to_invoker
from .config import CONFIG_DIR

CERT_PATH = CONFIG_DIR / "cert.pem"
KEY_PATH = CONFIG_DIR / "key.pem"


def _hostnames() -> list[str]:
    names = {"localhost", socket.gethostname()}
    try:
        names.add(socket.gethostname() + ".local")
    except Exception:
        pass
    return sorted(names)


def generate(force: bool = False) -> tuple[Path, Path]:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    chown_to_invoker(CONFIG_DIR)
    if CERT_PATH.exists() and KEY_PATH.exists() and not force:
        chown_to_invoker(CERT_PATH)
        chown_to_invoker(KEY_PATH)
        return CERT_PATH, KEY_PATH

    key = ec.generate_private_key(ec.SECP256R1())
    subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "virtualgps")])
    san = [x509.DNSName(h) for h in _hostnames()]
    san.append(x509.IPAddress(__import__("ipaddress").ip_address("127.0.0.1")))

    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=825))
        .add_extension(x509.SubjectAlternativeName(san), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )

    KEY_PATH.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    KEY_PATH.chmod(0o600)
    CERT_PATH.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    chown_to_invoker(KEY_PATH)
    chown_to_invoker(CERT_PATH)
    return CERT_PATH, KEY_PATH


def fingerprint() -> str:
    der = x509.load_pem_x509_certificate(CERT_PATH.read_bytes()).public_bytes(
        serialization.Encoding.DER
    )
    return hashlib.sha256(der).hexdigest()


def fingerprint_colon() -> str:
    h = fingerprint()
    return ":".join(h[i : i + 2] for i in range(0, len(h), 2))
