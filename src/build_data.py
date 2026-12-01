"""
Build the tracker dataset from the Zotero CSV export.

Usage:  python3 -I build_data.py <input.csv> <output.json>

What this does
  1. Reads every record as-is (no rows dropped).
  2. Assigns each record to a project. The export has no project field, so the
     assignment is an explicit key -> project table below (inferred from titles,
     keywords, and author teams). In production this becomes a real field.
  3. Normalizes presentation format, dates (with precision), venues, journals,
     and author names (so one person is counted once).
  4. Flags data-quality issues per record.
"""
import sys, json, re, unicodedata, difflib
from collections import Counter, defaultdict
import pandas as pd

SRC, OUT = sys.argv[1], sys.argv[2]
df = pd.read_csv(SRC, encoding="utf-8-sig", dtype=str, keep_default_na=False)
df = df.apply(lambda col: col.str.strip())

# ----------------------------------------------------------------------------
# Program areas and projects (inferred grouping)
# ----------------------------------------------------------------------------
AREAS = [
    ("rpm",    "Remote monitoring and chronic care"),
    ("bh",     "Behavioral health"),
    ("hosp",   "Hospital and specialty care"),
    ("comm",   "Community access and education"),
    ("evid",   "Data, evaluation and economics"),
    ("tech",   "Emerging technology"),
    ("center", "Center-wide"),
]

