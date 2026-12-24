"""Checks that a list of crypto accounts was copied without a mistake: Ethereum's capital letters, Bitcoin's and Tron's check digits and Solana's length all have to fit. Usage: addrcheck.py FILE"""
import hashlib, sys
def keccak(m):
    M = (1 << 64) - 1; rot = lambda x, n: ((x << n) | (x >> (64 - n))) & M if n else x; RC, r = [], 1
    for _ in range(24):
        c = 0
        for j in range(7):
            if r & 1: c ^= 1 << ((1 << j) - 1)
            r = (r << 1) ^ (0x171 if r & 0x80 else 0)
        RC.append(c)
    A = [[0] * 5 for _ in range(5)]; p = bytearray(m) + b"\x01"; p += b"\0" * (-len(p) % 136); p[-1] |= 0x80
    for o in range(0, len(p), 136):
        for i in range(17): A[i % 5][i // 5] ^= int.from_bytes(p[o + 8 * i:o + 8 * i + 8], "little")
        for rc in RC:
            C = [A[x][0] ^ A[x][1] ^ A[x][2] ^ A[x][3] ^ A[x][4] for x in range(5)]; D = [C[x - 1] ^ rot(C[(x + 1) % 5], 1) for x in range(5)]; A = [[A[x][y] ^ D[x] for y in range(5)] for x in range(5)]
            x, y, cur = 1, 0, A[1][0]
            for t in range(24): x, y = y, (2 * x + 3 * y) % 5; cur, A[x][y] = A[x][y], rot(cur, (t + 1) * (t + 2) // 2 % 64)
            A = [[A[x][y] ^ (~A[(x + 1) % 5][y] & M & A[(x + 2) % 5][y]) for y in range(5)] for x in range(5)]; A[0][0] ^= rc
    return b"".join(A[i % 5][i // 5].to_bytes(8, "little") for i in range(4)).hex()
def eth(a): h = a[2:].lower(); k = keccak(h.encode()); return a[2:] == "".join(c.upper() if c.isalpha() and int(k[i], 16) > 7 else c for i, c in enumerate(h))
B32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"; B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b32(a):
    h, d = a.rsplit("1", 1); v = [ord(c) >> 5 for c in h] + [0] + [ord(c) & 31 for c in h] + [B32.index(c) for c in d]; k = 1
    for x in v:
        t = k >> 25; k = (k & 0x1ffffff) << 5 ^ x
        for i, g in enumerate((0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3)): k ^= g if t >> i & 1 else 0
    return k in (1, 0x2bc830a3)
def raw58(a):
    n = 0
    for c in a: n = n * 58 + B58.index(c)
    b = n.to_bytes((n.bit_length() + 7) // 8, "big"); return b"\0" * (len(a) - len(a.lstrip("1"))) + b
def good(a):
    try:
        if a.startswith("0x"): return len(a) == 42 and (a == a.lower() or eth(a))
        if a.startswith("bc1"): return b32(a)
        b = raw58(a); return len(b) == 32 or len(b) == 25 and hashlib.sha256(hashlib.sha256(b[:-4]).digest()).digest()[:4] == b[-4:]
    except ValueError: return False
if __name__ == "__main__":
    L = [l.strip() for l in open(sys.argv[1]) if l.strip()]; bad = [a for a in L if not good(a)]; print("accounts", len(L), "different", len(set(x.lower() for x in L)), "0x", sum(a.startswith("0x") for a in L), "bc1", sum(a.startswith("bc1") for a in L), "wrong", len(bad), bad[:20])
