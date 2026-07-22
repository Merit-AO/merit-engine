"""
Pure-Python Ed25519 (the canonical djb reference implementation), stdlib only —
so the operator can verify participant vote signatures with no dependency and no
account. Stellar keypairs are Ed25519, so a signature made by a Stellar `Keypair`
verifies here against the account's public key.

Slow (bigint math, no windowing) but we verify a handful of votes per round.
Reference: https://ed25519.cr.yp.to/python/ed25519.py (public domain).
"""
from __future__ import annotations

import hashlib
import sys

sys.setrecursionlimit(100000)  # scalarmult/expmod recurse ~bit-length deep

b = 256
q = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493


def _H(m: bytes) -> bytes:
    return hashlib.sha512(m).digest()


def _expmod(bb, e, m):
    if e == 0:
        return 1
    t = _expmod(bb, e // 2, m) ** 2 % m
    if e & 1:
        t = (t * bb) % m
    return t


def _inv(x):
    return _expmod(x, q - 2, q)


d = -121665 * _inv(121666) % q
I = _expmod(2, (q - 1) // 4, q)


def _xrecover(y):
    xx = (y * y - 1) * _inv(d * y * y + 1)
    x = _expmod(xx, (q + 3) // 8, q)
    if (x * x - xx) % q != 0:
        x = (x * I) % q
    if x % 2 != 0:
        x = q - x
    return x


By = 4 * _inv(5) % q
Bx = _xrecover(By)
B = [Bx % q, By % q]


def _edwards(P, Q):
    x1, y1 = P
    x2, y2 = Q
    x3 = (x1 * y2 + x2 * y1) * _inv(1 + d * x1 * x2 * y1 * y2) % q
    y3 = (y1 * y2 + x1 * x2) * _inv(1 - d * x1 * x2 * y1 * y2) % q
    return [x3 % q, y3 % q]


def _scalarmult(P, e):
    if e == 0:
        return [0, 1]
    Q = _scalarmult(P, e // 2)
    Q = _edwards(Q, Q)
    if e & 1:
        Q = _edwards(Q, P)
    return Q


def _encodeint(y):
    bits = [(y >> i) & 1 for i in range(b)]
    return bytes(sum(bits[i * 8 + j] << j for j in range(8)) for i in range(b // 8))


def _encodepoint(P):
    x, y = P
    bits = [(y >> i) & 1 for i in range(b - 1)] + [x & 1]
    return bytes(sum(bits[i * 8 + j] << j for j in range(8)) for i in range(b // 8))


def _bit(h, i):
    return (h[i // 8] >> (i % 8)) & 1


def publickey(sk: bytes) -> bytes:
    h = _H(sk)
    a = 2 ** (b - 2) + sum(2 ** i * _bit(h, i) for i in range(3, b - 2))
    return _encodepoint(_scalarmult(B, a))


def _Hint(m):
    h = _H(m)
    return sum(2 ** i * _bit(h, i) for i in range(2 * b))


def signature(m: bytes, sk: bytes, pk: bytes) -> bytes:
    h = _H(sk)
    a = 2 ** (b - 2) + sum(2 ** i * _bit(h, i) for i in range(3, b - 2))
    r = _Hint(bytes(h[i] for i in range(b // 8, b // 4)) + m)
    R = _scalarmult(B, r)
    S = (r + _Hint(_encodepoint(R) + pk + m) * a) % L
    return _encodepoint(R) + _encodeint(S)


def _isoncurve(P):
    x, y = P
    return (-x * x + y * y - 1 - d * x * x * y * y) % q == 0


def _decodeint(s):
    return sum(2 ** i * _bit(s, i) for i in range(0, b))


def _decodepoint(s):
    y = sum(2 ** i * _bit(s, i) for i in range(0, b - 1))
    x = _xrecover(y)
    if x & 1 != _bit(s, b - 1):
        x = q - x
    P = [x, y]
    if not _isoncurve(P):
        raise ValueError("point not on curve")
    return P


def _checkvalid(s, m, pk):
    if len(s) != b // 4:
        raise ValueError("bad signature length")
    if len(pk) != b // 8:
        raise ValueError("bad public-key length")
    R = _decodepoint(s[: b // 8])
    A = _decodepoint(pk)
    # Reject small-order / identity public keys. The identity and other torsion
    # points ([8]A == identity) make the verification equation degenerate, so an
    # attacker with NO private key can forge a signature that "verifies" under
    # such a key (RFC 8032 / libsodium reject them for exactly this reason).
    if _scalarmult(A, 8) == [0, 1]:
        raise ValueError("small-order public key rejected")
    S = _decodeint(s[b // 8 : b // 4])
    # Enforce 0 <= S < L (RFC 8032). Without it, (R, S) and (R, S+L) are both
    # accepted — signature malleability (two distinct 64-byte sigs for one msg).
    if not (0 <= S < L):
        raise ValueError("signature scalar S out of range [0, L)")
    h = _Hint(_encodepoint(R) + pk + m)
    if _scalarmult(B, S) != _edwards(R, _scalarmult(A, h)):
        raise ValueError("signature does not verify")


# ---- friendly helpers ----
def pub_from_seed(seed32: bytes) -> bytes:
    return publickey(seed32)


def sign(seed32: bytes, msg: bytes) -> bytes:
    return signature(msg, seed32, publickey(seed32))


def verify(pub32: bytes, msg: bytes, sig64: bytes) -> bool:
    try:
        _checkvalid(sig64, msg, pub32)
        return True
    except Exception:
        return False
