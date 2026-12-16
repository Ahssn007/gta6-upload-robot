"""Every word the robot writes, in English (en), Arabic (ar) and Urdu (ur).

Claude edits the hook bank and opening lines here in the weekly review.
"""

LANGS = ["en", "ar", "ur"]
TITLE_LIMIT = 100

CHANNEL_DESCRIPTION = {
    "en": (
        "The full GTA 6 story, mission by mission, played on PS5 with no commentary. "
        "A new mission every day at 6 PM Riyadh time, plus a Short with the best chase, shootout or crash. "
        "English subtitles on every mission, with Arabic and Urdu subtitles added mission by mission. "
        "Start with Chapter 1 in the playlists and follow the whole story. "
        "Subscribe so you don't miss the next mission.\n\n"
        "Unofficial fan channel, not affiliated with Rockstar Games."
    ),
    "ar": (
        "تختيم قراند 6 مترجم: قصة GTA 6 كاملة، مهمة بمهمة، على PS5 وبدون تعليق. مهمة جديدة كل يوم "
        "الساعة 6 مساءً بتوقيت الرياض، ومعها مقطع قصير لأقوى مطاردة أو معركة أو حادث. "
        "ترجمة إنجليزية في كل مهمة، والترجمة العربية والأردية تُضاف مهمة بمهمة. ابدأ من الفصل "
        "الأول في قوائم التشغيل وتابع القصة كاملة. اشترك حتى لا تفوتك المهمة القادمة.\n\n"
        "قناة معجبين غير رسمية، وليست تابعة لشركة Rockstar Games."
    ),
    "ur": (
        "GTA 6 کی پوری کہانی، مشن بہ مشن، PS5 پر بغیر کمنٹری کے۔ ہر روز ریاض وقت کے مطابق شام 6 بجے "
        "ایک نیا مشن، اور ساتھ میں ایک شارٹ جس میں بہترین پیچھا، فائرنگ یا حادثہ ہو۔ ہر مشن پر انگریزی "
        "سب ٹائٹلز، اور عربی و اردو سب ٹائٹلز مشن بہ مشن شامل کیے جا رہے ہیں۔ پلے لسٹ میں چیپٹر 1 سے "
        "شروع کریں اور پوری کہانی دیکھیں۔ اگلا مشن مس نہ کرنے کے لیے سبسکرائب کریں۔\n\n"
        "یہ ایک غیر سرکاری فین چینل ہے، Rockstar Games سے اس کا کوئی تعلق نہیں۔"
    ),
}

CHANNEL_KEYWORDS = ('"GTA 6" "GTA VI" "GTA 6 walkthrough" "GTA 6 gameplay" '
                    '"GTA 6 no commentary" "GTA 6 PS5" "GTA 6 full game" "GTA 6 missions" '
                    '"قراند 6" "تختيم قراند 6" "جي تي اي 6" "GTA 6 مترجم" "GTA 6 Urdu"')

