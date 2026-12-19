"""Fixed Hindi scripts (used whenever the agent fails a check), keypad menus, and short replies."""
CONFIDENCE = {"high": "भरोसा ज़्यादा है", "medium": "भरोसा ठीक-ठाक है", "low": "भरोसा कम है"}
# The shelter board's own toll-free control room: https://delhishelterboard.in/main/?page_id=3346
HELPLINE = "रैन बसेरे की मदद के लिए 1 4 4 6 1 पर मुफ़्त फ़ोन कर सकते हैं।"
STOP = "ये कॉल बंद करने के लिए 9 दबाएँ।"
MENU = {
    "dadi": "ठीक हैं तो 1 दबाएँ, दोबारा सुनने के लिए 2।",
    "angithi": "समझ गए तो 1 दबाएँ, दोबारा सुनने के लिए 2।",
    "bed": "रास्ता दोबारा सुनने के लिए 1, अगला रैन बसेरा जानने के लिए 2 दबाएँ।",
    "helper": "आज रात एक चक्कर लगाएँगे तो 1 दबाएँ।",
    "grap": "दोबारा सुनने के लिए 1, सुबह 7 बजे याद दिलाने के लिए 2 दबाएँ।",
    "grap_reminder": "दोबारा सुनने के लिए 1 दबाएँ।",
    "helper_count": "दो अंक दबाएँ, जैसे 5 लोगों के लिए 05। ये कॉल बंद करने के लिए 99 दबाएँ।",
    "family": "",
}
REPLY = {
    "warned": "धन्यवाद। अपना ख़याल रखिए। नमस्ते।",
    "fine": "बहुत अच्छा। अपना ख़याल रखिए, गरम कपड़े पहनिए। नमस्ते।",
    "thanks_round": "धन्यवाद। आपका नाम आज रात के लिए लिख लिया है। सुबह हम पूछेंगे कि कितने लोगों की मदद हुई। सुरक्षित रहिए।",
    "count_saved": "धन्यवाद। आपकी गिनती लिख ली है। नमस्ते।",
    "remind": "ठीक है, सुबह 7 बजे फिर फ़ोन करेंगे। नमस्ते।",
    "remind_failed": "माफ़ कीजिए, याद दिलाने वाला कॉल नहीं लग पाया। नमस्ते।",
    "stopped": "ठीक है, अब आपको सर्दी साथी से कॉल नहीं आएगी। नमस्ते।",
    "no_more": f"माफ़ कीजिए, आस-पास और कोई जगह अभी नहीं मिली। {HELPLINE}",
    "bye": "धन्यवाद। नमस्ते।",
    "time_up": "माफ़ कीजिए, इस कॉल का समय पूरा हो गया है। नमस्ते।",
    "test_round": "धन्यवाद। ये टेस्ट कॉल थी, इसलिए आपका नाम नहीं लिखा गया है। नमस्ते।",
    "test_remind": "धन्यवाद। ये टेस्ट कॉल थी, इसलिए सुबह की कॉल नहीं लगाई गई है। नमस्ते।",
}


def menu(call_type):
    tail = MENU[call_type]
    return tail if call_type == "helper_count" else f"{tail} {STOP}".strip()


def tip(f):
    w, a = f.get("weather", {}), f.get("air", {})
    if (a.get("aqi") or 0) > 200:
        return "सुबह बाहर कम निकलिए, निकलें तो मास्क पहनिए।"
    if w.get("fog_expected"):
        return "कोहरा छँटने के बाद ही बाहर निकलिए।"
    return "गरम कपड़े पहनिए और गुनगुना पानी पीते रहिए।"


def dadi(f):
    s, parts = f["snapshot"], ["नमस्ते, सर्दी साथी से बोल रही हूँ।"]
    w = s.get("weather")
    if w and w["low_c"] is not None:
        parts.append(f"आज {s['district']} में सबसे कम तापमान {w['low_c']} डिग्री रहेगा।")
        if w["fog_expected"]:
            parts.append(f"सुबह कोहरा रहेगा, क़रीब {w['visibility_m']} मीटर तक ही दिखेगा।")
        elif w["visibility_m"] is not None:
            parts.append("घने कोहरे का अनुमान नहीं है।")
    if s.get("air"):
        parts.append(f"हवा का एक्यूआई {s['air']['aqi']} है।")
    if s.get("grap_now", {}).get("stage"):
        parts.append(f"ग्रैप का स्टेज {s['grap_now']['stage']} लागू है।")
    if len(parts) == 1:
        parts.append("माफ़ कीजिए, आज मौसम की ताज़ा जानकारी नहीं मिल पाई।")
    return " ".join(parts + [tip(s)])


