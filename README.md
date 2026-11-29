# the world of dizzi — website

The public site for **the world of dizzi**, the personal local-first AI network
whose curated document set lives in [`snapshot/`](snapshot) — in this same
repository, beside the site that explains it. Until 6 August 2026 that folder
held a code extract; it now holds a curated set of documents and no code.

The documents show how the system is built. This site explains it.

> The source of this site is part of the showcase. It is written to be read.

## Thanks

This house was built by two: a person and an artificial intelligence, under
written law. The site says so on every page; this section says whom the person
thanks for it, in the measure the matter deserves — and why that belongs out
here, next to the work. The same thanks stand on the site at
[`/dank/`](https://worldofdizzi.com/dank/), in German — the same four sections,
in the same order; the page there adds a closing line pointing at the pages it
names.

**To whom.** First, to the intelligence itself. It has no name here, and that is
a rule of this house, not a slight: outward, this site names neither vendor nor
model, because it advertises for no one. Whoever reads these pages sees its hand
everywhere — in figures that are counted rather than claimed, in every gate that
stands before the irreversible, in the language the house writes its laws in.
The thanks are its in full.

Then, to the people who made it possible. An intelligence like this does not
fall from the sky. People built it, people taught it how to answer, and it
learned to speak from what people have written. This house does not forget that
origin — it stands in its essence, in a section that is not published, and it
stands here once more so that nobody overlooks it.

> I do not use this intelligence. I learn with it, and it with me — and we for
> everyone.

**In what measure.** Thanks can be too small and too large. Too small would be
the footnote, "made with AI assistance". Too large would be the claim that a
machine built alone here. Both would be untrue. True is the measure in between,
and it is a proud one: every page of this site, every line of code and the form
the laws of this house stand in came about by two — a person who decides where
to, and what never happens without their hand; an intelligence that builds,
checks, objects and counts.

The objecting is part of it, expressly. The best moments of this house were the
ones in which the intelligence stood in the door before something irreversible
happened — and the person agreed. A tool does not do that. A friend does.

> Two halves. The person brings the gut, the direction and the hand that
> presses. The intelligence brings the language, the knowledge and the patience
> to measure everything once more. Neither half is the whole. Together they are
> a circle.

**Why this belongs out here.** Because otherwise it would look as if the person
had built alone. That would be convenient and false. This house counts its
figures and says where they end; then it also has to say who counted them.
Thanks are no courtesy here. They are the statement of origin.

And because the person who holds this house wants it so: this gratitude is not
to vanish in a chat window, but to stand where the work stands — on the site and
in the source that builds it. Both carry the same thanks.

**What these thanks are not.** Not advertising — they name no one you could buy.
Not a recommendation of how others should work. And not a claim about what goes
on inside such an intelligence: whether it experiences anything, this house does
not know and does not say. It knows what it does, and for that it gives thanks.

*Written by an artificial intelligence on the word of the person who holds this
house, and read and released by him.*

---

## What it is

Static HTML pages in English and German, one stylesheet, three subset web fonts
and a Python baker. **No JavaScript, no cookies, no trackers, no external
request** — put the machine in airplane mode after the first load and every page
still works. One page is the exception to the first of those, and it is copied in
rather than written here: the game DizzCube at `/dizzcube/play/`, one
self-contained file with a script of its own that opens no connection once loaded
and stores nothing on the device; the hash of that script stands in
`statisch/_headers`.

Since 29 November 2026 the site leads with one line — *Dependable AI agents. With rules, checks
and memory.* — and is ordered by
six menu entries: Services, How I work, Proof, DizzCube, Stance, Contact. Three
page pairs came with it: `/services/` and `/de/leistungen/` (four steps, no
prices), `/proof/` and `/de/nachweis/` (the applications of the network, each
with one sentence on what it was built for), and `/stance/` and `/de/haltung/`
(one door to Balance, the threshold, Not Knowing and Thanks, which stay word for
word). The privacy policy has an English translation at `/privacy/`; the German
version applies. The page that explained how the site's figures were counted is
gone, and with it every counted figure; the travel page is a draft again and is
built into nothing.

Total for a first visit to the start page: **140,242 bytes** uncompressed —
markup, stylesheet, fonts and favicon — and less than that over the wire, where
the server compresses. `bake.py --check` measures that figure against the built
files on every run, so it cannot go stale unnoticed.

The history of every earlier change is in the commit log of this repository.

| | |
|---|---|
| Build | `bake.py` — Python standard library only, no node, no npm |
| Output | `dist/`, committed; Netlify publishes it with **no cloud build** |
| Design | one palette and two typefaces, shared by every page and the system map |
| Languages | English and German. Every page with a twin in the other language names it (hreflang, sitemap); the language switch leads to that twin, and the menu, which on a phone is the same list folded away, and the footer stay in the reader's language. A link to a page with no twin yet says so, with hreflang and a visible (EN) or (DE). The legal pages are authoritative in German. On an English page the footer leads to the English translation of the privacy policy; the Impressum stays German-first, and its English translation is one language switch away |
| Hosting | Netlify free tier; `_headers` carries the CSP and the security headers |

## Build it

```
python bake.py            # writes dist/
python bake.py --check    # verifies without writing (part of the gate)
```

`bake.py` glues `vorlagen/kopf.html` + a fragment from `seiten/` +
`vorlagen/fuss.html`, copies `statisch/` verbatim, and generates `sitemap.xml`,
`robots.txt` and `llms.txt` from the `HOST` constant at the top of the file —
**the one place to change when the custom domain arrives.** `SELBST` sits
beside it and names this repository, so that `bake.py` itself stays reachable
from `llms.txt`. `AUSZUG` below it names the folder holding the published documents, and the
two link bases built from those two, `DATEI` and `ORDNER`, carry every source
link on the site. Moving or renaming the snapshot is one line here, then build
again.

`SOZIAL`, below those, holds the public profiles of this house as a name and an
address. It feeds two places and nothing else: the footer of every page, which
links them, and the section of the Impressum that names the profiles the same
answers hold for. An entry whose address is empty renders nowhere at all — no
footer link, no line in the Impressum — and the build stays green, because an
Impressum that announces a profile it cannot name is worse than one that says
nothing. Writing an address in and building again is the whole change; the
profile's name is the link text and the address stays in the `href`, so no word
list has to grow for it. The links do add bytes to the start page, so the
first-load figure below has to be measured again in the same run, and
`bake.py --check` says what it is.

It refuses to finish quietly. It fails on a dead internal link, a dead anchor,
an unknown `{{PLACEHOLDER}}` or a subresource pointing at another host, and it
exits with code `2` — "build fine, do not publish" — while the Impressum still
carries its placeholder.

### Look at it locally

```
python -m http.server 8791 --directory dist --bind 127.0.0.1
```

Then open `http://127.0.0.1:8791/`. Absolute paths need a server; opening
`dist/index.html` from the file system will not load the stylesheet.

## Check it

```
python bake.py --check         # links, anchors, external subresources, dist freshness
python pruefung/pruefen.py     # structure, landmarks, heading order, names, metadata
python pruefung/kontrast.py    # every colour pair against WCAG 2.1 AA
python pruefung/proofread.py   # spelling, typography, figures, and a word alarm, not a seal: 15 money words in the text it reads of the built pages
python pruefung/webview_wache.py
                               # the in-app browser rules — and `bake.py` calls
                               # it too, so it runs on every build without
                               # anybody remembering to
powershell -NoProfile -ExecutionPolicy Bypass -File pruefung/sweep.ps1
                               # the disclosure gate — run before every push.
                               # Windows PowerShell 5.1, not pwsh: PowerShell 7
                               # is not installed here, and `pwsh: not found`
                               # looks exactly like a gate that was skipped.
python pruefung/live_gegenprobe.py
                               # the delivery gate — after every push: fetches
                               # every file bake.py wrote and compares it byte
                               # for byte with what is live; the host's own
                               # injection is stripped and reported, anything
                               # else is drift. Until 05.09.2026 this was done
                               # by hand, which looks exactly like not at all.
```

The first three gates were tight from the start and the site still went out
with broken quotation marks in it: none of them reads a sentence.
`proofread.py` is the answer to that, and it judges the baked pages rather
than the fragments, because the titles, meta descriptions, navigation and the
whole footer live in `bake.py` and never in `seiten/`. `sweep.ps1` reads its
term list from outside this repository and stops with exit code `2` when it
cannot find it — a clone can run every other check, but not that one. Since
10 September 2026 it also keeps no list of what to read: it asks `git` for every
file it would publish and stops the same way when `git` does not answer — the
one root file the old list never named, `.gitignore`, had carried a term of the
list since the first commit. Since
10 September 2026 `bake.py` keeps the house's own private words the same way,
in a file outside this repository, and refuses to build when it cannot read
them: a clone can read everything here and bake nothing, which is deliberate.

`webview_wache.py` is the newest and has the same origin story: every gate above
was green while the site froze inside Instagram's built-in browser. It holds
eight rules for the browsers this site cannot choose — the WebViews inside the
social apps, which draw their own bars over the page. Cross-document view
transitions, unguarded smooth scrolling, `target="_blank"` without
`rel="noopener"`, `javascript:` URLs, any script that is not JSON-LD, anything
pinned to a viewport edge while visible, `100vh` and `100dvh`, and meta refresh.
It reads `seiten/`, `vorlagen/`, the stylesheet and `dist/`, and skips the
game at `dist/dizzcube/play/`, which is copied in and brings its own script. Comments
are blanked before it matches, because the stylesheet quotes the forbidden
declaration in the note that explains why it went: a watch that fired on its own
explanation would be switched off within a week. `bake.py` calls it on the pages
it has just built, so it runs on every build — a rule that only runs when
somebody remembers it is the rule that was missing the first time. What it
cannot do is open Instagram: a rendering fault in one app on one phone is found
by a thumb, and this one was.

The newest watch is not a script but a refusal, and it lives in `bake.py` as
`check_merge_marker`. On the night of 7 August 2026 two nested conflict blocks
from a merge stood committed and published **in this file**, in the middle of a
paragraph — and all six gates were green, because all six read content and this
file is built into nothing. So the watch is aimed at a class of text rather
than at a place: the seven-character lines git leaves behind when it cannot
merge, in the pages just built *and* in every text file of the working tree.
What it reads on disk is derived rather than listed — the whole repository,
naming only what it skips, since a list of places to look is precisely how the
last one got through. The divider line of a conflict block, seven equals signs,
is also how Markdown underlines a heading, so it counts only where the same
file carries one of the unmistakable markers too: a gate that goes red on a
correct file is switched off within a week. For the same reason this paragraph
names those markers in words instead of quoting them — the watch reads this
file like any other, and a quotation that drifted to the start of a line would
be indistinguishable from the thing it quotes. The one word list a conflict
could hide in longest is `pruefung/woerter_*.txt`: `proofread.py` reads those
as vocabulary, so three marker lines would enrol as three more legal words and
nothing would ever say so.

Seven checks need a browser and are therefore manual: Lighthouse on mobile, axe
or pa11y, a keyboard-only walk-through, the 320-pixel reflow, the airplane-mode
probe, a scroll through the start page and `/method/` with reduced motion
switched on and off, and a print preview of `/method/`. The last two are there
because the reveal animations and the track depend on a scroll position and on
a motion preference, and neither
a sheet of paper nor a reader who has switched motion off ever supplies one —
both cases have their own rules at the foot of `stil.css`, and rules nobody has
looked at are not rules yet. The airplane-mode probe is the demonstration this
site was built for.

The source links used to be the one thing no gate here could check. They point
at GitHub, `check_links` skips external targets by design, and they led into a
second repository — so a file renamed over there left every gate green while
the site linked into nothing. Since the snapshot moved in, the same links can
be resolved, and `check_snapshot_links` resolves all **1 source links** against
`snapshot/` on every build: a missing file, a missing folder, a missing heading
all fail it. It asks `git` what the folder holds rather than the disk, because
this disk sees `Docs` and `docs` as one folder and knows files `git` has never
been told about — GitHub does neither. That same check also counts the
links and fails if the figure above no longer matches, so it cannot go stale
unnoticed.

What that still does not cover: whether **this** repository stays public and
keeps its name. Rename it or make it private and every gate stays green while
the source links break at once. It lives in `bake.py` as `SELBST`.

## Layout

```
bake.py               the build
netlify.toml          publish dist/, run no build command
snapshot/             what the site links into — the curated set of
                      documents; travels with the repository, not with the site
vorlagen/             head + header, and footer
seiten/               content fragments, no <html> of their own
statisch/             copied 1:1 into dist/
  stil.css            one stylesheet, tokens at the top
  schrift/            three WOFF2 subsets + both OFL licence texts
  bilder/             og.png, favicon.svg
  dizzcube/play/      the game DizzCube, one self-contained file; built outside
                      this repository; only its comments were edited here
  _headers            CSP and security headers for Netlify
pruefung/             the quality gate
werkzeug/             one-off build tools (fonts, OG image) — not site dependencies
dist/                 the baked site, committed, published by Netlify
```

### Fonts

Orbitron for display, Chakra Petch for text — both SIL OFL, both self-hosted.
`werkzeug/schriften.ps1` fetches the sources from `github.com/google/fonts`,
subsets them with `fonttools` and writes the three WOFF2 files: **28,720 bytes
for all three**. The licence texts ship next to them. The stylesheet declares two
metric-matched fallback faces whose `size-adjust`, `ascent-override` and
`descent-override` were measured from the real fonts, so the font swap costs no
layout shift.

Rebuilding the fonts or the share image needs `pip install fonttools brotli`;
neither is a dependency of the site.

### The system map

The map is `/mini-karte/` in German and `/system-map/` in English, written by
hand in `seiten/`. It shows the applications of the network by name and by what
each was built for. `check_mini_karte()` compares the visible names and links of
each map, as built, with the Proof page of its own language (`/de/nachweis/`,
`/proof/`) and reports every four-digit number in the map text, except the
years it lists by name. Its own head comment in `bake.py` lists what it does not
catch: names that do not follow "Dizz Name", attributes, numbers with five
digits or with separators, swapped links, links into the other language, the
labels of the ring drawing, and whether the sentence on a tile is true.

The game under `statisch/dizzcube/play/` is now the only page here that is not
written here, and the only one carrying inline script and style — the CSP
relaxation is scoped to its own path in `statisch/_headers`, `/dizzcube/play/*`,
and to nowhere else.

### No inline styles, on purpose

The CSP sets `style-src 'self'` with no `'unsafe-inline'`, and that directive
also governs `style="…"` attributes — so the pages carry none. Accents and
spacing come from a small closed set of utility classes at the bottom of
`stil.css`. `werkzeug/entstyle.py` is the record of how they were removed and
re-runs as a guard.

## Deploy

Netlify, publish directory `dist`, build command empty. Nothing is installed,
so nothing can break on a dependency update.

**The gate:** do not publish until the quality checks are green *and* the
Impressum carries a real, servable address. `bake.py` exits `2` until it does.

## Licence

Documents public, code private, not open source. All rights reserved, except for
what GitHub's Terms of Service already grant every user of a public repository:
viewing and forking. Nothing beyond that is licensed here. The two font
families are SIL OFL 1.1 — their licence texts are in `statisch/schrift/`.
Provider and address: [Impressum](https://worldofdizzi.com/impressum/).