PROJECTS = [
    # id, area, name, description, keys
    ("htn", "rpm", "Hypertension remote management",
     "Home blood pressure telemonitoring with remote hypertension management for rural, low-income patients, plus the digital consent process used to enroll them.",
     "RT2RUNCC FN5RDHQI HI7W4BNR 8LTZZPDU 2EJB7RA6 WLE9CS3F 6MG6F6RS 5JPJ7MKX"),
    ("dm", "rpm", "Diabetes telehealth network",
     "The Mississippi Diabetes Telehealth Network: remote monitoring for diabetes and the care-team roles that support it.",
     "YDHGRAFB 2USIJKWV 6XSJBQ7A ZTZ5LWFP 3ZG337KB WS2BLHU2"),
    ("maternal", "rpm", "Maternal health monitoring",
     "Remote blood pressure monitoring for maternal hypertension, glucose monitoring in high-risk pregnancy, and prenatal telehealth use.",
     "PPXV7RTK EML8BCTR QBZE3CK6 AQWEDAPN HB6N8J8R KB6WTRY4 2K2EVDD4"),
    ("dialysis", "rpm", "Home BP monitoring for dialysis",
     "Telehealth-assisted home blood pressure monitoring for in-center hemodialysis patients.",
     "BLPLW8TI 2NWKUGJB RHG23WHJ"),
    ("pedobesity", "rpm", "Pediatric obesity RPM",
     "Remote patient monitoring added to multidisciplinary pediatric obesity treatment.",
     "95MIJLNK GLJ89RZF"),
    ("dpp", "rpm", "Diabetes prevention",
     "Telehealth lifestyle programs for adults with prediabetes and for Black families at risk of diabetes.",
     "RJDPJK4M TTA8RMB5"),
    ("complex", "rpm", "Complex care and nutrition",
     "Multidisciplinary telehealth for complex multi-system illness, including long COVID, and malnutrition and nutrition therapy outcomes.",
     "KLZB3U9Z JCFDAJKF 9MR24DVJ 5QULC6VJ"),
    ("tmh", "bh", "Tele-mental health outcomes",
     "Claims-based studies of tele-mental health use, disparities, and costs among Mississippi Medicaid, Medicare, and pediatric patients.",
     "DFJG56BU QI2SPTKZ IYIVRM5S CZJGA5MP PPYM7LWT SLMV9PNS PQGYAMF4 3X47QTSV EU9ZVSTQ VFCI62XE"),
    ("tbh", "bh", "Telebehavioral health services",
     "Telepsychiatry service use and surveys, a telemental health clinic for justice-involved patients, and evidence on video-based care.",
     "DWUCD4BM GXP7GK94 R4BR762K 5EYCSWCR"),
    ("telemergency", "hosp", "TelEmergency",
     "UMMC's telehealth emergency department network supporting rural hospitals.",
     "SJZ6QQCK FAGUVHY3 U8W37XR8 CI94EBAZ"),
    ("tcc", "hosp", "Tele-critical care",
     "Tele-ICU coverage and virtual critical care nursing for rural Mississippi hospitals.",
     "AJ883Q43 4QEQQQZK GYHA55DK FGYZH7RL UGKLIYV5"),
    ("neuro", "hosp", "TeleNeurology and stroke",
     "Inpatient teleneurology consults at a rural hospital and post-stroke care patterns.",
     "NETKNP57 Y33SY555 ESTL9MFW XU3WU3G4 NI439VJY IQRMWSRN 2VQNMLVB VDUSNPEX"),
    ("vnursing", "hosp", "Virtual nursing",
     "Virtual nurses supporting medical-surgical units, including AI-assisted models and burnout outcomes.",
     "ABNTNH7B 8QH4KJJU MCHJPYDU 35PC7DKT G3XDJ5NK EEHFDLKN Z3H2CVC9"),
    ("surgery", "hosp", "Surgical telehealth",
     "Telehealth and audio-only follow-up for trauma, emergency general surgery, and pediatric surgery patients.",
     "Z27KAE83 7WZYUYRS TIZ7AIVT"),
    ("telerehab", "hosp", "Telerehabilitation",
     "Home-based telerehabilitation after orthopedic surgery and telepractice treatment for aphasia.",
     "HREM5Z75 3GQ484SS E5QQQXQ3 QENZHCCA"),
    ("sbt", "comm", "School-based telehealth",
     "Statewide telehealth in Mississippi's K-12 public schools.",
     "7WTN4N3B E9IYU3RK CNCEEEC6 KI9XK7B2 NZ3Q75EF PHIPFPNK U76MTSBK RTPA6XXY HS3TDUK3"),
    ("echoderm", "comm", "Project ECHO: dermatology",
     "Teledermatology and ECHO training for rural primary care, including the pediatric dermatology series for the Upper Midwest.",
     "FTA4FIZR PU3CX3FF 8UEZQWIM SJAW22RJ Z528JJ6N ZY8T5KRI RR22Z3WJ DLMABTHM 7QPEGTHH HBYRDYHG ZLHAGIFR VBSQR8VT"),
    ("echodental", "comm", "Project ECHO: oral health",
     "Pediatric dentistry ECHO sessions and telehealth training for rural dentists.",
     "78252EZ3 VJ8GZ95K LZBCT4A4 M8QHC2KZ"),
    ("hiv", "comm", "HIV and STI prevention",
     "Remotely delivered PrEP services and ECHO-based STI prevention training.",
     "GJ8AMFCM YK5WTG24 W9SN24AA THNTB5LX N6DRMGX5"),
    ("ntdw", "evid", "National Telehealth Data Warehouse",
     "A national data resource for telehealth research, from design to public release.",
     "Z45A8I4Y H5EFRZVL 2U52MSWD 4KU5LSKZ 3G2WP5TC"),
    ("hie", "evid", "Health information exchange",
     "Statewide health information exchange, electronic referral, and automated research data capture.",
     "23TLTDHV 3PARAMKT ABANCBMM RG3ZMGFN"),
    ("eval", "evid", "Evaluation frameworks and economics",
     "Frameworks for evaluating telehealth programs, cost reviews of remote monitoring, and methods for claims data.",
     "4BE6W8HN D9SKDX7M AALWJA5X NKP748CM 9G4CYP3P NPQBZT57 JS59CCZX BVTMBB4H W753Y4EI"),
    ("primarycare", "evid", "Primary care telehealth outcomes",
     "Medicare claims studies of primary care telehealth: access, utilization, spending, and medication adherence.",
     "693BAJHE CJ8A48I7 CEBMJ5EA X48FMA76 QJQTHLX5"),
    ("vist", "tech", "VR concussion detection (VIST)",
     "Virtual-reality sensorimotor testing to detect and manage concussion.",
     "WUKVGFNM GNMCU77Z LW2VNC3M NNUQLGZC MTQZW56C RQSJUIBD V3YDDNRL"),
    ("vrasd", "tech", "VR social skills for autism",
     "Immersive virtual-reality social skills training and eye-gaze measurement for youth with autism.",
     "WGEX836X HBLCRH7W 3JVY53J6 74ZXTZL6"),
    ("ai", "tech", "AI in telehealth",
     "AI scribes, AI-enabled documentation, and the role of AI in rural care delivery.",
     "I2828YZ4 CWCQF79W 82IMRG4U M4GQVHKY QH9XI56R 7LQXTRYY 2IHV5YEH"),
    ("leadership", "center", "Center strategy and invited talks",
     "Keynotes, invited lectures, and Center of Excellence strategy presentations by Center leadership.",
     "Q7KLWVPX DMS73FF3 FN73I5KJ KLPDV7UK EURYNQ83 Z55PIHAJ 5YGBUDXE PSBRTG3C SYEEHX27 QU6B8BRJ "
     "NEWMNWLX D8L7ETX8 C5USNB8R LIWANVN5 D2K696CE A44QGS5X C7VU2T92 LB3Z3FG4 WAHM7JNP N2CZUPAK "
     "KJRXY33V VVZR2ABD DV4YDKUD AA9RPYTB VKEI2DAW V8CQFIHW PEWXP8RC DDL6CFZ8 FWTGWNE3 5ZMIM42A "
     "CDUU8V4Z RDFDDFLV"),
]

