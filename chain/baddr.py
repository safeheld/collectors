"""Bitcoin address text to type and payload and back (see baddr.c)."""
import ctypes, hashlib, os, subprocess
import numpy as np
A58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"; A32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
def lib():
    here = os.path.dirname(os.path.abspath(__file__)); subprocess.run(["gcc", "-O3", "-march=native", "-shared", "-fPIC", "-o", "/tmp/baddr.so", here + "/baddr.c"], check=True); L = ctypes.CDLL("/tmp/baddr.so"); L.ba_init(); return L
def decode(L, arr):   # a pyarrow large_string array
    b = arr.buffers(); n = len(arr); off = np.frombuffer(b[1], np.int64, n + 1, arr.offset * 8); data = np.frombuffer(b[2], np.uint8); t = np.empty(n, np.uint8); p = np.zeros((n, 32), np.uint8); q = lambda x: x.ctypes.data_as(ctypes.c_void_p)
    L.ba_run(q(off), q(data), ctypes.c_uint64(n), q(t), q(p)); return t, p
def text(t, p):
    p = bytes(p)
    if t in (1, 2):
        d = bytes([0 if t == 1 else 5]) + p[:20]; d += hashlib.sha256(hashlib.sha256(d).digest()).digest()[:4]; n = int.from_bytes(d, "big"); s = ""
        while n: n, r = divmod(n, 58); s = A58[r] + s
        return "1" * (len(d) - len(d.lstrip(b"\0"))) + s
    v, d, k = (0, p[:20], 1) if t == 3 else (0, p[:32], 1) if t == 4 else (1, p[:32], 0x2bc830a3); acc = bits = 0; w = [v]
    for x in d:
        acc = acc << 8 | x; bits += 8
        while bits >= 5: bits -= 5; w.append(acc >> bits & 31)
    if bits: w.append(acc << (5 - bits) & 31)
    c = 1
    for x in [3, 3, 0, 2, 3] + w + [0] * 6:
        z = c >> 25; c = (c & 0x1ffffff) << 5 ^ x
        for i, g in enumerate((0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3)): c ^= g if z >> i & 1 else 0
    c ^= k; return "bc1" + "".join(A32[x] for x in w + [c >> 5 * (5 - i) & 31 for i in range(6)])
A = np.dtype([("h", "<u8"), ("n", "<u4"), ("t", "u1"), ("p", "u1", (20,))]); B = np.dtype([("h", "<u8"), ("n", "<u4"), ("t", "u1"), ("p", "u1", (32,))]); assert A.itemsize == 33 and B.itemsize == 45