PLAYLISTS = {
    "full": {
        "en": "GTA 6 Full Story Walkthrough (No Commentary)",
        "ar": "تختيم قراند 6 مترجم كامل (بدون تعليق)",
        "ur": "GTA 6 مکمل کہانی واک تھرو (بغیر کمنٹری)",
    },
    "chapter": {
        "en": "GTA 6 Chapter {c} Walkthrough (No Commentary)",
        "ar": "تختيم قراند 6 مترجم – الفصل {c}",
        "ur": "GTA 6 چیپٹر {c} واک تھرو (بغیر کمنٹری)",
    },
    "shorts": {
        "en": "GTA 6 Best Moments (Shorts)",
        "ar": "أقوى لحظات قراند 6",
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

# Titles lead with the mission name (growth playbook, Dec 13). "{num}" is the mission number
# (the part number until the mission is known); "{what}" is "Mission 4", else "Part 4".
# A title names Arabic & Urdu subtitles only once both tracks are really on the video.
# Titles Ahsan picked (Dec 16): search words first, mission name, part number matching the
# thumbnail's "#N" badge. Names stay in English (the game shows them in English).
MISSION_TITLE = {
    "en": {"named": "GTA 6 Walkthrough Part {n} - {name} (No Commentary){subs}",
           "plain": "GTA 6 Walkthrough Part {n} (No Commentary){subs}",
           "subs": " Arabic & Urdu Subs", "nosubs": ""},
    "ar": {"named": "تختيم قراند 6 مترجم #{n} | {name} | GTA 6 بدون تعليق",
           "plain": "تختيم قراند 6 مترجم #{n} | GTA 6 بدون تعليق",
           "subs": "", "nosubs": ""},
    "ur": {"named": "GTA 6 واک تھرو حصہ {n} - {name} (بغیر کمنٹری){subs}",
           "plain": "GTA 6 واک تھرو حصہ {n} (بغیر کمنٹری){subs}",
           "subs": "، اردو سب ٹائٹلز", "nosubs": ""},
}
WHAT = {
    "en": {"m": "Mission {m}", "p": "Part {n}"},
    "ar": {"m": "المهمة {m}", "p": "الجزء {n}"},
    "ur": {"m": "مشن {m}", "p": "حصہ {n}"},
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

# First line repeats the title words people search for (search results show it).
FIRST_LINE = {
    "en": "GTA 6 {what}{name} full walkthrough on PS5, no commentary.",
    "ar": "تختيم قراند 6 مترجم، {what}{name} كاملة على PS5 بدون تعليق.",
    "ur": "GTA 6 {what}{name} مکمل واک تھرو، PS5 پر بغیر کمنٹری۔",
}
CHAPTERS_HEAD = {"en": "Chapters:", "ar": "الأقسام:", "ur": "حصے:"}
SUBS_LINE = {
    "en": {"all": "Subtitles: English, Arabic, Urdu (tap CC).",
           "en": "Subtitles: English (tap CC; Settings, then Auto-translate for other languages)."},
    "ar": {"all": "الترجمة: العربية، الإنجليزية، الأردية (اضغط CC).",
           "en": "الترجمة: الإنجليزية (اضغط CC، والترجمة التلقائية من الإعدادات)."},
    "ur": {"all": "سب ٹائٹلز: اردو، انگریزی، عربی (CC دبائیں)۔",
           "en": "سب ٹائٹلز: انگریزی (CC دبائیں، ترتیبات میں آٹو ٹرانسلیٹ)۔"},
}
MISSION_BODY = {
    "en": ("{first}\n\n{summary}\n\n{chapters}{links}\n\n{subs}\n"
           "Unofficial fan channel, not affiliated with Rockstar Games.\n\n"
           "#GTA6 #GTA6Walkthrough #GTA6NoCommentary"),
    "ar": ("{first}\n\n{summary}\n\n{chapters}{links}\n\n{subs}\n"
           "قناة معجبين غير رسمية، وليست تابعة لشركة Rockstar Games.\n\n"
           "#قراند6 #GTA6 #تختيم_قراند6"),
    "ur": ("{first}\n\n{summary}\n\n{chapters}{links}\n\n{subs}\n"
           "یہ ایک غیر سرکاری فین چینل ہے، Rockstar Games سے اس کا کوئی تعلق نہیں۔\n\n"
           "#GTA6 #GTA6Urdu #GTA6Walkthrough"),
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
        "GTA 6 PS5", "GTA 6 full game", "GTA 6 missions", "قراند 6", "تختيم قراند 6",
        "جي تي اي 6", "GTA 6 مترجم", "GTA 6 Urdu", "GTA 6 Arabic"]


def _name_part(name, sep):
    return f"{sep} {name}" if name else ""


def label(lang, n, c=None, m=None):
    forms = LABEL[lang]
    if c and m:
        return forms["cm"].format(c=c, m=m)
    if m:
        return forms["m"].format(m=m)
    return forms["p"].format(n=n)


def _what(lang, n, m):
    return WHAT[lang]["m"].format(m=m) if m else WHAT[lang]["p"].format(n=n)


def mission_title(lang, n, c, m, name, subs=False):
    """n = episode number, m = mission number (or None), name = mission name (or "")."""
    t = MISSION_TITLE[lang]
    extra = t["subs"] if subs else t["nosubs"]
    what, num = _what(lang, n, m), m or n
    if name:
        title = t["named"].format(what=what, name=name, num=num, n=n, subs=extra)
        if len(title) > TITLE_LIMIT:
            room = len(name) - (len(title) - TITLE_LIMIT) - 1
            title = t["named"].format(what=what, num=num, n=n, subs=extra,
                                      name=name[: max(room, 4)].rstrip() + "…")
    else:
        title = t["plain"].format(what=what, num=num, n=n, subs=extra)
    return title[:TITLE_LIMIT]


def mission_description(lang, opener_index, n, c, m, name, links, summary=None,
                        chapters=None, subs=False):
    """summary: this mission's own 2 sentences (Claude writes them at review);
    chapters: [["0:00", "Intro"], ...] (YouTube needs 0:00 first and 3 or more)."""
    what = _what(lang, n, m)
    first = FIRST_LINE[lang].format(what=what, name=_name_part(name, ":"))
    if not summary:
        openers = OPENERS[lang]
        summary = openers[opener_index % len(openers)].format(label=label(lang, n, c, m))
    chap = ""
    if chapters and len(chapters) >= 3 and str(chapters[0][0]).strip() in ("0:00", "00:00"):
        chap = CHAPTERS_HEAD[lang] + "\n" + "\n".join(f"{t} {lab}" for t, lab in chapters) + "\n\n"
    names = LINK_LABELS[lang]
    lines = []
    if links.get("prev"):
        lines.append(f"▶ {names['prev']}: {links['prev']}")
    if links.get("full"):
        lines.append(f"▶ {names['full']}: {links['full']}")
    if links.get("chapter") and c:
        lines.append(f"▶ {names['chapter'].format(c=c)}: {links['chapter']}")
    body = MISSION_BODY[lang].format(first=first, summary=summary, chapters=chap,
                                     links="\n".join(lines),
                                     subs=SUBS_LINE[lang]["all" if subs else "en"])
    while "\n\n\n" in body:
        body = body.replace("\n\n\n", "\n\n")
    return body[:5000]


def short_title(lang, hook):
    return SHORT_TITLE[lang].format(hook=hook[lang])[:TITLE_LIMIT]


def short_description(lang, url, n, c, m, name):
    return SHORT_BODY[lang].format(url=url, label=label(lang, n, c, m), name=_name_part(name, ":"))


def clip_description(lang, playlist_url=None):
    line = CLIP_PLAYLIST_LINE[lang].format(url=playlist_url) if playlist_url else ""
    return CLIP_BODY[lang].format(playlist=line)


def playlist_title(kind, lang, c=None):
    return PLAYLISTS[kind][lang].format(c=c)