KEY_TO_PROJECT = {}
for pid, area, name, desc, keys in PROJECTS:
    for k in keys.split():
        assert k not in KEY_TO_PROJECT, f"duplicate assignment {k}"
        KEY_TO_PROJECT[k] = pid
all_keys = set(df["Key"])
missing = all_keys - set(KEY_TO_PROJECT)
extra = set(KEY_TO_PROJECT) - all_keys
assert not missing, f"unassigned keys: {missing}"
assert not extra, f"unknown keys in map: {extra}"

# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def clean(s):
    s = (s or "").replace("‐", "-").replace("‑", "-").replace(" ", " ")
    return re.sub(r"\s+", " ", s).strip()

def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")

MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]

def parse_date(raw):
    raw = clean(raw)
    m = re.fullmatch(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?", raw)
    if not m:
        return {"raw": raw, "y": None, "m": None, "d": None, "precision": "none", "sort": "", "label": "No date"}
    y, mo, d = m.group(1), m.group(2), m.group(3)
    y = int(y); mo = int(mo) if mo else None; d = int(d) if d else None
    if d:
        precision, label = "day", f"{MONTHS[mo-1]} {d}, {y}"
        sort = f"{y:04d}-{mo:02d}-{d:02d}"
    elif mo:
        precision, label = "month", f"{MONTHS[mo-1]} {y}"
        sort = f"{y:04d}-{mo:02d}-15"
    else:
        precision, label = "year", str(y)
        sort = f"{y:04d}-06-30"   # mid-year, used only for ordering
    return {"raw": raw, "y": y, "m": mo, "d": d, "precision": precision, "sort": sort, "label": label}

# ----------------------------------------------------------------------------
# Formats, venues, journals
# ----------------------------------------------------------------------------
def format_of(item_type, type_field):
    t = type_field.lower()
    if item_type == "journalArticle": return "article"
    if item_type == "bookSection":    return "chapter"
    if t.startswith("oral"):   return "oral"
    if t.startswith("poster"): return "poster"
    if t.startswith("panel"):  return "panel"
    return "unspecified"

SEARCH = "SEARCH National Telehealth Research Symposium"
VENUE_SERIES = {
    "SEARCH 2021 - The National Telehealth Research Symposium": SEARCH,
    "Society for Education and the Advancement of Research in Connected Health SEARCH 2022 – The National Telehealth Research Symposium": SEARCH,
    "Society for Education and the Advancement of Research in Connected Health Abstracts SEARCH 2023 - The National Telehealth Research Symposium": SEARCH,
    "SEARCH 2025": SEARCH,
    "Nexus 2025 - ATA": "ATA Nexus",
    "ATA 2024 Nexus": "ATA Nexus",
    "ATA Nexus 2026": "ATA Nexus",
    "NRTRC 2024 Conference": "NRTRC Conference",
    "National Telehealth Center of Excellence Webinar Series": "National Telehealth COE Webinar Series",
    "COE Webinar": "National Telehealth COE Webinar Series",
    "Mississippi Telehealth Quarterly Meeting": "Mississippi Telehealth Association Quarterly Meeting",
    "MS Telehealth Association Quarterly Meeting": "Mississippi Telehealth Association Quarterly Meeting",
    "Academy Health Annual Research Meeting": "AcademyHealth Annual Research Meeting",
    "AcademyHealth": "AcademyHealth Annual Research Meeting",
    "CME on the Sands 2025": "MSMA CME on the Sands",
    "MSMA: CME in the Sand": "MSMA CME on the Sands",
    "Community Health Center Association of Mississippi 2025": "Community Health Center Association of Mississippi",
    "CHCMAS": "Community Health Center Association of Mississippi",
    "84th MPHA Public Health Conference": "Mississippi Public Health Association Conference",
    "MS Public Health Association Annual Conference": "Mississippi Public Health Association Conference",
}

JOURNALS = {
    "Telemedicine journal and e-health : the official journal of the American Telemedicine Association": "Telemedicine and e-Health",
    "Telemed Rep": "Telemedicine Reports",
    "Telemedicine reports": "Telemedicine Reports",
    "JMIR research protocols": "JMIR Research Protocols",
    "International journal of environmental research and public health": "International Journal of Environmental Research and Public Health",
    "J Community Psychol": "Journal of Community Psychology",
    "JAMA Cardiol": "JAMA Cardiology",
    "NPJ digital medicine": "npj Digital Medicine",
    "Lancet regional health. Americas": "The Lancet Regional Health – Americas",
    "The journal of behavioral health services & research": "The Journal of Behavioral Health Services & Research",
    "International journal of technology assessment in health care": "International Journal of Technology Assessment in Health Care",
    "Brain sciences": "Brain Sciences",
    "International journal of clinical practice": "International Journal of Clinical Practice",
    "JBI evidence synthesis": "JBI Evidence Synthesis",
    "Clinical psychology review": "Clinical Psychology Review",
    "Journal of primary care & community health": "Journal of Primary Care & Community Health",
    "Surgery in practice and science": "Surgery in Practice and Science",
}

def place_display(p):
    if p in ("Virtual Meeting", "Virtual"): return "Virtual"
    if p == "National Telehealth Center of Excellence Webinar Series": return "Virtual"
    return p

# ----------------------------------------------------------------------------
# Authors: parse, repair known malformed entries, merge spelling variants
# ----------------------------------------------------------------------------
# Record-specific repairs (raw entry -> corrected "Last, Given"). None = drop fragment.
AUTHOR_FIXES = {
    "HS3TDUK3": {"Lindsey Kuiper, B": "Kuiper, Lindsey B.", "Svara Narain": "Narain, Svara",
                 "Sachin Karki": "Karki, Sachin", "Vanessa Trammell": "Trammell, Vanessa",
                 "Anne Norwood, A.": "Norwood, Anne", "Tearsanee Davis, C.": "Davis, Tearsanee",
                 "Gregrey Hall, S.": "Hall, Gregrey", "Christina Wright": "Wright, Christina",
                 "Saurabh Chandra": "Chandra, Saurabh"},
    "ZLHAGIFR": {"Clark": None, "DHA, Josh T.": "Clark, Josh T."},
    "LZBCT4A4": {"McCrary S. J.": "McCrary, S. J.", "Carr E.": "Carr, E.", "Chandra S.": "Chandra, S.",
                 "Koka S.": "Koka, S.", "L., Hughes": "Hughes, L."},
    "KI9XK7B2": {"S., Chandra": "Chandra, S."},
    "PQGYAMF4": {"Saurabh, Chandra": "Chandra, Saurabh"},
    "Z27KAE83": {"Emily, Grenn E.": "Grenn, Emily E.", "Anna, Dickson": "Dickson, Anna",
                 "Jack, Mason": "Mason, Jack", "Chinenye, Iwuchukwu": "Iwuchukwu, Chinenye"},
    "74ZXTZL6": {"Elkin, Dr David": "Elkin, David"},
    "RDFDDFLV": {"Dobbs, Dr Thomas": "Dobbs, Thomas"},
}
AUTHOR_FIX_NOTES = {
    "HS3TDUK3": "Names entered as First Last with stray initials (e.g. “Lindsey Kuiper, B”)",
    "ZLHAGIFR": "A credential split one person into two entries (“Clark; DHA, Josh T.”)",
    "LZBCT4A4": "Names missing the comma, one reversed (“McCrary S. J.”, “L., Hughes”)",
    "KI9XK7B2": "Name reversed (“S., Chandra”)",
    "PQGYAMF4": "Name reversed (“Saurabh, Chandra”)",
    "Z27KAE83": "Four names entered First, Last (“Emily, Grenn E.”)",
    "74ZXTZL6": "Title in the name field (“Elkin, Dr David”)",
    "RDFDDFLV": "Title in the name field (“Dobbs, Dr Thomas”)",
}
# Same person, different given names that the automatic rule can't link.
PERSON_ALIASES = {
    ("elkin", "Thomas David"): ("elkin", "David"),
    ("hall", "Greg"): ("hall", "Gregrey"),
}

SUFFIX_RE = re.compile(r",?\s*\b(Jr\.?|Sr\.?|3rd|III|II)\s*$")

def split_name(entry):
    entry = entry.replace("’", "'").strip()
    last, _, given = entry.partition(",")
    last, given = last.strip(), given.strip()
    given = SUFFIX_RE.sub("", given).strip().rstrip(",").strip()
    return last, given

def given_tokens(given):
    return [t for t in re.split(r"[\s]+", given) if t]

def is_full(tok):
    return len(tok.replace(".", "")) > 1 and not tok.endswith(".")

records_authors = {}   # key -> list of (raw_entry, last, given)
author_issue_keys = set()
for _, r in df.iterrows():
    key = r["Key"]
    entries = [e.strip() for e in r["Author"].split(";") if e.strip()]
    fixes = AUTHOR_FIXES.get(key, {})
    out = []
    for e in entries:
        fixed = fixes.get(e, e)
        if fixed is None:
            continue
        if fixed != e:
            author_issue_keys.add(key)
        last, given = split_name(fixed)
        if (last.lower(), given) in PERSON_ALIASES:
            last, given = PERSON_ALIASES[(last.lower(), given)]
            last = last.capitalize()
        out.append((e, last, given))
    records_authors[key] = out

# Group by (last name without accents, first initial)
groups = defaultdict(list)   # gkey -> list of (raw, last, given)
for key, lst in records_authors.items():
    for raw, last, given in lst:
        toks = given_tokens(given)
        init = toks[0][0].lower() if toks else ""
        gkey = (strip_accents(last).lower(), init)
        groups[gkey].append((raw, last, given, key))

people = {}          # pid -> person
entry_to_pid = {}    # (key, idx) -> pid
def make_pid(last, given):
    base = re.sub(r"[^a-z0-9]+", "-", strip_accents(f"{last} {given}").lower()).strip("-")
    return base or "unknown"

for gkey, entries in groups.items():
    # distinct full first names in this group
    firsts = {}
    for raw, last, given, key in entries:
        toks = given_tokens(given)
        if toks and is_full(toks[0]):
            firsts.setdefault(toks[0].lower(), []).append((raw, last, given, key))
    if len(firsts) <= 1:
        clusters = {"_all": entries}
        ambiguous_initials = False
    else:
        # several different people share last name + initial
        clusters = defaultdict(list)
        for raw, last, given, key in entries:
            toks = given_tokens(given)
            if toks and is_full(toks[0]):
                clusters[toks[0].lower()].append((raw, last, given, key))
            else:
                clusters["_initials"].append((raw, last, given, key))
        ambiguous_initials = True
    for cname, members in clusters.items():
        # display: most frequent variant that contains a full word; else most frequent
        variants = Counter(f"{m[1]}, {m[2]}" if m[2] else m[1] for m in members)
        def has_full(v):
            g = v.partition(",")[2].strip()
            return any(is_full(t) for t in given_tokens(g))
        full_variants = [v for v in variants if has_full(v)]
        pool = full_variants or list(variants)
        display_lf = max(pool, key=lambda v: (variants[v], len(v)))
        last, _, given = display_lf.partition(",")
        last, given = last.strip(), given.strip()
        # prefer accented spelling of the last name if any variant has it
        accented = [m[1] for m in members if m[1] != strip_accents(m[1])]
        if accented: last = accented[0]
        amb = ambiguous_initials and cname == "_initials"
        pid = make_pid(last, given) + ("-unresolved" if amb else "")
        toks = given_tokens(given)
        initials = "".join(t[0].upper() for t in re.split(r"[\s\-]+", given) if t and t[0].isalpha())
        display = f"{given} {last}".strip() if given else last
        people[pid] = {
            "id": pid, "display": display, "last": last, "given": given,
            "cite": f"{last} {initials}".strip(),
            "ambiguous": amb,
            "variants": dict(Counter(m[0].replace("’", "'") for m in members).most_common()),
        }
        for m in members:
            entry_to_pid[(m[3], m[0])] = pid

if "zhang-y-unresolved" in people:
    people["zhang-y-unresolved"]["note"] = "Initials only. Could be Yunxi Zhang or Ying Zhang."

# ----------------------------------------------------------------------------
# Records
# ----------------------------------------------------------------------------
PLACEHOLDER_TITLES = {"untitled oral presentation"}
TITLE_SUSPECT = {
    "SJAW22RJ": "Title is a person’s name",
    "DDL6CFZ8": "Title repeats the event name",
    "ZLHAGIFR": "Title starts with an abstract number (63368)",
}
EXTRA_PREFIXES = ("Section:", "Number Of Volumes:", "Presenters:", "Publisher:")

records = []
for _, r in df.iterrows():
    key = r["Key"]
    item_type = r["Item Type"]
    fmt = format_of(item_type, r["Type"])
    title = clean(r["Title"])
    date = parse_date(r["Date"])
    venue_raw = clean(r["Meeting Name"])
    journal_raw = clean(r["Publication Title"])
    if item_type == "presentation":
        series = VENUE_SERIES.get(venue_raw, venue_raw)
        venue = venue_raw
        if venue_raw in VENUE_SERIES:
            # show the clean series name, plus the meeting year for annual meetings
            yr = re.search(r"\b(20\d\d)\b", venue_raw)
            annual = series not in ("National Telehealth COE Webinar Series",
                                    "Mississippi Telehealth Association Quarterly Meeting")
            if annual:
                venue = f"{series} {yr.group(1) if yr else (date['y'] or '')}".strip()
            else:
                venue = series
    elif item_type == "journalArticle":
        venue = JOURNALS.get(journal_raw, journal_raw)
        series = venue
    else:
        venue = journal_raw
        series = venue
    archive = clean(r["Archive Location"])
    grant_year = None; pmid = None
    m = re.fullmatch(r"Year (\d)", archive)
    if m: grant_year = int(m.group(1))
    elif re.fullmatch(r"\d{6,9}", archive): pmid = archive
    authors = [entry_to_pid[(key, raw)] for raw, last, given in records_authors[key]]

    issues = []
    def flag(code, value=""):
        issues.append({"code": code, "value": value})

    if not title:
        flag("no-title", "Blank")
    elif title.lower() in PLACEHOLDER_TITLES:
        flag("no-title", title)
    if key in TITLE_SUSPECT:
        flag("title-suspect", TITLE_SUSPECT[key])
    if date["precision"] == "none":
        flag("no-date")
    elif date["precision"] == "year":
        flag("year-only", date["raw"])
    if not authors:
        flag("no-authors")
    if item_type == "presentation" and not venue_raw:
        flag("no-venue")
    if item_type == "presentation" and fmt == "unspecified":
        flag("no-format", r["Type"] or "Blank")
    if r["Type"] in ("Oral Presentation", "Poster"):
        flag("format-label", r["Type"])
    if item_type == "journalArticle" and not journal_raw and not r["DOI"]:
        flag("article-incomplete", "No journal, date, or DOI")
    if key in author_issue_keys:
        flag("author-format", AUTHOR_FIX_NOTES.get(key, ""))
    if grant_year:
        flag("archive-grant-year", archive)
    if pmid:
        flag("archive-pmid", archive)
    extra = clean(r["Extra"])
    if item_type == "presentation" and extra:
        flag("extra-misc", extra)
    place = clean(r["Place"])
    if place in ("National Telehealth Center of Excellence Webinar Series", "Tulane University", "San Diego"):
        flag("place-format", place)
    # venue name carries a year that disagrees with the date
    ym = re.search(r"\b(20\d\d)\b", venue_raw)
    if ym and date["y"] and int(ym.group(1)) != date["y"]:
        flag("date-venue-mismatch", f"Dated {date['y']}, venue says {ym.group(1)}")

    if item_type == "journalArticle":
        status = "Published" if (journal_raw or r["DOI"]) else "No journal recorded"
    elif item_type == "bookSection":
        status = "Published"
    else:
        status = "Presented" if date["y"] else "Date not recorded"

    doi = clean(r["DOI"])
    url = clean(r["Url"])
    if doi and not url: url = ""
    records.append({
        "key": key,
        "itemType": item_type,
        "format": fmt,
        "formatRaw": r["Type"],
        "title": title,
        "date": date,
        "authors": authors,
        "authorsRaw": clean(r["Author"]),
        "venue": venue,
        "venueRaw": venue_raw if item_type == "presentation" else journal_raw,
        "series": series,
        "place": place_display(place) if item_type == "presentation" else "",
        "placeRaw": place,
        "volume": clean(r["Volume"]), "issue": clean(r["Issue"]), "pages": clean(r["Pages"]),
        "publisher": clean(r["Publisher"]), "editors": clean(r["Editor"]), "isbn": clean(r["ISBN"]),
        "doi": doi, "url": url,
        "abstract": clean(r["Abstract Note"]),
        "grantYear": grant_year, "pmid": pmid,
        "dateAdded": r["Date Added"][:10], "dateModified": r["Date Modified"][:10],
        "project": KEY_TO_PROJECT[key],
        "status": status,
        "issues": issues,
    })

# ----------------------------------------------------------------------------
# Same work recorded more than once (encore presentations, abstract -> paper)
# ----------------------------------------------------------------------------
# Hand-curated: identical encore titles, or a presentation and paper with the
# same title stem and author team. Automatic fuzzy matching was too noisy.
SAME_WORK = [
    "MCHJPYDU 35PC7DKT 8QH4KJJU ABNTNH7B",   # virtual nursing, med-surg unit
    "NETKNP57 Y33SY555 ESTL9MFW",            # inpatient teleneurology consults
    "WGEX836X HBLCRH7W",                     # VR gaze fixation, autism
    "PPXV7RTK EML8BCTR",                     # prenatal telehealth, COVID
    "VJ8GZ95K LZBCT4A4",                     # pediatric dentistry ECHO
    "8LTZZPDU 2EJB7RA6",                     # hypertension protocol deviation
    "9MR24DVJ 5QULC6VJ",                     # weight of complexity
    "CWCQF79W 82IMRG4U",                     # AI scribe
    "4QEQQQZK GYHA55DK FGYZH7RL",            # tele-critical care, two rural hospitals
    "THNTB5LX N6DRMGX5",                     # STI ECHO
    "BVTMBB4H JS59CCZX",                     # SMART evaluation framework
    "2USIJKWV 6XSJBQ7A",                     # long-term effects of diabetes RPM
    "Z45A8I4Y H5EFRZVL 2U52MSWD",            # NTDW "new frontier"
    "2VQNMLVB VDUSNPEX",                     # post-stroke care patterns
    "RR22Z3WJ DLMABTHM",                     # expanding the pediatric ECHO model
    "EU9ZVSTQ VFCI62XE",                     # pediatric tele-mental health disparities
    "IYIVRM5S CZJGA5MP",                     # TMH rural-urban trends
    "3X47QTSV PQGYAMF4",                     # Medicaid TMH uptake, major depression
    "HB6N8J8R KB6WTRY4",                     # maternal BP monitoring feasibility
    "X48FMA76 693BAJHE",                     # primary care telehealth, dynamic environment
    "ZLHAGIFR ZY8T5KRI",                     # dermatology ECHO SWOT
    "5YGBUDXE D8L7ETX8",                     # transforming care across the continuum
    "HREM5Z75 3GQ484SS",                     # home-based telerehab after orthopedic surgery
    "BLPLW8TI RHG23WHJ",                     # home BP monitoring for dialysis
]
by_key = {r["key"]: r for r in records}
for i, grp in enumerate(SAME_WORK):
    members = grp.split()
    for k in members:
        assert k in by_key, k
        assert "related" not in by_key[k], f"{k} in two groups"
        by_key[k]["related"] = sorted([m for m in members if m != k], key=lambda m: by_key[m]["date"]["sort"] or "9999")
        by_key[k]["workGroup"] = i

# ----------------------------------------------------------------------------
# Spelling-variant summaries for the data quality view
# ----------------------------------------------------------------------------
venue_variants = defaultdict(Counter)
for r in records:
    if r["itemType"] == "presentation" and r["venueRaw"]:
        venue_variants[r["series"]][r["venueRaw"]] += 1
    if r["itemType"] == "journalArticle" and r["venueRaw"]:
        venue_variants[r["series"]][r["venueRaw"]] += 1
venue_variant_list = [
    {"name": name, "variants": dict(c.most_common()), "total": sum(c.values())}
    for name, c in venue_variants.items() if len(c) > 1
]
venue_variant_list.sort(key=lambda v: (-len(v["variants"]), -v["total"]))

# people whose name appears in several spellings (resolved people only)
person_counts = Counter(pid for r in records for pid in r["authors"])
people_variant_list = sorted(
    [p["id"] for p in people.values() if len(p["variants"]) > 1],
    key=lambda pid: (-len(people[pid]["variants"]), -person_counts[pid]),
)

ISSUES = [
    # code, group, label, explanation
    ("no-title", "missing", "No title", "Blank, or a placeholder such as “Untitled oral presentation”."),
    ("no-date", "missing", "No date", "Without a date the deliverable can’t be placed on the timeline or counted by year."),
    ("no-authors", "missing", "No authors", "Nobody is credited, so it won’t appear under any person."),
    ("no-venue", "missing", "Presentation with no venue", "Meeting or conference name is blank."),
    ("no-format", "missing", "Presentation with no format", "Not marked as oral, poster, or panel."),
    ("article-incomplete", "missing", "Article with no journal, date, or DOI", "Possibly in preparation or under review. Status isn’t recorded anywhere."),
    ("year-only", "precision", "Year only", "Month and day are missing, so these sit at the year level on the timeline."),
    ("title-suspect", "wrong-field", "Title holds something else", "A person’s name, the event name, or an abstract number."),
    ("archive-grant-year", "wrong-field", "Grant year stored in Archive Location",
     f"“Year 1” to “Year 4”. Recorded for {sum(1 for r in records if r['grantYear'] and r['itemType']=='journalArticle')} "
     f"of {sum(1 for r in records if r['itemType']=='journalArticle')} articles and "
     f"{sum(1 for r in records if r['grantYear'] and r['itemType']=='presentation') or 'no'} presentations."),
    ("archive-pmid", "wrong-field", "PubMed ID stored in Archive Location", "Should be its own PMID field."),
    ("extra-misc", "wrong-field", "Details stored in Extra", "Abstract or section numbers, series names, and other notes."),
    ("place-format", "wrong-field", "Place holds something else", "A webinar series, an institution, or a city with no state."),
    ("author-format", "inconsistent", "Author names entered incorrectly", "Reversed, First Last order, or titles and credentials in the name. Repaired here for counting."),
    ("format-label", "inconsistent", "Format label spelled differently", "“Oral Presentation” and “Poster” instead of the usual labels."),
    ("date-venue-mismatch", "conflict", "Date and venue disagree", "The year in the venue name doesn’t match the recorded date."),
]
ISSUE_GROUPS = [
    ("missing", "Missing information"),
    ("inconsistent", "Entered inconsistently"),
    ("wrong-field", "Information in the wrong field"),
    ("conflict", "Conflicting values"),
    ("precision", "Could be more precise"),
]

data = {
    "meta": {
        "source": "Zotero library export (UMMC_Telehealth_COE_v2.csv)",
        "records": len(records),
        "lastModified": max(r["dateModified"] for r in records),
        "lastAdded": max(r["dateAdded"] for r in records),
        "years": [2019, 2026],
    },
    "areas": [{"id": a, "name": n} for a, n in AREAS],
    "projects": [{"id": p, "area": a, "name": n, "description": d, "kind": "program" if p == "leadership" else "research"}
                 for p, a, n, d, _ in PROJECTS],
    "people": people,
    "records": sorted(records, key=lambda r: r["date"]["sort"] or "0000", reverse=True),
    "issues": [{"code": c, "group": g, "label": l, "explanation": e} for c, g, l, e in ISSUES],
    "issueGroups": [{"id": g, "label": l} for g, l in ISSUE_GROUPS],
    "venueVariants": venue_variant_list,
    "peopleVariants": people_variant_list,
}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, separators=(",", ":"))

