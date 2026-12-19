"""The number guardrail: nothing numeric is spoken unless a tool returned it, in the same unit."""
import re

DEVANAGARI = str.maketrans("०१२३४५६७८९", "0123456789")
WORDS = ("शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस "
         "चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस "
         "पचास साठ सत्तर अस्सी नब्बे सौ हज़ार हजार लाख पांच छः डेढ़ ढाई आधा पौने सवा साढ़े").split()
UNIT = r"(?:डिग्री|किलोमीटर|मीटर|बिस्तर|बेड|लोग|स्टेज|प्रतिशत)"
# Which tool fields may be spoken with which unit.
UNIT_FIELDS = [(r"डिग्री", ("low_c",)), (r"किलोमीटर|कि\.?मी", ("distance_km",)), (r"मीटर", ("visibility_m",)),
               (r"बिस्तर|बेड|जगह", ("free_beds",))]
MAX_WORDS = 70


def numbers(text):
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", str(text).translate(DEVANAGARI))]


def collect(value, key="", out=None):
    """Numeric tool fields by name, plus digits inside proper names. Timestamps and sources never count."""
    out = {} if out is None else out
    if isinstance(value, dict):
        for k, v in value.items():
            collect(v, k, out)
    elif isinstance(value, (list, tuple)):
        for v in value:
            collect(v, key, out)
    elif isinstance(value, bool):
        pass
    elif isinstance(value, (int, float)):
        if key not in ("lat", "lng"):
            out.setdefault(key, set()).add(float(value))
    elif key == "name" and value:
        out.setdefault("name", set()).update(numbers(value))
    return out


def check(call_type, script, facts_used, tool_results):
    """Returns a list of problems; empty means the script may be spoken."""
    problems, text = [], str(script or "").translate(DEVANAGARI).strip()
    if not text:
        return ["empty script"]
    if len(text.split()) > MAX_WORDS:
        problems.append(f"too long: {len(text.split())} words")
    if len(re.findall(r"[\u0900-\u097F]", text)) < 30:
        problems.append("not in Hindi")
    known = collect(tool_results)
    allowed = set().union(*known.values()) if known else set()
    claimed = {n for f in facts_used or [] for n in numbers(f.get("value", "") if isinstance(f, dict) else f)}
    names = [o["name"] for r in tool_results for o in (r.get("shelters") or []) if isinstance(o, dict)]
    spoken = text
    for name in sorted(names, key=len, reverse=True):  # digits inside an exact shelter name are the name, not a claim
        spoken = spoken.replace(name.translate(DEVANAGARI), " ")
    for n in numbers(spoken):
        if n not in allowed:
            problems.append(f"{n:g} is not in any tool result")
        elif n not in claimed:
            problems.append(f"{n:g} is missing from facts_used")
    # The colloquial minus sign or a decimal split would otherwise slip past the plain comparison.
    if re.search(r"माइनस|-\s*\d+\s*डिग्री", text) and not any(x < 0 for x in known.get("low_c", set())):
        problems.append("negative temperature not in tool results")
    fields = lambda wanted: set().union(*(v for k, v in known.items() if any(k.endswith(w) for w in wanted)), set())
    for unit, wanted in UNIT_FIELDS:
        for m in re.findall(rf"(\d+(?:\.\d+)?)\s*(?:{unit})", spoken):
            if float(m) not in fields(wanted):
                problems.append(f"{m} is not a value for that unit")
    for word in re.findall(r"[\u0900-\u097F]+", spoken):
        if word in WORDS and word not in ("एक", "दो"):  # 'एक' and 'दो' are also everyday words (a, give)
            problems.append(f"number written as a word: {word}")
    if re.search(rf"(?<![\u0900-\u097F])(?:एक|दो)\s+(?:ख़ाली\s+|खाली\s+)?{UNIT}", spoken):
        problems.append("number written as a word with a unit")
    if call_type == "bed" and names and names[0] not in script:
        problems.append("the nearest shelter is not named exactly")
    if call_type == "helper" and names and not any(n in script for n in names):
        problems.append("no shelter is named exactly")
    free_now = re.search("(?:\u0959|\u0916\u093c?)ाली\\s+हैं?", text)  # ख़ाली हैं, however the dotted letter is typed
    if call_type in ("bed", "helper") and names and ("गिनती" not in text or free_now):
        problems.append("free beds must be spoken as a count from a given night, not as certain now")
    if call_type == "grap" and not re.search(r"संभावना|अनुमान|शायद", text):
        problems.append("a forecast must be spoken as likely, not certain")
    if call_type == "grap" and "पक्का आदेश सी ए क्यू एम ही देता है" not in text:
        problems.append("who gives the official order is not said")
    if call_type == "grap" and re.search(r"सामान्य|स्कूल\s+खुल", text):
        problems.append("nobody can promise that school or traffic will be normal")
    return problems


def check_english(script_hi, script_en):
    """Subtitles must carry exactly the numbers that are spoken, and must be English."""
    text = str(script_en or "").strip()
    if not text or re.search(r"[\u0900-\u097F]", text):
        return ["the English subtitles are missing or not in English"]
    return [] if set(numbers(text)) == set(numbers(script_hi)) else ["the English subtitles have different numbers"]