def angithi(f):
    """Safety advice is never left to a model: carbon monoxide from a brazier in a closed room kills."""
    w = f["snapshot"].get("weather") or {}
    low = f"आज रात {f['snapshot']['district']} में तापमान {w['tonight_low_c']} डिग्री तक जा सकता है। " if w.get("tonight_low_c") is not None else ""
    return (f"नमस्ते, सर्दी साथी से बोल रही हूँ। {low}बंद कमरे में अंगीठी का धुआँ जानलेवा होता है। अंगीठी जलाएँ तो खिड़की खुली रखिए, "
            "और सोने से पहले उसे कमरे के बाहर रख दीजिए।")


def count_from(shelters):
    """Beds are only ever spoken as a count from a given night, never as certain now."""
    return "पिछली रात की गिनती में" if all(s.get("count_is_from") == "last night" for s in shelters) else "सबसे ताज़ा गिनती में"


def bed(f, index=0):
    options = f["shelters"].get("shelters", [])
    if index >= len(options):
        return "नमस्ते, सर्दी साथी से बोल रही हूँ। माफ़ कीजिए, अभी पास के किसी रैन बसेरे की पक्की जानकारी नहीं है। " + HELPLINE
    o = options[index]
    start = "नमस्ते, सर्दी साथी से बोल रही हूँ। आपके सबसे पास का" if index == 0 else "अगला"
    return (f"{start} रैन बसेरा है {o['name']}। यह {o['direction']} की तरफ़ क़रीब {o['distance_km']} किलोमीटर दूर है। "
            f"{count_from([o])} वहाँ {o['free_beds']} बिस्तर ख़ाली थे।")


def helper(f):
    areas, options = f["areas"].get("areas", []), f["shelters"].get("shelters", [])
    parts = ["नमस्ते, सर्दी साथी से बोल रही हूँ।"]
    if areas:
        parts.append("आज रात सबसे ज़्यादा ठंड " + " और ".join(f"{a['name']} में, {a['tonight_low_c']} डिग्री" for a in areas) + " तक रहेगी।")
    if options:
        parts.append(f"{count_from(options[:2])} आपके पास जगह यहाँ थी: " + ", ".join(f"{o['name']} में {o['free_beds']} बिस्तर" for o in options[:2]) + "।")
    return " ".join(parts)


def grap(f, when="कल"):
    g, r = f["forecast"], f["rules"]
    parts = ["नमस्ते, सर्दी साथी से बोल रही हूँ।"]
    if not g["available"]:
        return parts[0] + " माफ़ कीजिए, आज ग्रैप का अनुमान तैयार नहीं हो पाया।"
    if g["stage"]:
        parts.append(f"हमारा अनुमान है कि {when} दिल्ली में ग्रैप का स्टेज {g['stage']} रहने की संभावना है, {CONFIDENCE[g['confidence']]}।")
    else:
        parts.append(f"हमारा अनुमान है कि {when} दिल्ली में ग्रैप का कोई स्टेज न रहने की संभावना है, {CONFIDENCE[g['confidence']]}।")
    if r["car_restricted"]:
        parts.append("तब आपकी गाड़ी पर रोक हो सकती है।")
    if r["school_hybrid"]:
        parts.append("बच्चे की क्लास ऑनलाइन भी चल सकती है।")
    if not r["car_restricted"] and not r["school_hybrid"]:
        parts.append("इससे आपकी गाड़ी या बच्चे के स्कूल पर रोक का नियम नहीं है।")
    parts.append("पक्का आदेश सी ए क्यू एम ही देता है।")
    return " ".join(parts)


def helper_count(f):
    return "नमस्ते, सर्दी साथी से बोल रही हूँ। कल रात आपने कितने लोगों की मदद की?"


def family(f):
    return ("नमस्ते, सर्दी साथी से बोल रही हूँ। आपके घर के बुज़ुर्ग ने आज सुबह हमारे दोनों फ़ोन नहीं उठाए। "
            "हो सकता है फ़ोन दूर हो। कृपया एक बार उनका हाल पूछ लीजिए।")


TEMPLATES = {"dadi": dadi, "angithi": angithi, "bed": bed, "helper": helper, "grap": grap, "helper_count": helper_count, "family": family,
             "grap_reminder": lambda f: grap(f, "आज")}