# ----------------------------------------------------------------------------
# Report
# ----------------------------------------------------------------------------
print("records", len(records))
print("item types", Counter(r["itemType"] for r in records))
print("formats", Counter(r["format"] for r in records))
print("projects", len(PROJECTS))
pc = Counter(r["project"] for r in records)
for p, a, n, d, _ in PROJECTS:
    sub = [r for r in records if r["project"] == p]
    print(f"  {p:12s} {len(sub):3d}  art={sum(r['itemType']=='journalArticle' for r in sub)} pres={sum(r['itemType']=='presentation' for r in sub)} ch={sum(r['itemType']=='bookSection' for r in sub)}")
ic = Counter(i["code"] for r in records for i in r["issues"])
print("issues", dict(ic))
print("records with any issue (excl. year-only & archive-grant-year):",
      sum(1 for r in records if any(i["code"] not in ("year-only", "archive-grant-year") for i in r["issues"])))
print("people", len(people), "with variants", len(people_variant_list))
top = person_counts.most_common(15)
for pid, c in top: print(f"  {c:3d} {people[pid]['display']}  {'(ambiguous)' if people[pid]['ambiguous'] else ''}  variants={len(people[pid]['variants'])}")
print("venue variant groups:", [(v['name'], len(v['variants'])) for v in venue_variant_list])
rel = [r for r in records if r.get("related")]
print("records in same-work groups:", len(rel), "groups:", len(SAME_WORK))
print("groups with both a presentation and a publication:",
      sum(1 for g in SAME_WORK if len({by_key[k]['itemType'] for k in g.split()}) > 1))
print("bytes", len(json.dumps(data, ensure_ascii=False, separators=(",", ":"))))
