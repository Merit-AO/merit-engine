"""
Stellar strkey codec (stdlib only): the "G..." public-address and "S..." seed
encoding. A participant is identified by their G-address; we decode it to the raw
32-byte Ed25519 public key to verify their signed votes.

Format: base32( version_byte || 32-byte key || CRC16-XModem(prev, little-endian) )
Version bytes: ed25519 public key = 6<<3 (=> 'G'); ed25519 seed = 18<<3 (=> 'S').
"""
from __future__ import annotations

import base64

VERSION_PUBLIC = 6 << 3    # 48  -> 'G'
VERSION_SEED = 18 << 3     # 144 -> 'S'


def crc16_xmodem(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if (crc & 0x8000) else (crc << 1) & 0xFFFF
    return crc


def _decode(addr: str, version: int) -> bytes:
    raw = base64.b32decode(addr.strip().upper())
    if len(raw) != 35:
        raise ValueError("bad strkey length")
    ver, payload, checksum = raw[0], raw[1:-2], raw[-2:]
    if ver != version:
        raise ValueError(f"bad version byte {ver} (want {version})")
    if crc16_xmodem(raw[:-2]) != int.from_bytes(checksum, "little"):
        raise ValueError("bad checksum")
    return payload


def _encode(payload: bytes, version: int) -> str:
    if len(payload) != 32:
        raise ValueError("payload must be 32 bytes")
    body = bytes([version]) + payload
    chk = crc16_xmodem(body).to_bytes(2, "little")
    return base64.b32encode(body + chk).decode("ascii")


def decode_public(addr: str) -> bytes:
    return _decode(addr, VERSION_PUBLIC)


def decode_secret(seed: str) -> bytes:
    return _decode(seed, VERSION_SEED)


def encode_public(pub32: bytes) -> str:
    return _encode(pub32, VERSION_PUBLIC)


def encode_secret(seed32: bytes) -> str:
    return _encode(seed32, VERSION_SEED)


def is_public_address(s: str) -> bool:
    try:
        decode_public(s)
        return True
    except Exception:
        return False
