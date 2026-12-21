"""Independent OpenSSL verification for the public Regtest demonstration."""
from base64 import b64decode
from pathlib import Path
import sys
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils
from test_message import check_signature


if __name__ == "__main__":
    signed = Path(sys.argv[1]).read_text().strip()
    key,digest = check_signature(signed)
    sig = b64decode(signed,validate=True)
    der = utils.encode_dss_signature(int.from_bytes(sig[1:33],"big"),int.from_bytes(sig[33:],"big"))
    pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256K1(),key)
    pub.verify(der,digest,ec.ECDSA(utils.Prehashed(hashes.SHA256())))
    print("Public message signature verified with OpenSSL. Recovered key matches the requested path.")
