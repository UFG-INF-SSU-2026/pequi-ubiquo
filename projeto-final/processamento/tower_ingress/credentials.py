from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

from cryptography import x509
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID


def parse_csr(pem: str) -> ec.EllipticCurvePublicKey:
    if not isinstance(pem, str) or not 1 <= len(pem) <= 16_384:
        raise ValueError("CSR inválido")
    csr = x509.load_pem_x509_csr(pem.encode("ascii"))
    key = csr.public_key()
    if not isinstance(key, ec.EllipticCurvePublicKey) or not isinstance(key.curve, ec.SECP256R1):
        raise ValueError("A chave do dispositivo deve usar P-256")
    try:
        signature_valid = isinstance(csr.signature_hash_algorithm, hashes.SHA256) and csr.is_signature_valid
    except UnsupportedAlgorithm:
        signature_valid = False
    if not signature_valid:
        raise ValueError("Assinatura do CSR inválida")
    return key


def fingerprint_key(public_key: ec.EllipticCurvePublicKey) -> str:
    return sha256(public_key.public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo,
    )).hexdigest()


@dataclass(frozen=True)
class Authority:
    certificate: x509.Certificate
    private_key: object
    chain: tuple[x509.Certificate, ...] = ()

    @classmethod
    def from_pem(cls, certificate_chain: Path, key_path: Path):
        certificates = x509.load_pem_x509_certificates(certificate_chain.read_bytes())
        key = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
        signer = certificates[0]
        if signer.public_key() != key.public_key():
            raise ValueError("A chave privada não corresponde ao certificado emissor")
        if not signer.extensions.get_extension_for_class(x509.BasicConstraints).value.ca:
            raise ValueError("O certificado emissor precisa ser de uma CA")
        return cls(signer, key, tuple(certificates[1:]))

    def issue(self, identity: str, key: ec.EllipticCurvePublicKey, now: datetime) -> x509.Certificate:
        expiry = min(now + timedelta(hours=12), self.certificate.not_valid_after_utc)
        if now >= expiry or now < self.certificate.not_valid_before_utc:
            raise ValueError("A CA local está fora do período de validade")
        return (
            x509.CertificateBuilder()
            .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, identity)]))
            .issuer_name(self.certificate.subject)
            .public_key(key)
            .serial_number(x509.random_serial_number())
            .not_valid_before(max(now - timedelta(seconds=30), self.certificate.not_valid_before_utc))
            .not_valid_after(expiry)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(self.certificate.public_key()), critical=False)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key), critical=False)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]), critical=False)
            .add_extension(x509.KeyUsage(
                digital_signature=True, content_commitment=False, key_encipherment=False,
                data_encipherment=False, key_agreement=False, key_cert_sign=False, crl_sign=False,
                encipher_only=False, decipher_only=False,
            ), critical=True)
            .sign(self.private_key, hashes.SHA256())
        )

    def chain_pem(self) -> list[str]:
        return [pem(certificate) for certificate in (self.certificate, *self.chain)]


def fingerprint_pem(value: str) -> str:
    return x509.load_pem_x509_certificate(value.encode("ascii")).fingerprint(hashes.SHA256()).hex()


def pem(certificate: x509.Certificate) -> str:
    return certificate.public_bytes(serialization.Encoding.PEM).decode("ascii")
