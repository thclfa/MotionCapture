import dotenv
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.asymmetric import rsa
import datetime

load_dotenv()

if __name__ == '__main__':
    SSL_CERT_FILE= os.getenv('SSL_CERT_FILE', 'cert.pem')
    SSL_KEY_FILE= os.getenv('SSL_KEY_FILE', 'key.pem')
    HOST_NAME = os.getenv('HOST_NAME', u'localhost')

    key = rsa.generate_private_key(65537, 2048, default_backend())
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, HOST_NAME),
    ])
    cert = x509.CertificateBuilder().subject_name(subject).issuer_name(issuer).public_key(
        key.public_key()
    ).serial_number(x509.random_serial_number()).not_valid_before(
        datetime.datetime.now(datetime.UTC)
    ).not_valid_after(
        datetime.datetime.now(datetime.UTC) + datetime.timedelta(days=3650)
    ).sign(key, hashes.SHA256(), default_backend())

    open(SSL_CERT_FILE, 'wb').write(cert.public_bytes(serialization.Encoding.PEM))
    open(SSL_KEY_FILE, 'wb').write(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()
    ))
    print(f'Generated {SSL_CERT_FILE} and {SSL_KEY_FILE}')
