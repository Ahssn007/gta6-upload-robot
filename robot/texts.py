"""Every word the robot writes, in English (en), Arabic (ar) and Urdu (ur).

Claude edits the hook bank and opening lines here in the weekly review.
"""

LANGS = ["en", "ar", "ur"]
TITLE_LIMIT = 100

CHANNEL_DESCRIPTION = {
    "en": (
        "The full GTA 6 story, mission by mission, played on PS5 with no commentary. "
        "A new mission every day, plus two Shorts with the best chases, shootouts and crashes. "
        "Subtitles in English, Arabic and Urdu. Start with Chapter 1 in the playlists and follow "
        "the whole story. Subscribe so you don't miss the next mission.\n\n"
        "Unofficial fan channel, not affiliated with Rockstar Games."
    ),
    "ar": (
        "قصة GTA 6 كاملة، مهمة بمهمة، على PS5 وبدون تعليق. مهمة جديدة كل يوم، ومعها مقطعان قصيران "
        "لأقوى المطاردات والمعارك والحوادث. الترجمة متوفرة بالعربية والإنجليزية والأردية. ابدأ من الفصل "
        "الأول في قوائم التشغيل وتابع القصة كاملة. اشترك حتى لا تفوتك المهمة القادمة.\n\n"
        "قناة معجبين غير رسمية، وليست تابعة لشركة Rockstar Games."
    ),
    "ur": (
        "GTA 6 کی پوری کہانی، مشن بہ مشن، PS5 پر بغیر کمنٹری کے۔ ہر روز ایک نیا مشن، اور ساتھ میں دو "
        "شارٹس جن میں بہترین پیچھا، فائرنگ اور حادثات ہوں گے۔ سب ٹائٹلز انگریزی، عربی اور اردو میں دستیاب ہیں۔ "
        "پلے لسٹ میں چیپٹر 1 سے شروع کریں اور پوری کہانی دیکھیں۔ اگلا مشن مس نہ کرنے کے لیے سبسکرائب کریں۔\n\n"
        "یہ ایک غیر سرکاری فین چینل ہے، Rockstar Games سے اس کا کوئی تعلق نہیں۔"
    ),
}

CHANNEL_KEYWORDS = ('"GTA 6" "GTA VI" "GTA 6 walkthrough" "GTA 6 gameplay" '
                    '"GTA 6 no commentary" "GTA 6 PS5" "GTA 6 full game" "GTA 6 missions"')

PLAYLISTS = {
    "full": {
        "en": "GTA 6 Full Story Walkthrough (No Commentary)",
        "ar": "تختيم قصة GTA 6 كاملة (بدون تعليق)",
        "ur": "GTA 6 مکمل کہانی واک تھرو (بغیر کمنٹری)",
    },
    "chapter": {
        "en": "GTA 6 Chapter {c} Walkthrough (No Commentary)",
        "ar": "تختيم GTA 6 الفصل {c} (بدون تعليق)",
        "ur": "GTA 6 چیپٹر {c} واک تھرو (بغیر کمنٹری)",
    },
    "shorts": {
        "en": "GTA 6 Best Moments (Shorts)",
        "ar": "أقوى لحظات GTA 6",
        "ur": "GTA 6 کے بہترین لمحات",
    },
}

# What a video is called inside titles: "Chapter 1, Mission 3", "Mission 3" or "Part 7".
# The robot counts missions itself; chapters and names appear once they are known
# (from a "C1 M1 Name" folder or from state/labels.json).
LABEL = {
    "en": {"cm": "Chapter {c}, Mission {m}", "m": "Mission {m}", "p": "Part {n}"},
    "ar": {"cm": "الفصل {c}، المهمة {m}", "m": "المهمة {m}", "p": "الجزء {n}"},
    "ur": {"cm": "چیپٹر {c}، مشن {m}", "m": "مشن {m}", "p": "حصہ {n}"},
}

MISSION_TITLE = {
    "en": "GTA 6 Walkthrough Part {n}{rest}{name} (No Commentary)",
    "ar": "تختيم GTA 6 الجزء {n}{rest}{name} (بدون تعليق)",
    "ur": "GTA 6 واک تھرو حصہ {n}{rest}{name} (بغیر کمنٹری)",
}

