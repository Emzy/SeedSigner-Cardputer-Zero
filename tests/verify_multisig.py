"""Check the two public QR responses independently with OpenSSL."""
import sys
from pathlib import Path
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils
from embit.psbt import PSBT
from embit.finalizer import finalize_psbt
from test_multisig import transaction, T


def verify(directory):
    p = transaction()
    for i, seed in enumerate(T.multisig_cosigner_seeds[:2]):
        signed = PSBT.parse((directory / f"multi-{i}.psbt").read_bytes())
        if signed.tx.serialize() != p.tx.serialize():
            raise ValueError("Unsigned transaction changed")
        [(key, sig)] = signed.inputs[0].partial_sigs.items()
        if p.inputs[0].bip32_derivations[key].fingerprint.hex() != seed.get_fingerprint() or sig[-1] != 1:
            raise ValueError("Unexpected signer or sighash")
        pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256K1(),key.sec())
        pub.verify(sig[:-1],p.sighash(0),ec.ECDSA(utils.Prehashed(hashes.SHA256())))
        p.inputs[0].partial_sigs[key] = sig
    if len(p.inputs[0].partial_sigs) != 2 or finalize_psbt(p) is None:
        raise ValueError("Could not finalize public fixture")
    print("Both cosigners verified. Transaction unchanged. Finalized locally.")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
