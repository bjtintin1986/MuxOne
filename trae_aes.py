# AES helpers for the TRAE agent-v3 transport.
# Adapted from Trae2API-Hub (MIT License, Copyright (c) 2026 Trae2API-Hub contributors).


def _gmul(a, b):
    product = 0
    for _ in range(8):
        if b & 1:
            product ^= a
        high = a & 0x80
        a = (a << 1) & 0xFF
        if high:
            a ^= 0x1B
        b >>= 1
    return product


def _rotl8(value, shift):
    return ((value << shift) | (value >> (8 - shift))) & 0xFF


def _build_sbox():
    inverse = [0] * 256
    for i in range(1, 256):
        for x in range(1, 256):
            if _gmul(i, x) == 1:
                inverse[i] = x
                break
    sbox = []
    for i in range(256):
        v = inverse[i]
        sbox.append(v ^ _rotl8(v, 1) ^ _rotl8(v, 2) ^ _rotl8(v, 3)
                    ^ _rotl8(v, 4) ^ 0x63)
    return sbox


_SBOX = _build_sbox()
_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36)


def _expand_key(key):
    size = len(key)
    if size == 16:
        words, rounds = [list(key[i:i + 4]) for i in range(0, 16, 4)], 44
    elif size == 24:
        words, rounds = [list(key[i:i + 4]) for i in range(0, 24, 4)], 52
    elif size == 32:
        words, rounds = [list(key[i:i + 4]) for i in range(0, 32, 4)], 60
    else:
        raise ValueError("AES key must be 16/24/32 bytes, got %d" % size)
    nk = size // 4
    for i in range(nk, rounds):
        temp = list(words[i - 1])
        if i % nk == 0:
            temp = temp[1:] + temp[:1]
            temp = [_SBOX[b] for b in temp]
            temp[0] ^= _RCON[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            temp = [_SBOX[b] for b in temp]
        words.append([words[i - nk][j] ^ temp[j] for j in range(4)])
    round_keys = []
    for r in range(rounds // 4):
        rk = []
        for c in range(4):
            rk.extend(words[r * 4 + c])
        round_keys.append(rk)
    return round_keys
