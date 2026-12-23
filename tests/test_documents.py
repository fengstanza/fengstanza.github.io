"""Every rule of the website against its line in the official document, and every limit exactly at, under and over the number.

    python tests/test_documents.py [folder with the official documents]

The folder (default ../official-documents) holds the exchanges' own files. Without it, or without pdftotext, only the rules are tested.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "official-documents"
bad, done = [], 0


def ok(name, value, shown=""):
    global done
    done += 1
    if not value:
        bad.append(f"{name} {shown}")


# rule id: (words that must stand in the document, field, limit, is the limit itself enough?)
Y = lambda key: lambda v: {key: {"2026": v}}
Y3 = lambda key: lambda v: {key: {"2024": 9999, "2025": 9999, "2026": v}}
F = lambda key: lambda v: {key: v}
LINES = {
    "NSE>NSE": ("NSE-CML-67671", {
        "nse_1": (r"Paid-up equity capital is not less than INR 10 crores", F("paid_up_capital_cr"), 10, True),
        "nse_2": (r"Average capitalisation shall not be less than INR 100 crores.*weekly high and low of the closing prices.*3 months", F("avg_mcap_3m_nse_cr"), 100, True),
        "nse_3": (r"revenue from operations should be greater than INR 100 Cr in the last financial year", Y("revenue_history"), 100, False),
        "nse_4": (r"positive operating profit from operations for at least 2 out 3 financial years", None, None, None),
        "nse_5": (r"listed on SME platform of the Exchange for at least 3 years", F("listed_years"), 3, True),
        "nse_6": (r"public shareholders should be at least 500", F("public_shareholders"), 500, True),
        "nse_7": (r"Promoter and Promoter Group shall be holding at least 20%", F("promoter_holding_pct"), 20, True),
        "nse_8": (r"net worth of the company should be at least 75 crores", Y("net_worth_history"), 75, True),
        "nse_9": (r"should not be less than 50% of shares held by them on the date of listing", None, None, None),
        "nse_10": (r"No proceedings have been admitted under Insolvency.*winding up petition admitted by NCLT", None, None, None),
        "nse_11": (r"No debarment of Company/Promoter, subsidiary Company by SEBI", None, None, None),
        "nse_12": (r"No Disqualification/Debarment of director", None, None, None),
        "nse_13": (r"no pending investor complaints in SCORES", None, None, None),
        "nse_14": (r"No Default in respect of payment of interest and /or principal", None, None, None),
        "nse_15": (r"two months from the date the security has come out of the trade-to-trade category or any other surveillance action, by other exchanges", None, None, None),
        "nse_16": (r"No Material regulatory action in the past 3 years", None, None, None)}),
    "NSE>BSE": ("BSE-20260223-19", {
        "bse_1_paid_up": (r"Atleast Rs\. 10 crores", F("paid_up_capital_cr"), 10, True),
        "bse_2": (r"Direct Listing: Rs\. 1000 crores.*SME Migration to Main Board : Rs\. 100 crores.*OR.*Rs\. 100 crores or more for each", None, None, None),
        "bse_2_mktcap": (r"Average of 6 months market capitalisation: Direct Listing: Rs\. 1000 crores", F("avg_mcap_6m_cr"), 1000, True),
        "bse_3a_shares_traded": (r"At least 5% of the weighted average number of equity shares", F("liq_pct_shares"), 5, True),
        "bse_3b_trading_days": (r"Trading on atleast 80% of days", F("liq_pct_days"), 80, True),
        "bse_3c_avg_turnover": (r"Minimum average daily turnover of Rs\. 10 Lakhs", F("liq_avg_turnover_lakh"), 10, True),
        "bse_3d_min_turnover": (r"minimum daily turnover of Rs\. 5 Lakhs", F("liq_min_turnover_lakh"), 5, True),
        "bse_3e_avg_trades": (r"Minimum Average number of daily trades of 50", lambda v: {"total_trades": v * 100, "liq_total_days": 100}, 50, True),
        "bse_3f_min_trades": (r"minimum daily trades of 25", F("min_trades"), 25, True),
        "bse_2_rev_2026": (r"Rs\. 100 crores or more for each of the immediately preceding 3", Y3("revenue_history"), 100, True),
        "bse_4": (r"Average of Rs\. 15 crores.*minimum of Rs\. 10 crores in each", None, None, None),
        "bse_4a_ebitda_avg": (r"Average of Rs\. 15 crores", lambda v: {"ebitda_history": {"2024": v, "2025": v, "2026": v}}, 15, True),
        "bse_4_ebitda_2026": (r"minimum of Rs\. 10 crores in each", Y3("ebitda_history"), 10, True),
        "bse_4c_name": (r"name change within the last one year, at least 50%", None, None, None),
        "bse_5": (r"Rs\. 1 crore\. - in each of the preceding 3", None, None, None),
        "bse_5_nw_2026": (r"Rs\. 1 crore\. - in each", Y3("net_worth_history"), 1, True),
        "bse_6": (r"At least Rs\. 3 crores.*not more than 50%\. are held in monetary assets", None, None, None),
        "bse_6_ta_2026": (r"At least Rs\. 3 crores", Y3("tangible_assets_history"), 3, True),
        "bse_7_promoter_hold": (r"At least 20% at the time of making application", F("promoter_holding_pct"), 20, True),
        "bse_8_lock_in": (r"lock-in criterion shall not apply to companies already listed on a recognized stock exchange with nationwide trading terminals", None, None, None),
        "bse_9": (r"No SEBI debarment orders", None, None, None), "bse_9a": (r"No SEBI debarment orders", None, None, None),
        "bse_9b": (r"not a wilful defaulter or a fraudulent borrower", None, None, None), "bse_9c": (r"not fugitive economic offender", None, None, None),
        "bse_9d": (r"not admitted by NCLT for winding up or under IBC", None, None, None), "bse_9e": (r"Not suspended from trading.*last 12 months", None, None, None),
        "bse_10": (r"100% in demat form", None, None, None), "bse_11": (r"3 \(three\) years track record with no pending non-compliance", None, None, None),
        "bse_12": (r"Listed for atleast 3 \(three\) years", F("listed_years"), 3, True), "bse_13": (r"Minimum 1000 \(one thousand\)", F("public_shareholders"), 1000, True),
        "bse_14": (r"No pending Defaults w\.r\.t bonds", None, None, None), "bse_14a": (r"No pending Defaults w\.r\.t bonds", None, None, None),
        "bse_14b": (r"Certificate from CRA", None, None, None), "bse_14c": (r"Not under any surveillance measures.*2 months cooling off", None, None, None),
        "bse_15": (r"No pending investor complaints on SCORES", None, None, None), "bse_16": (r"Same line of business for 3 \(three\) years at least 50%", None, None, None),
        "bse_17": (r"No audit qualification with regard to going concern", None, None, None)}),
    "BSE>NSE": ("NSE-SME-61057", {
        "nso_1": (r"paid-up equity capital of the applicant shall not be less than 10 crores", F("paid_up_capital_cr"), 10, True),
        "nso_2": (r"shall not be less than 25 crores.*weekly high and low of the closing prices.*3 months", F("avg_mcap_3m_nse_cr"), 25, True),
        "nso_3": (r"positive cash accruals.*for each of the 3 financial years", None, None, None),
        "nso_3_2026": (r"positive cash accruals", Y3("ebitda_history"), 0, False),
        "nso_4": (r"has positive PAT in the immediate Financial Year", Y("pat_history"), 0, False),
        "nso_5": (r"networth\* of the company should be at least 75 crores", Y("net_worth_history"), 75, True),
        "nso_6": (r"listed on SME platform of the Exchange for at least 3 years", F("listed_years"), 3, True),
        "nso_7": (r"last day of preceding quarter from date of application should be at least 1000", F("public_shareholders"), 1000, True),
        "nso_9": (r"Board of Industrial & Financial Reconstruction", None, None, None),
        "nso_10": (r"Track record of atleast three years of either i\. the applicant seeking listing; or ii\. the promoters.*holding at least 20%", None, None, None),
        "nso_11": (r"due diligence certificate not older than 3 months", None, None, None), "nso_12": (r"disclosures for all material Litigation", None, None, None),
        "nso_13": (r"two months from the date the security has come out of trade-to-trade category", None, None, None),
        "nso_14": (r"Redressal mechanism of Investor grievance.*PAN and DIN", None, None, None), "nso_15": (r"Change in Control of a Company/Utilisation of funds", None, None, None)}),
    # BSE's own copy of notice 20261202-11 has no working address, so its words cannot be checked here; read on 23 December 2026.
    "BSE>BSE": (None, {
        "bsd_1": (None, F("paid_up_capital_cr"), 10, True), "bsd_2": (None, F("avg_mcap_3m_cr"), 100, True), "bsd_3": (None, Y("revenue_history"), 100, True),
        "bsd_4": (None, None, None, None), "bsd_4_2026": (None, Y3("ebitda_history"), 1, True), "bsd_5": (None, Y("net_worth_history"), 75, True),
        "bsd_6": (None, F("listed_years"), 3, True), "bsd_7": (None, F("public_shareholders"), 500, True), "bsd_8": (None, F("promoter_holding_pct"), 20, True),
        **{i: (None, None, None, None) for i in ("bsd_8b", "bsd_9", "bsd_10", "bsd_10a", "bsd_10b", "bsd_10c", "bsd_10d", "bsd_10e", "bsd_11", "bsd_12", "bsd_12a", "bsd_12b", "bsd_12c")}}),
}


def rules(cases):
    out = subprocess.run(["node", str(ROOT / "tests" / "run_rules.mjs")], input=json.dumps(cases), capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return [{route: {r[0]: r for r in v["rows"]} for route, v in one.items()} for one in json.loads(out)]


def words():
    """{start of the file name: its text in one line}"""
    if not DOCS.is_dir() or not shutil.which("pdftotext"):
        print("official documents not here: only the rules are tested")
        return {}
    out = {}
    with tempfile.TemporaryDirectory() as t:
        for p in DOCS.iterdir():
            pdf = p
            if p.suffix == ".zip":
                z = zipfile.ZipFile(p)
                pdf = Path(t) / "annexure.pdf"
                pdf.write_bytes(z.read(next(n for n in z.namelist() if "Annexure" in n)))
            if pdf.suffix == ".pdf":
                text = " ".join(subprocess.run(["pdftotext", "-raw", str(pdf), "-"], capture_output=True).stdout.decode("utf-8", "replace").split())
                if p.suffix == ".zip":  # part B: companies from another exchange's SME platform
                    text = text[text.index("B. Eligibility criteria for companies listed on SME platform of other"):]
                out[p.name] = text
    return out


texts, small = words(), 0.001
cases, plan = [], []
for route, (doc, lines) in LINES.items():
    text = next((t for name, t in texts.items() if doc and name.startswith(doc)), None)
    for rid, (pattern, put, limit, enough) in lines.items():
        if text and pattern:
            ok(f"{rid}: words in the document", re.search(pattern, text, re.I), pattern)
        if put:
            for value, want in ((limit, "PASS" if enough else "FAIL"), (limit - small, "FAIL"), (limit + small, "PASS")):
                cases.append(put(value))
                plan.append((route, rid, value, want))
for (route, rid, value, want), got in zip(plan, rules(cases)):
    row = got[route].get(rid)
    ok(f"{rid} with {value}", row and row[1] == want, row and row[1])

# No rule without a line in a document, and none forgotten.
full = {k: {"2024": 9999, "2025": 9999, "2026": 9999} for k in ("revenue_history", "ebitda_history", "net_worth_history", "tangible_assets_history", "pat_history")}
everything = rules([{**full, "listed_years": 4, "monetary_pct_history": {}}])[0]
for route, rows in everything.items():
    here = {i for i in rows if not re.search(r"_(2024|2025)$|_mon_", i)}
    ok(f"{route}: same rules as the document", here == set(LINES[route][1]) - ({"nse_4_2026"}) or here - set(LINES[route][1]) <= {"nse_4_2026"} and set(LINES[route][1]) <= here,
       (sorted(here - set(LINES[route][1])), sorted(set(LINES[route][1]) - here)))

# Two of three years; option A or option B; the lock-in; the track record.
a = {"avg_mcap_6m_cr": 1000, "liq_pct_shares": 5, "liq_pct_days": 80, "liq_avg_turnover_lakh": 10, "liq_min_turnover_lakh": 5, "total_trades": 5000, "liq_total_days": 100, "min_trades": 25}
low, high = {"2024": 50, "2025": 50, "2026": 50}, {"2024": 100, "2025": 100, "2026": 100}
tests = [("two of three profitable years pass", {"ebitda_history": {"2024": -1, "2025": 1, "2026": 1}}, "NSE>NSE", "nse_4", "PASS"),
         ("one of three fails", {"ebitda_history": {"2024": -1, "2025": -1, "2026": 1}}, "NSE>NSE", "nse_4", "FAIL"),
         ("BSE alone: option A is enough", {**a, "revenue_history": low}, "NSE>BSE", "bse_2", "PASS"),
         ("BSE alone: option B is enough", {**a, "avg_mcap_6m_cr": 5, "revenue_history": high}, "NSE>BSE", "bse_2", "PASS"),
         ("BSE alone: ₹999 Cr and low revenue fail", {**a, "avg_mcap_6m_cr": 999, "revenue_history": low}, "NSE>BSE", "bse_2", "FAIL"),
         ("BSE alone: market cap without trading fails", {**a, "min_trades": 24, "revenue_history": low}, "NSE>BSE", "bse_2", "FAIL"),
         ("lock-in does not apply", {}, "NSE>BSE", "bse_8_lock_in", "PASS"), ("track record by the company itself", {"listed_years": 3}, "BSE>NSE", "nso_10", "PASS"),
         ("few promoters do not fail BSE SME to NSE", {"promoter_holding_pct": 5, "listed_years": 3}, "BSE>NSE", "nso_10", "PASS")]
for (name, _, route, rid, want), got in zip(tests, rules([t[1] for t in tests])):
    ok(name, got[route][rid][1] == want, got[route][rid][1])

# Together with NSE: BSE's ₹1,000 Cr must not close the way when no NSE rule failed.
js = """
import { bseWays, waysText } from "./site/render.js";
const y = (v) => ({ 2024: v, 2025: v, 2026: v });
const base = { symbol: "A", fy: 2026, data_until: "2026-12-22", paid_up_capital_cr: 12, avg_mcap_3m_nse_cr: 150, avg_mcap_6m_cr: 150, listed_years: 4, public_shareholders: 600, promoter_holding_pct: 60,
  revenue_history: { 2024: 50, 2025: 60, 2026: 120 }, ebitda_history: y(5), net_worth_history: y(80), tangible_assets_history: y(80) };
const w = (x) => bseWays({ ...base, ...x }).best;
console.log(JSON.stringify([w({}), w({ public_shareholders: 1200, net_worth_history: y(40), revenue_history: y(300), ebitda_history: y(20) }), w({ paid_up_capital_cr: 5 }), waysText(bseWays(base))]));"""
got = json.loads(subprocess.run(["node", "--input-type=module", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout)
ok("meets NSE but not ₹1,000 Cr: open together with NSE", got[0] == "together" and "together with NSE" in got[3], got)
ok("fails NSE's net worth but meets direct listing", got[1] == "alone", got)
ok("fails both", got[2] == "", got)

print(f"{done - len(bad)} of {done} passed" + (f", {len(texts)} official documents read" if texts else ""))
for b in bad:
    print("  FAIL", b)
sys.exit(bool(bad))
