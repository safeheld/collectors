"""cz-unreliable-vat: Czechia, Financial Administration, register of unreliable VAT payers ("nespolehlivy platce"): companies the tax office has publicly marked for serious breaches of VAT duties;
a customer who pays them becomes liable for their unpaid VAT. The official web service returns the whole list in one answer, no key. The tax number of a company is CZ + its company number (ICO),
so each row joins on CZ-ICO; a number of 9 or 10 digits belongs to a person and is never kept. The list carries no names: the name comes from the company register on the join.
Run: python3 -I read_cz_vat.py"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from conduct_core import *
WS = "https://adisrws.mfcr.cz/adistc/axis2/services/rozhraniCRPDPH.rozhraniCRPDPHSOAP"
BODY = b'<?xml version="1.0" encoding="UTF-8"?><soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"><soapenv:Body><SeznamNespolehlivyPlatceRequest xmlns="http://adis.mfcr.cz/rozhraniCRPDPH/"/></soapenv:Body></soapenv:Envelope>'
x = open(fetch(WS, "cz_np.xml", data=BODY, headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": '"getSeznamNespolehlivyPlatce"'}), encoding="utf-8").read(); O = Out("cz-unreliable-vat", 3000)
for dic, d in re.findall(r'<statusPlatceDPH dic="(\d+)" nespolehlivyPlatce="ANO"(?: datumZverejneniNespolehlivosti="([\d-]+)")?', x):
    if len(dic) != 8: O.st["left out: a person's number"] += 1; continue
    O.put(d or None, "Czechia, Financial Administration", "CZ" + dic, "sanctioned", "tax", None, "https://adisspr.mfcr.cz/pmd/", "Listed as an unreliable VAT payer: serious breach of VAT duties; customers are liable for its unpaid VAT", "CZK", "CZ", None, kind="company", id="CZ-ICO:" + dic, name_from="register")
O.close()
