"""GLEIF golden copy: every LEI entity (with national registry number) and parent relationships. Free, daily."""
import csv, io, json, sys, os, time, zipfile, urllib.request
sys.path.insert(0, os.path.dirname(__file__)); from chunks import Chunker
UA = {"User-Agent": "Buckingham-Intelligence/1.0"}
meta = json.load(urllib.request.urlopen(urllib.request.Request("https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest", headers=UA), timeout=60))
d = meta["data"]
lei_url = d["lei2"]["full_file"]["csv"]["url"]; rr_url = d["rr"]["full_file"]["csv"]["url"]
stamp = d.get("publish_date", time.strftime("%Y-%m-%d"))[:10]
def rows(url, path):
    urllib.request.urlretrieve(url, path); z = zipfile.ZipFile(path)
    with z.open(z.namelist()[0]) as fh:
        yield from csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8", errors="replace"))
c = Chunker(f"src/gleif/{stamp}/lei")
for r in rows(lei_url, "/tmp/lei.zip"):
    c.add({"lei": r.get("LEI"), "name": r.get("Entity.LegalName"), "country": r.get("Entity.LegalAddress.Country"),
           "juris": r.get("Entity.LegalJurisdiction"), "ra": r.get("Entity.RegistrationAuthority.RegistrationAuthorityID"),
           "ra_id": r.get("Entity.RegistrationAuthority.RegistrationAuthorityEntityID"), "status": r.get("Entity.EntityStatus"),
           "cat": r.get("Entity.EntityCategory"), "form": r.get("Entity.LegalForm.EntityLegalFormCode"),
           "city": r.get("Entity.LegalAddress.City"), "pc": r.get("Entity.LegalAddress.PostalCode")})
c.close({"source": lei_url})
os.remove("/tmp/lei.zip")
c = Chunker(f"src/gleif/{stamp}/rr")
for r in rows(rr_url, "/tmp/rr.zip"):
    c.add({"from": r.get("Relationship.StartNode.NodeID"), "to": r.get("Relationship.EndNode.NodeID"),
           "type": r.get("Relationship.RelationshipType"), "status": r.get("Relationship.RelationshipStatus"),
           "start": r.get("Relationship.Period1.startDate") or r.get("Relationship.RelationshipPeriods.RelationshipPeriod.1.StartDate"),
           "pct": r.get("Relationship.RelationshipQuantifiers.RelationshipQuantifier.1.QuantifierAmount")})
c.close({"source": rr_url})
