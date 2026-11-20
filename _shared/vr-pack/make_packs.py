# Take-into-VR card lists for M/J World History Spring (weeks 19-36), pulled by script from the LIVE lesson pages.
#
#   python -I -X utf8 make_packs.py [<clone of 06MJWorldHistory-Spring>]
#
# Writes <clone>/week-NN/take-into-vr/packs.json for every week (one bundle per week folder, because the
# Course Optimizer looks for take-into-vr/index.json beside each lesson page). Every word is read off the page.
#   pictures : every <figure class="pfig"> (maps and artworks) and every spotlight photo, with the page's own
#              title, caption and credit. Never the cover, header art or Mr. Peregrin.
#   signs    : the groups, choices, parts or words an activity names
#   moments  : the statements a student sorts, judges or orders, in the page's order
# Typed activities (reveal) and step-through diagrams get no cards.
import html, json, pathlib, re, sys

REPO = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\JessicaDrexel\vr_pack_work\mjwh-spring")
CAP = 18
GRAPHIC = re.compile(r"\b(corpse|blood\w*|gore|slaughter\w*|butcher\w*|behead\w*|rape\w*|crucif\w*|massacre\w*|suicide|stabb\w*)\b", re.I)
PRIORITY = ["ow-sort", "ow-select", "ow-scale", "ow-order", "ow-hot", "ow-decide", "ow-reflect", "ow-flip-w"]
report = dict(dropped=[], skipped=[], lessons=[])


def norm(s):
    s = html.unescape(s)
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("\\'", "'")
    return re.sub(r"\s+", " ", s).strip()


