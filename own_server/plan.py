"""What runs on our own server, and when. The same jobs that ran on rented machines, in the same order.
A plan is a list of stages; a stage starts when the one before it has ended, even if one of its jobs failed, unless it says "need".
A job is (command, memory in GB). Light jobs run side by side as far as memory and processors allow; a heavy one gets the machine to itself."""
import datetime
Y = datetime.date.today().year
P = lambda mem, *c: [(x, mem) for x in c]
B = lambda x: "graph/build_" + x.replace(" ", ".py ", 1) if " " in x else f"graph/build_{x}.py"
DAILY = [
  {"stage": "collect", "jobs": P(2, "registers/gazettes.py gb", "registers/gazettes.py fr", "registers/gazettes.py es", "registers/uk_accounts.py daily", "news/gdelt.py", "FEED=x news/gdelt.py",
                                 "registers/uk_gov_enforcement.py", "registers/us_doj_news.py 20", "registers/regulator_actions.py 3", "registers/norway_accounts.py 1", "tenders/scan.py")},
  {"stage": "build", "jobs": P(6, *map(B, ["notices", "accounts", "es", "news", "sanctions", "cases", "justice"]))},
  {"stage": "failed", "jobs": P(8, "graph/build_failed.py")},
  {"stage": "serve", "jobs": P(14, "graph/serve.py all 8 3")},
  {"stage": "publish", "need": "serve", "jobs": P(2, "graph/publish.py")},          # a new version goes live only when every part of it was saved
  {"stage": "alerts", "jobs": P(8, "alerts/run.py")},
  {"stage": "after", "jobs": P(6, "graph/exposure.py", "graph/metrics.py")},
]
WEEKLY = [
  {"stage": "collect", "jobs": P(3, "registers/uk_companies_house.py", "registers/uk_psc.py", "registers/gleif.py", "registers/fi_lv.py fi", "registers/fi_lv.py lv", "registers/nordic_baltic.py no", "registers/nordic_baltic.py ee",
                                 "registers/ch.py", "registers/cz_au.py cz", "registers/cz_au.py au1", "registers/cz_au.py au2", "registers/us_states.py co", "registers/us_states.py ny", "registers/us_states.py ct", "registers/us_states.py ctp",
                                 "registers/us_states.py pa", "registers/us_states.py or", "registers/denmark.py index", "registers/regulatory.py", "registers/ukgc_sites.py", "registers/us_goods_risk.py", "registers/world_accounts.py fr",
                                 "registers/world_accounts.py lv", "registers/world_accounts.py ee", "registers/world_accounts.py us", "chain/stellar_names.py", f"trade/colombia_imports.py {Y}", f"trade/colombia_exports.py {Y}", "trade/peru.py 0 1")},
  {"stage": "read", "jobs": P(3, *[f"registers/denmark.py read {p} 4" for p in range(4)])},
  {"stage": "registers", "jobs": P(8, *map(B, ["uk", "fr", "hmrc", "us", "sec", "usx", "icij", "br 0 4", "br 1 4", "br 2 4", "br 3 4"]))
                               + P(4, *map(B, ["ee_no ee", "ee_no no", "fi_lv fi", "fi_lv lv", "cz", "se", "ch", "sk", "au", "ca", "ww", "corg", "cysi", "sechold", "listings", "usfin", "uscare",
                                               "charity", "env", "znames", "ecmd", "ny", "hk", "dk", "ukgone", "uktrade", "co", "coimp", "petrade"]))},
  {"stage": "join 1", "jobs": P(14, "graph/resolve.py 3")}, {"stage": "join 2", "jobs": P(14, "graph/resolve_us.py")}, {"stage": "join 3", "jobs": P(14, "graph/resolve_lei.py")}, {"stage": "join 4", "jobs": P(14, "graph/resolve.py 4")},
  {"stage": "names", "jobs": P(14, "graph/resolve.py 1", "graph/resolve.py 2")},
  {"stage": "match", "jobs": P(8, *map(B, ["licences", "contracts", "pep", "cfpb", "address", "sites", "sec", "leifacts", "labour"]))},
]
MONTHLY = [
  {"stage": "collect", "jobs": P(4, *[f"registers/br.py {x}" for x in ("Empresas", "Socios", "Estabelecimentos", "Naturezas", "Qualificacoes", "Paises", "Municipios")], "registers/jp.py", "registers/wikidata_names.py", "obliged_entities/hmrc_register.py")},
  {"stage": "build", "jobs": P(8, "graph/build_jp.py")},
]
PLANS = {"daily": DAILY, "weekly": WEEKLY, "monthly": MONTHLY}
LEFT_OUT = {"fr_officers/collect.py": "a one-time collection, finished", "registers/denmark_cvr.py": "a one-time collection that needs its own password"}
