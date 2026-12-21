"""Verify signatures returned for the public two-input fixture with OpenSSL."""
import sys
from pathlib import Path
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils
from embit.psbt import PSBT
from embit.finalizer import finalize_psbt
from test_signing import PUBLIC


def verify(signed):
    original = PSBT.from_string(PUBLIC)
    if original.tx.serialize() != signed.tx.serialize():
        raise ValueError("Unsigned transaction changed")
    for i, inp in enumerate(signed.inputs):
        [(pubkey, signature)] = inp.partial_sigs.items()
        if pubkey not in original.inputs[i].bip32_derivations or signature[-1] != 1:
            raise ValueError("Unexpected public key or sighash")
        key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256K1(), pubkey.sec())
        key.verify(signature[:-1],original.sighash(i),ec.ECDSA(utils.Prehashed(hashes.SHA256())))
        original.inputs[i].partial_sigs.update(inp.partial_sigs)
    if finalize_psbt(original) is None:
        raise ValueError("Could not finalize public fixture")
    print("Both signatures verified. Transaction unchanged. Finalized locally without broadcasting.")


if __name__ == "__main__":
    verify(PSBT.parse(Path(sys.argv[1]).read_bytes()))
