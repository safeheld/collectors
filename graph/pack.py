"""Many small pieces in one stored file. The storage bill counts every file saved, so the small pieces the product reads (one company's records, one stretch of the name index, one
account's payments) are saved together, with a list at the front that says where each piece starts; a reader fetches the list once and then only the piece it needs.
File: "BPK1", number of pieces (4 bytes), then for each piece, in order of its key's fingerprint: fingerprint (8 bytes), start (4), length (4); then the pieces themselves."""
import struct
def fnv(b, h):
    for x in b: h = ((h ^ x) * 0x01000193) & 0xffffffff
    return h
def mark(key): b = key.encode(); return fnv(b, 0x811c9dc5) << 32 | fnv(b, 0x5bd1e995)
def slot(s, n=256): return fnv(s.encode(), 0x811c9dc5) % n
def pack(pieces):   # {key: bytes} -> bytes
    K = sorted((mark(k), k) for k in pieces); assert len({m for m, _ in K}) == len(K), "two keys share a fingerprint"
    head = bytearray(b"BPK1" + struct.pack("<I", len(K))); at = 0
    for m, k in K: n = len(pieces[k]); head += struct.pack("<IIII", m >> 32, m & 0xffffffff, at, n); at += n
    assert at < 1 << 32; return bytes(head) + b"".join(pieces[k] for _, k in K)
def places(pieces):   # {key: (first byte in the stored file, length)}: where pack() puts each piece
    K = sorted((mark(k), k) for k in pieces); at = 8 + 16 * len(K); out = {}
    for _, k in K: out[k] = (at, len(pieces[k])); at += len(pieces[k])
    return out
def unpack(b, key):
    n = struct.unpack_from("<I", b, 4)[0]; m = mark(key); lo, hi = 0, n
    while lo < hi:
        c = (lo + hi) // 2; a, z, at, ln = struct.unpack_from("<IIII", b, 8 + 16 * c); v = a << 32 | z
        if v == m: return b[8 + 16 * n + at: 8 + 16 * n + at + ln]
        if v < m: lo = c + 1
        else: hi = c
    return None
def entries(b):   # every piece of a pack with its key's fingerprint, in the pack's own order (the keys themselves are not kept in a pack)
    n = struct.unpack_from("<I", b, 4)[0]; base = 8 + 16 * n
    for c in range(n):
        a, z, at, ln = struct.unpack_from("<IIII", b, 8 + 16 * c); yield a << 32 | z, b[base + at: base + at + ln]
def pack_marked(pieces):   # {fingerprint: bytes} -> bytes: the same file pack() writes, for pieces known by their fingerprint only
    K = sorted(pieces); head = bytearray(b"BPK1" + struct.pack("<I", len(K))); at = 0
    for m in K: n = len(pieces[m]); head += struct.pack("<IIII", m >> 32, m & 0xffffffff, at, n); at += n
    assert at < 1 << 32; return bytes(head) + b"".join(pieces[m] for m in K)