OPENERS = {
    "en": [
        "The story keeps moving. Here is {label} from start to finish.",
        "{label}, played straight through with nothing cut out.",
        "Picking up right where the last video ended: {label}.",
        "Every objective, start to finish, with game audio only: {label}.",
        "The story goes on with {label}. Grab a seat and watch the whole thing.",
        "No talking, no skipping: {label} in full.",
    ],
    "ar": [
        "القصة تكمل: {label} من البداية للنهاية.",
        "{label} بدون أي قص.",
        "نكمل من حيث انتهى الفيديو السابق: {label}.",
    ],
    "ur": [
        "کہانی آگے بڑھتی ہے: {label} شروع سے آخر تک۔",
        "{label}، بغیر کسی کٹ کے۔",
        "پچھلی ویڈیو جہاں ختم ہوئی تھی وہیں سے: {label}۔",
    ],
}

MISSION_BODY = {
    "en": ("{opener}\n\n{label}{name}. Played on PS5, game audio only, no commentary.\n\n"
           "{links}\n\nSubtitles: English, Arabic, Urdu (tap CC).\n"
           "Unofficial fan channel, not affiliated with Rockstar Games.\n\n"
           "#GTA6 #GTA6Walkthrough #GTA6Gameplay"),
    "ar": ("{opener}\n\n{label}{name}. على PS5، صوت اللعبة فقط، بدون تعليق.\n\n"
           "{links}\n\nالترجمة: الإنجليزية، العربية، الأردية (اضغط CC).\n"
           "قناة معجبين غير رسمية، وليست تابعة لشركة Rockstar Games.\n\n"
           "#GTA6 #GTA6Walkthrough #GTA6Gameplay"),
    "ur": ("{opener}\n\n{label}{name}۔ PS5 پر، صرف گیم کی آواز، بغیر کمنٹری۔\n\n"
           "{links}\n\nسب ٹائٹلز: انگریزی، عربی، اردو (CC دبائیں)۔\n"
           "یہ ایک غیر سرکاری فین چینل ہے، Rockstar Games سے اس کا کوئی تعلق نہیں۔\n\n"
           "#GTA6 #GTA6Walkthrough #GTA6Gameplay"),
}

LINK_LABELS = {
    "en": {"prev": "Previous video", "full": "Full story playlist", "chapter": "Chapter {c} playlist"},
    "ar": {"prev": "الفيديو السابق", "full": "القصة كاملة", "chapter": "الفصل {c}"},
    "ur": {"prev": "پچھلی ویڈیو", "full": "مکمل کہانی", "chapter": "چیپٹر {c}"},
}

SHORT_TITLE = {"en": "{hook} | GTA 6 #shorts", "ar": "{hook} | GTA 6 #shorts", "ur": "{hook} | GTA 6 #shorts"}

SHORT_BODY = {
    "en": "Full video: {url}\n{label}{name}\n\n#GTA6 #shorts",
    "ar": "الفيديو كامل: {url}\n{label}{name}\n\n#GTA6 #shorts",
    "ur": "پوری ویڈیو: {url}\n{label}{name}\n\n#GTA6 #shorts",
}

CLIP_BODY = {
    "en": "GTA 6 on PS5, game audio only.\n{playlist}\n#GTA6 #shorts",
    "ar": "GTA 6 على PS5، صوت اللعبة فقط.\n{playlist}\n#GTA6 #shorts",
    "ur": "GTA 6 PS5 پر، صرف گیم کی آواز۔\n{playlist}\n#GTA6 #shorts",
}
CLIP_PLAYLIST_LINE = {"en": "Full story: {url}\n", "ar": "القصة كاملة: {url}\n", "ur": "مکمل کہانی: {url}\n"}

