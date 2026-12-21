"""List the Slovak RPO bulk export bucket (S3-compatible listing): object names and sizes only."""
import urllib.request, re
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
x = urllib.request.urlopen(urllib.request.Request("https://frkqbrydxwdp.compat.objectstorage.eu-frankfurt-1.oraclecloud.com/susr-rpo/", headers=UA), timeout=120).read().decode()
ks = re.findall(r"<Key>(.*?)</Key>.*?<Size>(\d+)</Size>", x, re.S)
print("sk objects", len(ks), "truncated", "<IsTruncated>true" in x)
for k, s in ks[-40:]: print("sk", k, s)
