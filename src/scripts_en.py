"""Plain English for the subtitles of the demo calls on the site. The calls themselves are only ever in Hindi."""
from common import districts
from scripts_hi import count_from

HELLO = "Hello, this is Sardi Saathi."
CONFIDENCE = {"high": "high", "medium": "fair", "low": "low"}
DIRECTION = {"उत्तर": "north", "उत्तर-पूर्व": "north-east", "पूर्व": "east", "दक्षिण-पूर्व": "south-east", "दक्षिण": "south",
             "दक्षिण-पश्चिम": "south-west", "पश्चिम": "west", "उत्तर-पश्चिम": "north-west"}
HELPLINE = "For help with shelters, 1 4 4 6 1 is free to call."
STOP = "Press 9 to stop these calls."
MENU = {"dadi": "Press 1 if you are fine, 2 to hear this again.",
        "bed": "Press 1 to hear the way again, 2 for the next shelter.",
        "helper": "Press 1 if you will do a round tonight.",
        "grap": "Press 1 to hear this again, 2 for a reminder at 7 in the morning."}
REPLY = {"fine": "Very good. Take care, and wear warm clothes. Goodbye.",
         "thanks_round": "Thank you. We have noted your name for tonight. In the morning we will ask how many people were helped. Stay safe.",
         "remind": "All right, we will call again at 7 in the morning. Goodbye.",
         "stopped": "All right, you will get no more calls from Sardi Saathi. Goodbye.",
         "no_more": f"Sorry, we could not find another place nearby right now. {HELPLINE}",
         "bye": "Thank you. Goodbye."}


def menu(call_type):
    return f"{MENU[call_type]} {STOP}"


def place(name_hi):
    return next((f"{d['name']} Delhi" if d["id"] != "new-delhi" else "New Delhi" for d in districts() if d["nameHi"] == name_hi), name_hi)


def counted(shelters):
    return "By last night's count" if "पिछली" in count_from(shelters) else "By the latest count"


def dadi(f):
    s = f["snapshot"]
    w, parts = s.get("weather") or {}, [HELLO]
    if w.get("low_c") is not None:
        parts.append(f"Today's low in {place(s['district'])} is {w['low_c']} degrees.")
        if w.get("fog_expected"):
            parts.append(f"There will be fog this morning. You will see only about {w['visibility_m']} metres.")
        elif w.get("visibility_m") is not None:
            parts.append("Dense fog is not expected.")
    if s.get("air"):
        parts.append(f"The air quality index is {s['air']['aqi']}.")
    if (s.get("grap_now") or {}).get("stage"):
        parts.append(f"GRAP Stage {s['grap_now']['stage']} is in force.")
    if len(parts) == 1:
        parts.append("Sorry, we could not get fresh weather today.")
    if ((s.get("air") or {}).get("aqi") or 0) > 200:
        tip = "Go out less in the morning, and wear a mask if you do."
    else:
        tip = "Go out only after the fog clears." if w.get("fog_expected") else "Wear warm clothes and keep sipping warm water."
    return " ".join([*parts, tip])


def bed(f, index=0):
    options = f["shelters"].get("shelters", [])
    if index >= len(options):
        return f"{HELLO} Sorry, we have no reliable news of a shelter near you right now. {HELPLINE}"
    o = options[index]
    start = f"{HELLO} The shelter nearest to you" if index == 0 else "The next shelter"
    return (f"{start} is {o['name']}. It is about {o['distance_km']} kilometres to the {DIRECTION.get(o['direction'], o['direction'])}. "
            f"{counted([o])}, {o['free_beds']} beds were free there.")


def helper(f):
    areas, options, parts = f["areas"].get("areas", []), f["shelters"].get("shelters", [])[:2], [HELLO]
    if areas:
        parts.append("It will be coldest tonight in " + " and ".join(f"{place(a['name'])}, {a['tonight_low_c']} degrees" for a in areas) + ".")
    if options:
        parts.append(f"{counted(options)}, there was space near you: " + ", ".join(f"{o['free_beds']} beds at {o['name']}" for o in options) + ".")
    return " ".join(parts)


def grap(f):
    g, r, parts = f["forecast"], f["rules"], [HELLO]
    if not g["available"]:
        return f"{HELLO} Sorry, today's GRAP forecast is not ready."
    parts.append((f"We think GRAP Stage {g['stage']} is likely in Delhi tomorrow" if g["stage"] else "We think no GRAP stage is likely in Delhi tomorrow")
                 + f"; our confidence is {CONFIDENCE[g['confidence']]}.")
    if r["car_restricted"]:
        parts.append("Your car may then be restricted.")
    if r["school_hybrid"]:
        parts.append("Your child's class may also run online.")
    if not r["car_restricted"] and not r["school_hybrid"]:
        parts.append("That puts no limit on your car or your child's school.")
    return " ".join([*parts, "Only CAQM gives the official order."])


TEMPLATES = {"dadi": dadi, "bed": bed, "helper": helper, "grap": grap}