# On-screen hook is the English one; titles switch language by viewer.
HOOKS = [
    {"en": "This went wrong so fast", "ar": "كل شيء خرب بسرعة", "ur": "سب کچھ اتنی جلدی خراب ہو گیا"},
    {"en": "The police had no chance", "ar": "الشرطة ما كان عندها فرصة", "ur": "پولیس کے پاس کوئی موقع نہیں تھا"},
    {"en": "Wait for the ending", "ar": "انتظر النهاية", "ur": "آخر تک دیکھیں"},
    {"en": "Nobody saw this coming", "ar": "ما حد توقع هذا", "ur": "یہ کسی نے سوچا بھی نہیں تھا"},
    {"en": "One mistake and it's over", "ar": "غلطة وحدة وخلاص", "ur": "ایک غلطی اور کھیل ختم"},
    {"en": "Craziest escape so far", "ar": "أغرب هروب حتى الآن", "ur": "اب تک کا سب سے پاگل فرار"},
    {"en": "Vice City doesn't forgive", "ar": "فايس سيتي ما ترحم", "ur": "وائس سٹی معاف نہیں کرتا"},
    {"en": "That was way too close", "ar": "كانت قريبة جداً", "ur": "بال بال بچے"},
    {"en": "Full send, no brakes", "ar": "بدون فرامل", "ur": "بریک کا کوئی سوال نہیں"},
    {"en": "How did this even work", "ar": "كيف زبطت هذي؟", "ur": "یہ کیسے ہو گیا؟"},
    {"en": "They were not ready", "ar": "ما كانوا جاهزين", "ur": "وہ تیار نہیں تھے"},
    {"en": "This mission got intense", "ar": "المهمة ولعت", "ur": "مشن میں ماحول گرم ہو گیا"},
]

TAGS = ["GTA 6", "GTA VI", "GTA 6 walkthrough", "GTA 6 gameplay", "GTA 6 no commentary",
        "GTA 6 PS5", "GTA 6 full game", "GTA 6 missions"]


def _name_part(name, sep):
    return f"{sep} {name}" if name else ""


def label(lang, n, c=None, m=None):
    forms = LABEL[lang]
    if c and m:
        return forms["cm"].format(c=c, m=m)
    if m:
        return forms["m"].format(m=m)
    return forms["p"].format(n=n)


def mission_title(lang, n, c, m, name):
    template = MISSION_TITLE[lang]
    rest = " - " + label(lang, n, c, m) if m else ""
    title = template.format(n=n, rest=rest, name=_name_part(name, ":"))
    if len(title) > TITLE_LIMIT and name:
        room = TITLE_LIMIT - len(template.format(n=n, rest=rest, name=_name_part("", ":"))) - 3
        short = name[: max(room - 1, 0)].rstrip() + "…"
        title = template.format(n=n, rest=rest, name=_name_part(short, ":") if room > 4 else "")
    return title[:TITLE_LIMIT]


def mission_description(lang, opener_index, n, c, m, name, links):
    lab = label(lang, n, c, m)
    openers = OPENERS[lang]
    opener = openers[opener_index % len(openers)].format(label=lab)
    labels = LINK_LABELS[lang]
    lines = []
    if links.get("prev"):
        lines.append(f"▶ {labels['prev']}: {links['prev']}")
    if links.get("full"):
        lines.append(f"▶ {labels['full']}: {links['full']}")
    if links.get("chapter") and c:
        lines.append(f"▶ {labels['chapter'].format(c=c)}: {links['chapter']}")
    return MISSION_BODY[lang].format(opener=opener, label=lab, name=_name_part(name, ":"),
                                     links="\n".join(lines)).replace("\n\n\n\n", "\n\n")


def short_title(lang, hook):
    return SHORT_TITLE[lang].format(hook=hook[lang])[:TITLE_LIMIT]


def short_description(lang, url, n, c, m, name):
    return SHORT_BODY[lang].format(url=url, label=label(lang, n, c, m), name=_name_part(name, ":"))


def clip_description(lang, playlist_url=None):
    line = CLIP_PLAYLIST_LINE[lang].format(url=playlist_url) if playlist_url else ""
    return CLIP_BODY[lang].format(playlist=line)


def playlist_title(kind, lang, c=None):
    return PLAYLISTS[kind][lang].format(c=c)