def txt(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def short(s):
    w = re.sub(r"[^A-Za-z ]", "", s).split()
    return " ".join(w[:4])


def sentence_cut(s, limit):
    """Whole caption if it fits, else its first sentence(s) that fit; '' if not even one does."""
    if len(s) <= limit:
        return s
    out = ""
    for m in re.finditer(r".+?[.!?](?=\s|$)", s):
        if len(out) + len(m.group(0)) > limit:
            break
        out += m.group(0)
    return out.strip()


def lesson_row(week, n, path):
    raw = path.read_text(encoding="utf-8")
    page_text = norm(re.sub(r"<[^>]+>", " ", raw)) + " " + norm(raw)
    has = lambda s: bool(s) and norm(s) in page_text  # noqa: E731
    title = html.unescape(re.search(r"<title>(.*?)</title>", raw, re.S).group(1)).split(" · ")[0].strip()
    where = f"week-{week}/{path.name}"

    def keep(kind, s, lo, hi):
        if not (lo <= len(s) <= hi):
            report["dropped"].append(f"{where}: {kind} length {len(s)}: {s[:70]!r}"); return False
        if not has(s):
            report["dropped"].append(f"{where}: {kind} not verbatim (inline markup): {s[:70]!r}"); return False
        if GRAPHIC.search(s):
            report["dropped"].append(f"{where}: {kind} graphic word: {s[:70]!r}"); return False
        return True

    # ---- pictures
    pics, seen = [], set()
    for m in re.finditer(r'<figure class="pfig"[^>]*>(.*?)</figure>', raw, re.S):
        fig = m.group(1)
        im = re.search(r'<img\b[^>]*src="img/([^"]+)"', fig)
        cap = re.search(r"<figcaption>(.*?)</figcaption>", fig, re.S)
        if not im or not cap or im.group(1) in seen:
            continue
        b = re.search(r"<b>(.*?)</b>", cap.group(1), re.S)
        if not b:
            report["skipped"].append(f"{where}: figure {im.group(1)} has no bold title"); continue
        label = txt(b.group(1)).rstrip(".").strip()
        cr = re.search(r'<span class="cr">(.*?)</span>', cap.group(1), re.S)
        rest = cap.group(1)[b.end():]
        if cr:
            rest = rest.replace(cr.group(0), "")
        card = dict(type="picture", img=im.group(1), label=label)
        if not has(label) or len(label) > 60:
            report["skipped"].append(f"{where}: figure {im.group(1)} title unusable: {label!r}"); continue
        if "<" not in rest.strip() or has(txt(rest)):
            c = sentence_cut(txt(rest), 230)
            if c and has(c):
                card["caption"] = c
        if cr and has(txt(cr.group(1))) and len(txt(cr.group(1))) <= 320:
            card["credit"] = txt(cr.group(1))
        seen.add(im.group(1)); pics.append(card)
    for m in re.finditer(r'<div class="card gold spot"[^>]*>\s*<div class="label">([^<]*)</div>\s*<img\b[^>]*src="img/([^"]+)"[^>]*>\s*(?:<div class="cr">(.*?)</div>)?', raw, re.S):
        lab = txt(m.group(1)).split("·")[-1].strip()
        if m.group(2) in seen or not has(lab):
            continue
        card = dict(type="picture", img=m.group(2), label=lab)
        if m.group(3) and has(txt(m.group(3))):
            card["credit"] = txt(m.group(3))
        seen.add(m.group(2)); pics.append(card)

    def as_set(items):
        """A set of labels is all signs (every one short) or all numbered cards; never a part of the set."""
        if items and all(len(o) <= 34 for o in items):
            got = [dict(type="sign", label=o) for o in items if keep("sign", o, 2, 34)]
        else:
            got = [dict(type="moment", text=o, short=short(o)) for o in items if keep("moment", o, 3, 190)]
        return got if len(got) == len(items) else []

    # ---- activities
    acts = []
    for m in re.finditer(r'class="optima-widget (ow-[\w-]+)"', raw):
        kind = m.group(1)
        end = raw.find('<template class="tg"', m.end())
        blk = raw[m.end(): end if end > 0 else m.end() + 20000]
        k = re.search(r'<div class="widget-kicker">(.*?)</div>', blk, re.S)
        if not k:
            continue
        name = txt(k.group(1))
        name = re.sub(r"^[^A-Za-z0-9]+", "", name)
        name = re.sub(r"^TRY IT:\s*", "", name).strip()
        cards = []
        chips = [txt(x) for x in re.findall(r'<button class="ow-chip"[^>]*>(.*?)</button>', blk, re.S)]
        prompts = [txt(x) for x in re.findall(r'<div class="widget-row-prompt">(.*?)</div>', blk, re.S)]
        opts = []
        for x in re.findall(r"<button data-(?:choice|response|result)=\"[^\"]*\">(.*?)</button>", blk, re.S):
            if txt(x) not in opts:
                opts.append(txt(x))
        if kind == "ow-sort":
            bins = [txt(x) for x in re.findall(r'<button class="ow-bin-btn">(.*?)</button>', blk, re.S)]
            if any(len(b) > 34 for b in bins):
                # long group names read better as wide cards than as cut-off signs: skip the widget's signs
                report["skipped"].append(f"{where}: {name}: a group name is over 34 characters, activity left out")
                continue
            cards += [dict(type="sign", label=b) for b in bins if keep("sign", b, 2, 34)]
            cards += [dict(type="moment", text=c, short=short(c)) for c in chips if keep("moment", c, 3, 190)]
        elif kind in ("ow-select", "ow-scale"):
            # cards only where every row is judged against the same few choices; a row-by-row quiz gets none
            rows = re.findall(r'<div class="widget-options">(.*?)</div>', blk, re.S)
            sets = {frozenset(txt(x) for x in re.findall(r"<button[^>]*>(.*?)</button>", r, re.S)) for r in rows}
            if len(sets) != 1 or len(opts) > 4:
                report["skipped"].append(f"{where}: {name}: each row has its own choices (a quiz), activity left out"); continue
            if any(len(o) > 34 for o in opts):
                report["skipped"].append(f"{where}: {name}: a choice is over 34 characters, activity left out"); continue
            cards += [dict(type="sign", label=o) for o in opts if keep("sign", o, 2, 34)]
            cards += [dict(type="moment", text=c, short=short(c)) for c in prompts if keep("moment", c, 3, 190)]
        elif kind == "ow-order":
            cards += [dict(type="moment", text=c, short=short(c)) for c in chips if keep("moment", c, 3, 190)]
        elif kind == "ow-hot":
            parts = [txt(x) for x in re.findall(r'<button class="ow-part"[^>]*>(.*?)</button>', blk, re.S)]
            cards += as_set(parts)
        elif kind == "ow-flip-w":
            fronts = [txt(x) for x in re.findall(r'<div class="ow-flip-front">(.*?)</div>', blk, re.S)]
            cards += as_set(fronts)
        elif kind in ("ow-decide", "ow-reflect"):
            cards += as_set(opts)
        else:
            continue
        # a card set needs enough to do something with
        if len(cards) < 2 or not has(name):
            continue
        for c in cards:
            if c["type"] == "moment" and not c["short"]:
                c["short"] = "card"
        acts.append(dict(kind=kind, name=name, cards=cards))

    # ---- choose: pictures first, then whole activities by priority while the lesson stays within the cap
    chosen, total, names = [], len(pics), set()
    for kind in PRIORITY:
        for a in acts:
            if a["kind"] != kind or a["name"].lower() in names:
                continue
            if total + len(a["cards"]) > CAP:
                report["skipped"].append(f"{where}: {a['name']} ({len(a['cards'])} cards) over the {CAP}-card cap"); continue
            names.add(a["name"].lower()); chosen.append(a); total += len(a["cards"])
    order = {id(a): i for i, a in enumerate(acts)}
    chosen.sort(key=lambda a: order[id(a)])           # back to the page's order
    activities = []
    if pics:
        activities.append(dict(name="Maps and Pictures", verify=[title], cards=pics))
    activities += [dict(name=a["name"], cards=a["cards"]) for a in chosen]
    report["lessons"].append(f"{where}: {total} cards ({len(pics)} pictures, {len(chosen)} of {len(acts)} activities)")
    return dict(page=path.name, title=title, week=week, lesson=n, activities=activities)


grand = 0
for wk in range(19, 37):
    d = REPO / f"week-{wk}"
    rows = [lesson_row(wk, n, d / f"lesson-{n}.html") for n in (1, 2)]
    spec = dict(module="World History Spring",
                note="Signs (the groups, choices, parts and words an activity names), numbered moments (the statements "
                     "students sort, judge or put in order) and the maps and pictures the lesson shows, with the page's "
                     "own captions and credits. Cover art and Mr. Peregrin are left out. Built by make_packs.py from the "
                     "live lesson pages; run it again after any lesson change.",
                look=dict(accent="#C7922C", paper="#FFFCF6", ink="#1F1A15", muted="#5B5148",
                          font="Marcellus, Georgia, 'Times New Roman', serif"),
                lessons=rows)
    out = d / "take-into-vr"
    out.mkdir(exist_ok=True)
    (out / "packs.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    grand += sum(len(a["cards"]) for r in rows for a in r["activities"])
pathlib.Path(__file__).with_name("make_packs_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
print("\n".join(report["lessons"]))
print("cards planned:", grand, "| dropped items:", len(report["dropped"]), "| skipped:", len(report["skipped"]))
