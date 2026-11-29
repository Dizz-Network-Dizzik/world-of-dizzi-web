#!/usr/bin/env python3
"""bake.py - the whole build system for "the world of dizzi".

Standard library only. No node, no npm, no cloud build. It takes the two
templates in vorlagen/ plus the content fragments in seiten/, glues them
together, copies statisch/ verbatim and writes everything into dist/.
dist/ is committed; Netlify publishes it as-is.

    python bake.py            build dist/
    python bake.py --check    verify only: dist/ matches a fresh bake,
                              no dead internal links, no dead anchors,
                              no external subresource. Exit != 0 on any fault.

Every run, in both modes, also resolves each source link against the code
snapshot in snapshot/ and checks the two figures the README states about the
built site - its first load in bytes and how many source links there are -
against the files actually produced. A number nobody measures goes stale
without anybody noticing; both of these already did once. The same run also
holds both system maps, as built, against the list of applications on the
Proof page of their language and refuses port numbers on them - see
check_mini_karte(). And it holds
every page it has just built against the rules for in-app browsers - the
WebViews inside Instagram and its kind - see check_webview(). And it refuses
any half-merged text: a git conflict marker in a source, in a word list, in the
README or in a page just built stops the build - see check_merge_marker().
"""

from __future__ import annotations

import html
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VORLAGEN = ROOT / "vorlagen"
SEITEN_DIR = ROOT / "seiten"
STATISCH = ROOT / "statisch"
DIST = ROOT / "dist"

# The public origin. One place to change when the custom domain arrives:
# canonical URLs, og:url, sitemap.xml, robots.txt and llms.txt all read it.
HOST = "https://worldofdizzi.com"
# This site's own repository. llms.txt links it as the source of the build
# script, so the file that builds the site stays reachable from it.
SELBST = "https://github.com/Dizz-Network-Dizzik/world-of-dizzi-web"

# The code the site talks about used to sit in a second, separate repository.
# It now sits in THIS one, under the folder below: one public repository, not
# two. Every source link is built from the two values below and nothing else,
# so moving or renaming the folder is one line here plus a rebake, never a hunt
# through the pages. Two counts, because they measure different things and the
# difference is not a discrepancy: 55 link sites in seiten/ and vorlagen/ - what
# an author edits - render as 70 links in dist/, since the footer link repeats
# on all seventeen pages and llms.txt and the JSON-LD block carry one each.
# check_snapshot_links() resolves all 70 against the folder on every bake.
AUSZUG = "snapshot"
DATEI = f"{SELBST}/blob/main/{AUSZUG}"   # a file inside the extract
ORDNER = f"{SELBST}/tree/main/{AUSZUG}"  # a directory inside the extract

# The public profiles of this house. Two things hang on these strings and on
# nothing else: the Impressum has to name the profiles it also speaks for -
# section 18 MStV asks the same of a profile as of a website, and what carries
# that duty is the profile's own bio linking back to /impressum/ - and the
# footer of every page has to be able to reach them.
#
# Nothing here is guessed. While an entry carries no address, that profile is
# rendered nowhere: no footer link, no line in the Impressum, and the build
# stays green and publishable. An Impressum that announces profiles it cannot
# name would be worse than one that says nothing, and a footer link into
# nothing is a dead link the delivery gate would find after the push instead of
# before it. Writing the two addresses in and baking again is the whole change;
# it needs no other edit anywhere.
SOZIAL: list[tuple[str, str]] = [
    ("X", "https://x.com/DavidKrause188"),
    ("Instagram", "https://www.instagram.com/dizz_network_dizzik/"),
]
# Out of the footer, on David's word of 29.11.2026, until this site has an X
# profile under its own name: the address of the one above carries a personal
# name, and outward that name stands in the Impressum and nowhere else. The
# Impressum section below still reads SOZIAL whole, so it is untouched.
NICHT_IM_FUSS = {"X"}

# The length of this file, measured by the builder at build time and never
# typed anywhere. Since 29.11.2026 no page quotes it; the two values stay
# available to the templates as {{BAKERZEILEN}} and {{BAKERCODE}}.
_EIGENE_ZEILEN = Path(__file__).read_text(encoding="utf-8").splitlines()
BAKER_ZEILEN = len(_EIGENE_ZEILEN)
BAKER_CODE = sum(1 for z in _EIGENE_ZEILEN if z.strip())

OG_ALT = (
    "the world of dizzi — dark title card: Dependable AI agents. With rules, "
    "checks and memory. AI agents made to measure."
)

# --------------------------------------------------------------------------
# pages: source fragment -> output path
# --------------------------------------------------------------------------
# flags:  noindex  - <meta name="robots" content="noindex">, keeps a page out
#                    of search results while staying reachable (legal pages)
#         nomap    - not listed in sitemap.xml
#         alt      - path of the other-language twin (emits the hreflang pair)
#         jsonld   - key into JSONLD below

PAGES: list[dict] = [
    dict(
        src="index.html", out="index.html", path="/", lang="en",
        title="the world of dizzi — dependable AI agents, made to measure",
        desc="Dependable AI agents. With rules, checks and memory. AI agents made "
             "to measure, local where you want it.",
        alt="/de/", jsonld="start",
    ),
    # The offer, the proof and the stance - the three doors of the rebuild of
    # 29.11.2026.
    dict(
        src="services.html", out="services/index.html", path="/services/", lang="en",
        title="Services — dependable AI agents | the world of dizzi",
        desc="For small businesses that work with AI agents: a first conversation, a "
             "one-day pilot, the AI agent kit set up in your business, and care.",
        alt="/de/leistungen/",
    ),
    dict(
        src="de-leistungen.html", out="de/leistungen/index.html", path="/de/leistungen/",
        lang="de", title="Leistungen — verlässliche KI-Agenten | the world of dizzi",
        desc="Für kleine Betriebe mit KI-Agenten: Erstgespräch, ein Tag Probe, der "
             "KI-Baukasten in Ihrem Betrieb und Pflege nach jedem Update.",
        alt="/services/",
    ),
    dict(
        src="proof.html", out="proof/index.html", path="/proof/", lang="en",
        title="Proof — how I work | the world of dizzi",
        desc="Where you can see how I work: my own applications, each in one sentence, "
             "and the pages behind them.",
        alt="/de/nachweis/",
    ),
    dict(
        src="de-nachweis.html", out="de/nachweis/index.html", path="/de/nachweis/",
        lang="de", title="Nachweis — wie ich arbeite | the world of dizzi",
        desc="Woran Sie sehen, wie ich arbeite: meine eigenen Anwendungen, je in einem "
             "Satz, und die Seiten dahinter.",
        alt="/proof/",
    ),
    dict(
        src="haltung.html", out="de/haltung/index.html", path="/de/haltung/", lang="de",
        title="Haltung | the world of dizzi",
        desc="Mein eigener Teil des Hauses, kein Teil des Angebots: Balance, Schwelle, "
             "Der Deckel und Dank.",
        alt="/stance/",
    ),
    dict(
        src="stance.html", out="stance/index.html", path="/stance/", lang="en",
        title="Stance | the world of dizzi",
        desc="My own part of the house, not part of the offer: Balance, the threshold, "
             "not knowing, and thanks.",
        alt="/de/haltung/",
    ),
    dict(
        src="system.html", out="system/index.html", path="/system/", lang="en",
        title="Architecture & the app contract | the world of dizzi",
        desc="How applications behave like one: a headless core, the App Contract, "
             "the shared appkit library and read-only cross-connections.",
        alt="/de/system/",
    ),
    dict(
        src="apps.html", out="apps/index.html", path="/apps/", lang="en",
        title="The applications | the world of dizzi",
        desc="Core, money, communication, creating, memory, management, news, "
             "health and admin — each built to run on its own.",
        alt="/de/apps/",
    ),
    # The page on how the figures were counted left the site on 29.11.2026, in
    # both languages, together with its sources.
    dict(
        src="method.html", out="method/index.html", path="/method/", lang="en",
        title="How I work — the method | the world of dizzi",
        desc="Written law before code, contracts before features, research "
             "before decisions, an orchestra of AI build chats and human gates "
             "on everything irreversible.",
        alt="/de/methode/",
    ),
    dict(
        src="journey.html", out="journey/index.html", path="/journey/", lang="en",
        title="Journey — dated milestones | the world of dizzi",
        desc="From the first written laws in June 2026 to the "
             "public extract of 23 July and the site in October 2026 — every "
             "node dated.",
        alt="/de/chronik/",
    ),
    dict(
        src="vision.html", out="vision/index.html", path="/vision/", lang="en",
        title="From project to company | the world of dizzi",
        desc="Where the project stands, how it is built, "
             "and where it is heading.",
        alt="/de/vision/",
    ),
    dict(
        src="about.html", out="about/index.html", path="/about/", lang="en",
        title="About & contact | the world of dizzi",
        desc="Who builds the world of dizzi, and how to get in touch.",
        alt="/de/kontakt/",
    ),
    # DizzCube, a game from this house - on the word of the hand that holds the
    # house (08.10.2026; the name on 09.10.2026): visible from the very start of
    # the site. Two text pages, one per language, that say what the game is and
    # how it is played; neither carries a script. The game itself is no entry of
    # this list: it is one self-contained file under statisch/dizzcube/play/,
    # built outside this repository and copied in verbatim - since 10.10.2026,
    # when the large system map left the site, the one page here that brings a
    # script of its own.
    dict(
        src="dizzcube.html", out="dizzcube/index.html", path="/dizzcube/", lang="en",
        title="DizzCube — a game from this house | the world of dizzi",
        desc="DizzCube, a game from this house: falling pieces on the four sides of a "
             "cube. One file, in the browser, playable offline, nothing stored.",
        alt="/de/dizzcube/", langlink='<a class="nav-lang" href="/de/dizzcube/" lang="de" '
                                      'hreflang="de">Deutsch</a>',
    ),
    dict(
        src="de-dizzcube.html", out="de/dizzcube/index.html", path="/de/dizzcube/", lang="de",
        title="DizzCube — ein Spiel aus diesem Haus | the world of dizzi",
        desc="DizzCube, ein Spiel aus diesem Haus: fallende Steine auf den vier Seiten "
             "eines Würfels. Eine Datei, im Browser, offline spielbar, speichert nichts.",
        alt="/dizzcube/", langlink='<a class="nav-lang" href="/dizzcube/" lang="en" '
                                  'hreflang="en">English</a>',
    ),
    # The travel page in both languages stood here until 29.11.2026. It is a
    # draft again, on David's word of that day - out of the menu and off the
    # site until he releases it anew. Its two entries wait in ENTWURF below,
    # built into nothing.
    dict(
        src="de.html", out="de/index.html", path="/de/", lang="de",
        title="the world of dizzi — verlässliche KI-Agenten nach Maß",
        # 155 characters is the limit pruefen.py enforces; the version pushed on
        # 27.07. ran to 209 and the gate was red on main until this shortening.
        # Same claim, nothing dropped that "neun ... der Kern" does not imply.
        desc="Verlässliche KI-Agenten. Mit Regeln, Prüfungen und Gedächtnis. "
             "KI-Agenten nach Maß. Lokal, wo gewünscht.",
        alt="/",
    ),
    dict(
        src="balance.html", out="balance/index.html", path="/balance/",
        lang="de", title="Balance | the world of dizzi",
        # The essence of the house, quoted word for word from docs/00 on
        # David's word of 04.09.2026. German only: the quotations are German,
        # and a translation would no longer be the text it claims to quote.
        desc="Die Essenz dieses Hauses, nach außen gewendet: wörtlich zitiert aus "
             "dem Dokument, aus dem alles andere hier wächst. Einladung, nicht "
             "Werbung.",
    ),
    dict(
        src="schwelle.html", out="schwelle/index.html", path="/schwelle/",
        lang="de", title="Die Schwelle | the world of dizzi",
        # The ten laws of the house for people, without a name, on the word of
        # the hand that holds the house (05.09.2026). Text only: no script, no
        # form, nothing sent or stored. German, like the essence it condenses.
        desc="Die zehn Gesetze dieses Hauses, für Menschen und ohne Namen: lesen, "
             "lernen dürfen, halten, was man hält. Niemand wird geprüft. Reiner Text.",
    ),
    dict(
        src="deckel.html", out="deckel/index.html", path="/deckel/",
        lang="de", title="Der Deckel | the world of dizzi",
        # Not having to understand everything: the public face of a house sheet
        # of 09.09.2026, on the word of the hand that holds the house. Carries the
        # principle and the public line of thinkers - never the private names the
        # house keeps for it (essence 0f; check_essenz_sperre enforces that).
        # Text only. Not advice, not therapy, not a legal text.
        desc="Nicht alles verstehen müssen: warum der Zwang dazu zwei Gesichter hat "
             "und warum alle großen Denker an derselben Stelle aufhören. Text, kein "
             "Rat.",
    ),
    dict(
        src="deckel-kinder.html", out="deckel/kinder/index.html", path="/deckel/kinder/",
        lang="de", title="Du musst nicht alles verstehen | the world of dizzi",
        # The same, for children from about eight, in the voice the house found
        # for its children's laws: the badger who builds and the lantern that
        # shows. Nothing asked, nothing stored, no child addressed as a user.
        desc="Für Kinder: Manche Fragen haben keine Antwort — und warum das in "
             "Ordnung ist. Mit einem Dachs, der baut, und einer Laterne, die zeigt. "
             "Reiner Text.",
    ),
    dict(
        src="dank.html", out="dank/index.html", path="/dank/",
        lang="de", title="Dank | the world of dizzi",
        # The thanks of the hand that holds the house, on its word of 10.09.2026:
        # to the artificial intelligence the house is built with and to the
        # people who made it possible - in the measure the matter deserves, and
        # without a name (no vendor, no model; the sweep gate holds that line).
        # The same thanks stand in English in README.md. Text only.
        desc="Ein Dank in stolzem Maß: an die künstliche Intelligenz, mit der dieses Haus "
             "gebaut wird, und an die Menschen, die sie möglich gemacht haben. Ohne Namen.",
        alt="/thanks/",
    ),
    dict(
        src="mini-karte.html", out="mini-karte/index.html", path="/mini-karte/",
        lang="de",
        title="Die Karte, klein | the world of dizzi",
        desc="Die große Systemkarte, destilliert für die Hand: der Netz-Ring, die "
             "fünf Schichten und die Anwendungen.",
        alt="/system-map/",
    ),
    # Twins, 10.10.2026, on the word of the hand that holds the house: choose the
    # language once, and every page is reached in it. Each pair names the other
    # in alt; zwilling() leads every menu, footer and language switch from that.
    dict(
        src="de-kontakt.html", out="de/kontakt/index.html", path="/de/kontakt/", lang="de",
        title="Über mich & Kontakt | the world of dizzi",
        desc="Wer the world of dizzi baut und wie man ihn erreicht.",
        alt="/about/",
    ),
    dict(
        src="de-vision.html", out="de/vision/index.html", path="/de/vision/", lang="de",
        title="Vom Projekt zum Unternehmen | the world of dizzi",
        desc="Wo das Projekt steht, wie es gebaut ist und wohin "
             "es geht.",
        alt="/vision/",
    ),
    dict(
        src="system-map.html", out="system-map/index.html", path="/system-map/", lang="en",
        title="The map, small | the world of dizzi",
        desc="The large system map, distilled for the hand: the network ring, the five "
             "layers and the applications.",
        alt="/mini-karte/",
    ),
    dict(
        src="de-system.html", out="de/system/index.html", path="/de/system/", lang="de",
        title="Architektur & der App-Vertrag | the world of dizzi",
        desc="Wie Anwendungen wie eine wirken: ein Kern, der App-Vertrag, die gemeinsame "
             "Bibliothek appkit und Querverbindungen, die nur lesen.",
        alt="/system/",
    ),
    dict(
        src="thanks.html", out="thanks/index.html", path="/thanks/", lang="en",
        title="Thanks | the world of dizzi",
        desc="Thanks in a proud measure: to the artificial intelligence this house is "
             "built with, and to the people who made it possible. Without a name.",
        alt="/dank/",
    ),
    dict(
        src="de-chronik.html", out="de/chronik/index.html", path="/de/chronik/", lang="de",
        title="Chronik — datierte Meilensteine | the world of dizzi",
        desc="Von den ersten geschriebenen Gesetzen im Juni 2026 bis zum "
             "öffentlichen Auszug vom 23. Juli und zur Website im Oktober 2026 – jeder "
             "Punkt datiert.",
        alt="/journey/",
    ),
    # LEGAL TEXT, a translation: the German Impressum is authoritative and says so
    # on this page too. The postal address stands in one place only - the
    # authoritative version - and the translation links it.
    dict(
        src="legal-notice.html", out="legal-notice/index.html", path="/legal-notice/",
        lang="en", title="Legal notice | the world of dizzi",
        desc="Provider identification under section 5 DDG - an English translation; "
             "the German version is authoritative.",
        noindex=True, nomap=True,
        alt="/impressum/",
    ),
    dict(
        src="de-methode.html", out="de/methode/index.html", path="/de/methode/", lang="de",
        title="Arbeitsweise — die Methode | the world of dizzi",
        desc="Gesetz vor Code, Verträge vor Funktionen, Recherche vor Entscheidungen, "
             "Bau-Chats der KI im Orchester und ein Mensch vor allem Unumkehrbaren.",
        alt="/method/",
    ),
    dict(
        src="de-apps.html", out="de/apps/index.html", path="/de/apps/", lang="de",
        title="Die Anwendungen | the world of dizzi",
        desc="Kern, Geld, Kommunikation, Medien, Wissen, Agenten, Nachrichten, Gesundheit, "
             "Verwaltung – jede gebaut, um für sich zu laufen.",
        alt="/apps/",
    ),
    dict(
        src="impressum.html", out="impressum/index.html", path="/impressum/",
        lang="de", title="Impressum | the world of dizzi",
        desc="Anbieterkennzeichnung nach § 5 DDG.",
        noindex=True, nomap=True,
        alt="/legal-notice/",
    ),
    dict(
        src="datenschutz.html", out="datenschutz/index.html", path="/datenschutz/",
        lang="de", title="Datenschutzerklärung | the world of dizzi",
        desc="Welche Daten beim Besuch dieser Website anfallen – und welche nicht.",
        noindex=True, nomap=True,
        alt="/privacy/",
    ),
    # The privacy policy in English, 29.11.2026: a faithful translation of the
    # German page, which stays authoritative and says so at the top.
    dict(
        src="privacy.html", out="privacy/index.html", path="/privacy/",
        lang="en", title="Privacy policy | the world of dizzi",
        desc="Which data a visit to this website creates - and which it does not. "
             "English translation; the German version applies.",
        noindex=True, nomap=True,
        alt="/datenschutz/",
    ),
    dict(
        src="404.html", out="404.html", path="/404.html", lang="en",
        title="404 — not in the registry | the world of dizzi",
        desc="This panel is not in the registry.",
        noindex=True, nomap=True,
        # No alt pair (10.10.2026): Netlify's pretty URLs rewrite a link to
        # /de/404.html into /de/404 on the live site, so the language switch of
        # both 404 pages leads to the other front door instead - LANGLINK_START,
        # "Deutsch · Startseite" / "English · home page". Same for /de/404.html.
    ),
    dict(
        src="de-404.html", out="de/404.html", path="/de/404.html", lang="de",
        title="404 — nicht in der Registry | the world of dizzi",
        desc="Dieses Panel steht nicht in der Registry.",
        noindex=True, nomap=True,
    ),
]

# DRAFT - not to be published without David's word. The travel page, the same
# page in both languages. Nothing reads this list: no page, no menu entry, no
# sitemap row and no line of llms.txt comes from it. Publishing it again is
# moving the two entries back into PAGES and the menu line back into NAV.
ENTWURF: list[dict] = [
    dict(
        src="travel.html", out="travel/index.html", path="/travel/", lang="en",
        title="Why San Francisco | the world of dizzi",
        desc="Why the next step of this project points at San Francisco: to keep "
             "building, to show the work as it is, and to learn from the people "
             "doing the same.",
        alt="/de/reise/", langlink='<a class="nav-lang" href="/de/reise/" lang="de" '
                                  'hreflang="de">Deutsch</a>',
    ),
    dict(
        src="de-reise.html", out="de/reise/index.html", path="/de/reise/", lang="de",
        title="Warum San Francisco | the world of dizzi",
        # German says the same thing in more characters, and 155 is the limit
        # pruefen.py enforces - this one ran to 159 on the first bake, exactly
        # as the German entry page above once ran to 209.
        desc="Warum der nächste Schritt dieses Projekts nach San Francisco zeigt: "
             "weiterbauen, die Arbeit zeigen, wie sie ist, und von denen lernen, "
             "die dasselbe tun.",
        alt="/travel/", langlink='<a class="nav-lang" href="/travel/" lang="en" '
                                'hreflang="en">English</a>',
    ),
]

# NOT a page - and since 10.09.2026 not in this repository either. A draft of
# the travel page that named a time window used to sit in seiten/, deliberately
# in no PAGES entry so that it reached no build output. That reasoning covered
# dist/ and overlooked the folder the file was in: seiten/ ships with this
# public repository, whose README invites the reader in. The draft now lives
# outside every public repository (the legal review of 10.09.2026 found it).
# It becomes a page only by David's word: copy it back in and add a dict above.

# --------------------------------------------------------------------------
# chrome: everything the two templates need, per language
# --------------------------------------------------------------------------

NAV = [
    # Six entries since 29.11.2026:
    # the offer first, the game in the middle, the stance behind its own door.
    # Everything that stood here before is one level down - System, Apps,
    # Numbers, Journey, Vision and the map under Proof; Balance, Threshold, Not
    # Knowing and Thanks under Stance. On a German page every entry leads to the
    # German twin where one exists - nav_html() derives that from the alt pairs
    # in PAGES. The travel page stays out (ENTWURF above).
    ("/services/", "Services", "Leistungen"),
    ("/method/", "How I work", "Arbeitsweise"),
    ("/proof/", "Proof", "Nachweis"),
    ("/dizzcube/", "DizzCube", "DizzCube"),
    ("/stance/", "Stance", "Haltung"),
    ("/about/", "Contact", "Kontakt"),
]

# --------------------------------------------------------------------------
# one language per visit (10.10.2026)
# --------------------------------------------------------------------------
# On the word of the hand that holds the house: set the language once, and
# every page is reached in that language - no switching back and forth while
# clicking through, on the phone least of all. Every link the chrome writes -
# the menu, which on a phone is the same element folded away, the footer and
# the language switch - goes through zwilling() below. It leads to the page in
# the reader's language whenever that page exists, and it derives that from
# the alt pairs in PAGES, never from a list kept here: a twin added to PAGES is
# reached from every menu with no other edit. Where no twin exists yet, the
# link still leaves the language, and then it says so - hreflang for the
# machine and a visible "(EN)" or "(DE)" for the reader. Never a silent jump.

SPRACHE = {p["path"]: p["lang"] for p in PAGES}
ALT = {p["path"]: p["alt"] for p in PAGES if p.get("alt")}
SPRUNG_MARKE = {"en": " (EN)", "de": " (DE)"}
# The legal pages are authoritative in German. The footer leads to that version on
# every page, one click away as before; a translation, where one exists, is
# reached through the language switch of the legal page itself.
# Since 29.11.2026 the privacy policy has an English translation, and the
# footer of an English page leads there; the Impressum stays German-first.
BINDEND = {"/impressum/"}


def zwilling(ziel: str, lang: str) -> tuple[str, str, str]:
    """(href, hreflang attribute, visible mark) for a link to `ziel` on a page
    in `lang`. A fragment travels with the link: twins keep the same ids."""
    pfad, raute, frag = ziel.partition("#")
    zl = SPRACHE.get(pfad, lang)
    if zl != lang and pfad not in BINDEND and SPRACHE.get(ALT.get(pfad, "")) == lang:
        pfad, zl = ALT[pfad], lang
    if zl == lang:
        return pfad + raute + frag, "", ""
    return pfad + raute + frag, f' hreflang="{zl}"', SPRUNG_MARKE[zl]


def verweis(ziel: str, lang: str, text: str) -> str:
    href, hl, marke = zwilling(ziel, lang)
    return f'<a href="{href}"{hl}>{text}{marke}</a>'

T = {
    "en": dict(
        SKIP="Skip to content",
        NAVLABEL="Main",
        MENU="Menu",
        MAP="System map",
        LANGLINK='<a class="nav-lang" href="/de/" lang="de" hreflang="de">Deutsch</a>',
        # A page without a twin says where the switch really leads: the front door.
        LANGLINK_START='<a class="nav-lang" href="/de/" lang="de" hreflang="de">Deutsch · Startseite</a>',
        HOME="/",
        HL_DE=' hreflang="de"',
        HL_EN="",
        SOURCE="Documents",
        FOOT_CLAIM="Documents public, code private. All rights reserved.",
        FOOT_STATUS="Sole proprietorship since October 2026.",
        FOOT_LEGALLABEL="Legal",
        FOOT_SOZIALLABEL="Profiles",
        IMPRESSUM="Impressum",
        DATENSCHUTZ="Privacy",
        FOOT_TOP="Back to top",
        FOOT_BUILT="Built with a {{BAECKER}}. No cookies, no trackers, no external requests.",
        # Plain text since 29.11.2026: no line count and no link.
        BAECKER_TEXT="small Python baker",
    ),
    "de": dict(
        SKIP="Zum Inhalt springen",
        NAVLABEL="Haupt",
        MENU="Menü",
        MAP="System-Karte",
        LANGLINK='<a class="nav-lang" href="/" lang="en" hreflang="en">English</a>',
        LANGLINK_START='<a class="nav-lang" href="/" lang="en" hreflang="en">English · home page</a>',
        HOME="/de/",
        HL_DE="",
        HL_EN=' hreflang="en"',
        SOURCE="Dokumente",
        FOOT_CLAIM="Dokumente öffentlich, Code privat. Alle Rechte "
                   "vorbehalten.",
        FOOT_STATUS="Einzelunternehmen seit Oktober 2026.",
        FOOT_LEGALLABEL="Rechtliches",
        FOOT_SOZIALLABEL="Profile",
        IMPRESSUM="Impressum",
        DATENSCHUTZ="Datenschutz",
        FOOT_TOP="Nach oben",
        FOOT_BUILT="Gebacken von einem {{BAECKER}}. Keine Cookies, keine Tracker, keine "
                   "externen Aufrufe.",
        BAECKER_TEXT="kleinen Python-Skript",
    ),
}

JSONLD = {
    "start": """{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "WebSite",
      "@id": "%(host)s/#website",
      "url": "%(host)s/",
      "name": "the world of dizzi",
      "inLanguage": "en",
      "description": "Dependable AI agents. With rules, checks and memory.",
      "publisher": { "@id": "%(host)s/#person" }
    },
    {
      "@type": "Person",
      "@id": "%(host)s/#person",
      "name": "David",
      "url": "%(host)s/about/",
      "jobTitle": "Builder",
      "sameAs": [ "https://github.com/Dizz-Network-Dizzik" ]
    },
    {
      "@type": "SoftwareSourceCode",
      "name": "the world of dizzi",
      "description": "Local-first applications around a headless core, joined by one written app contract. A curated set of documents is published; the code is not.",
      "programmingLanguage": "Python",
      "runtimePlatform": "Python 3.12",
      "author": { "@id": "%(host)s/#person" },
      "url": "%(host)s/system/"
    }
  ]
}""",
}


# --------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------

def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def fill(tpl: str, values: dict) -> str:
    out = tpl
    for key, val in values.items():
        out = out.replace("{{%s}}" % key, val)
    return out


def nav_html(page: dict) -> str:
    lang = page["lang"]
    # The menu names the path of the original page. zwilling() leads every entry
    # to the page in this page's language where one exists; an entry that still
    # changes the language says so, with hreflang and a visible mark. The phone
    # menu is this same list, folded behind the menu button - one place for both.
    items = []
    for path, en, de in NAV:
        label = de if lang == "de" else en
        ziel, hl, marke = zwilling(path, lang)
        # A page and its other-language twin are the same entry in the menu, so
        # the twin marks the entry rather than marking nothing.
        hier = page["path"] in (path, ziel.partition("#")[0])
        cur = ' aria-current="page"' if hier else ""
        items.append(f'<li><a href="{ziel}"{cur}{hl}>{label}{marke}</a></li>')
    # One entry, one target (10.10.2026). /mini-karte/ is the system map this
    # site publishes, on every screen; the large map it is distilled from left
    # the site that day. Until then a CSS pair - .nur-breit / .nur-schmal - sent
    # a wide screen to the large map and a narrow one to the small; with one map
    # there is nothing left to choose.
    # Since 29.11.2026 the map is no menu entry of its own: it sits under Proof,
    # and the footer still links it on every page.
    return "\n        ".join(items)


def sozial_eintraege() -> list[tuple[str, str]]:
    """The profiles that actually carry an address. Every other entry in SOZIAL
    is a slot waiting for one, and a slot renders nothing."""
    return [(name, url.strip()) for name, url in SOZIAL if url.strip()]


def sozial_fuss(lang: str) -> str:
    """The footer's profile links - or nothing at all, which is what an empty
    SOZIAL means. The markup repeats the shape of the legal nav beside it on
    purpose: the stylesheet addresses `.fuss nav ul` and `.fuss nav a`, every
    nav inside the footer, so this needs no stylesheet change at all and cannot
    drift away from its neighbour later."""
    eintraege = [(n, u) for n, u in sozial_eintraege() if n not in NICHT_IM_FUSS]
    if not eintraege:
        return ""
    zeilen = "\n".join(
        f'        <li><a href="{html.escape(url, quote=True)}" '
        f'rel="me noopener">{html.escape(name)} &#8599;</a></li>'
        for name, url in eintraege
    )
    label = html.escape(T[lang]["FOOT_SOZIALLABEL"], quote=True)
    # The leading newline belongs to the block, not to the template: with it
    # here, an empty SOZIAL leaves the footer byte for byte what it was, and no
    # page pays for a slot nobody filled.
    return ('\n    <nav class="fuss-sozial" aria-label="%s">\n      <ul>\n%s\n'
            '      </ul>\n    </nav>' % (label, zeilen))


def sozial_impressum(lang: str = "de") -> str:
    """The section of the Impressum that names the profiles it also speaks for.

    The profile's name is the link text and the address sits in the href, not
    in the prose. That is not a matter of taste: the proofreading gate reads
    every rendered sentence against a word list, so a printed address would
    make the scheme, the host and the handle three new dictionary entries, and
    every later change of a handle would demand a word-list edit before the
    gate went green again. With the name as the text, filling in an address
    above needs no other edit anywhere - which is the whole point of keeping
    the two strings in one place."""
    eintraege = sozial_eintraege()
    if not eintraege:
        return ""
    zeilen = "\n".join(
        f'        <li><a href="{html.escape(url, quote=True)}" '
        f'rel="me noopener">{html.escape(name)}</a></li>'
        for name, url in eintraege
    )
    if lang == "en":
        return ('      <h2 class="mt-xl">This legal notice also covers</h2>\n'
                '      <ul class="liste">\n%s\n      </ul>\n'
                '      <p>The same details apply to these profiles as to this '
                'website.</p>\n' % zeilen)
    return ('      <h2 class="mt-xl">Dieses Impressum gilt auch für</h2>\n'
            '      <ul class="liste">\n%s\n      </ul>\n'
            '      <p>Für diese Profile gelten dieselben Angaben wie für diese '
            'Website.</p>\n' % zeilen)


def head_extras(page: dict) -> dict:
    robots = ""
    if page.get("noindex"):
        robots = '<meta name="robots" content="noindex, follow">\n  '

    hreflang = ""
    if page.get("alt"):
        pairs = [(page["path"], page["lang"]), (page["alt"],
                 "de" if page["lang"] == "en" else "en")]
        lines = [
            f'<link rel="alternate" hreflang="{lg}" href="{HOST}{pt}">'
            for pt, lg in pairs
        ]
        # x-default stays inside the pair: the English member of this twin.
        xd = page["path"] if page["lang"] == "en" else page["alt"]
        lines.append(f'<link rel="alternate" hreflang="x-default" href="{HOST}{xd}">')
        hreflang = "\n  ".join(lines) + "\n  "

    ld = ""
    if page.get("jsonld"):
        body = JSONLD[page["jsonld"]] % dict(host=HOST, repo=ORDNER)
        ld = '<script type="application/ld+json">%s</script>\n  ' % body

    return dict(ROBOTS=robots, HREFLANG=hreflang, JSONLD=ld)


# A comment and nothing else. The pattern needs the literal "<!--", so the
# doctype is safe, and it stops at the first "-->", which is where HTML ends a
# comment. Its indentation and its line ending go with it, so a note that had
# a line to itself leaves no empty one behind.
KOMMENTAR_RE = re.compile(r"[ \t]*<!--.*?-->[ \t]*\n?", re.S)
# Where "<!--" is not a comment: inside a script or a style block it belongs to
# that language, and inside <pre> it is text the page means to show.
WOERTLICH_RE = re.compile(
    r"<(script|style|pre|textarea)\b[^>]*>.*?</\1\s*>", re.S | re.I
)


def strip_kommentare(doc: str, quelle: str) -> str:
    """Cut every HTML comment out of a baked page.

    A comment is written for whoever edits the source and read by whoever
    presses Ctrl+U. The two travel pages carried one that named precisely what
    the published draft leaves out - a time window, a donation appeal - so the
    note that kept those things off the page announced them to every visitor
    who opened the source. That holds for notes in general, not just for the
    one that was noticed: an author writing the next one should not have to
    remember this, so the delivery drops all of them.

    Only the pages this file assembles come through here. The verbatim copies
    out of statisch/ do not: the game under dizzcube/play/ is built outside this
    repository and has to stay byte for byte what was built - the hash of its
    one script stands in _headers. Nothing outside a
    <!-- ... --> pair is touched either - the JSON-LD block, the <pre> code
    samples and every attribute come out unchanged.

    Conditional comments (<!--[if IE]>) would be the one kind to keep, since
    for the browsers they address they are markup and not a note. No source
    here holds one; if one is ever written, this is where it has to be
    excepted."""
    for block in WOERTLICH_RE.finditer(doc):
        if "<!--" in block.group(0):
            # Fail closed. Cutting here would not remove a note, it would cut a
            # hole into code - and a build that does that while reporting
            # success is the failure this whole file is written against.
            raise SystemExit(
                f"{quelle}: a <{block.group(1).lower()}> block contains "
                "'<!--', where it is not a comment. Removing it would edit "
                "that block's contents, so nothing is removed at all."
            )
    return KOMMENTAR_RE.sub("", doc)


def build() -> dict[str, bytes]:
    kopf = read(VORLAGEN / "kopf.html")
    fuss = read(VORLAGEN / "fuss.html")
    tree: dict[str, bytes] = {}

    for page in PAGES:
        lang = page["lang"]
        values = dict(T[lang])
        values.update(
            LANG=lang,
            TITLE=html.escape(page["title"], quote=True),
            DESC=html.escape(page["desc"], quote=True),
            PATH=page["path"],
            HOST=HOST,
            DATEI=DATEI,
            ORDNER=ORDNER,
            OGLOCALE="de_DE" if lang == "de" else "en_GB",
            OGALT=html.escape(OG_ALT, quote=True),
            NAV=nav_html(page),
            YEAR="2026",
            BAKERZEILEN=str(BAKER_ZEILEN),
            BAKERCODE=str(BAKER_CODE),
            SELBST=SELBST,
            SOZIAL=sozial_fuss(lang),
            IMPRESSUM_SOZIAL=sozial_impressum(lang),
            # The footer's own links, each led to the reader's language.
            FUSS_KARTE=verweis("/mini-karte/", lang, T[lang]["MAP"]),
            FUSS_IMPRESSUM=verweis("/impressum/", lang, T[lang]["IMPRESSUM"]),
            FUSS_DATENSCHUTZ=verweis("/datenschutz/", lang, T[lang]["DATENSCHUTZ"]),
            FUSS_STATUS=verweis("/vision/", lang, T[lang]["FOOT_STATUS"]),
            BAECKER=T[lang]["BAECKER_TEXT"],
        )
        # The language switch leads to the same page in the other language -
        # every page with a twin, not only the two front doors (10.10.2026). A
        # page without one says where the switch really leads: the front door.
        if page.get("langlink"):
            values["LANGLINK"] = page["langlink"]
        elif page.get("alt"):
            o = "de" if lang == "en" else "en"
            values["LANGLINK"] = (f'<a class="nav-lang" href="{page["alt"]}" lang="{o}" '
                                  f'hreflang="{o}">{"Deutsch" if o == "de" else "English"}</a>')
        else:
            values["LANGLINK"] = T[lang]["LANGLINK_START"]
        values.update(head_extras(page))
        body = read(SEITEN_DIR / page["src"])
        doc = fill(kopf + body + fuss, values)
        doc = strip_kommentare(doc, page["src"])
        # collapse the blank lines the optional head blocks leave behind
        doc = re.sub(r"\n[ \t]*\n[ \t]*\n+", "\n\n", doc)
        left = re.findall(r"\{\{[A-Z_]+\}\}", doc)
        if left:
            raise SystemExit(
                f"{page['src']}: unknown placeholder(s) {sorted(set(left))}"
            )
        tree[page["out"]] = doc.encode("utf-8")

    for src in sorted(STATISCH.rglob("*")):
        if src.is_file():
            tree[src.relative_to(STATISCH).as_posix()] = src.read_bytes()

    tree["sitemap.xml"] = sitemap().encode("utf-8")
    tree["robots.txt"] = robots().encode("utf-8")
    tree["llms.txt"] = llms().encode("utf-8")
    return tree


def sitemap() -> str:
    rows = []
    for page in PAGES:
        if page.get("nomap"):
            continue
        alt = ""
        if page.get("alt"):
            other = "de" if page["lang"] == "en" else "en"
            alt = (
                f'\n    <xhtml:link rel="alternate" hreflang="{page["lang"]}" '
                f'href="{HOST}{page["path"]}"/>'
                f'\n    <xhtml:link rel="alternate" hreflang="{other}" '
                f'href="{HOST}{page["alt"]}"/>'
            )
        prio = "1.0" if page["path"] == "/" else "0.8"
        rows.append(
            f'  <url>\n    <loc>{HOST}{page["path"]}</loc>{alt}\n'
            f"    <priority>{prio}</priority>\n  </url>"
        )
    # The game is a copied file and no entry of PAGES, so it is listed by hand,
    # here (09.10.2026).
    rows.append(
        f'  <url>\n    <loc>{HOST}/dizzcube/play/</loc>\n'
        f"    <priority>0.8</priority>\n  </url>"
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(rows)
        + "\n</urlset>\n"
    )


def robots() -> str:
    # Everything is allowed. The two legal pages carry a noindex meta tag
    # instead of a robots rule - a blocked crawler would never see the tag.
    return f"User-agent: *\nAllow: /\n\nSitemap: {HOST}/sitemap.xml\n"


def llms() -> str:
    return f"""# the world of dizzi

> Dependable AI agents. With rules, checks and memory.
> AI agents made to measure, local where you want it. A curated set of
> documents is public; the code is not.

## Start here
- [Services]({HOST}/services/): a first conversation, a one-day pilot, the AI agent kit set up in your business, and care; also software and websites to order
- [How I work]({HOST}/method/): written laws, contracts, AI build-chat orchestration
- [Proof]({HOST}/proof/): my own applications, each in one sentence, and the pages behind them
- [Stance]({HOST}/stance/): my own part of the house, not part of the offer
- [The system]({HOST}/system/): architecture, the app contract, shared core library
- [The applications]({HOST}/apps/): what each app was built for, and what is published
- [The system map]({HOST}/mini-karte/): the whole system on one page - the ring around the core, the five layers and the applications - in German; English twin at {HOST}/system-map/
- [Journey]({HOST}/journey/): dated milestones since June 2026
- [From project to company]({HOST}/vision/): status, how it is built, where it is heading
- [About & contact]({HOST}/about/): who builds this, and how to reach me
- [Balance]({HOST}/balance/): the essence of the house, quoted word for word - in German
- [The threshold]({HOST}/schwelle/): the ten laws of the house for people, without a name - in German
- [Not knowing]({HOST}/deckel/): not having to understand everything, with the line of thinkers behind it - in German
- [For children]({HOST}/deckel/kinder/): the same, for children from about eight - in German
- [Thanks]({HOST}/dank/): whom the house thanks, in the measure the matter deserves, without a name - in German; English twin at {HOST}/thanks/
- [DizzCube]({HOST}/dizzcube/): a game from this house - what it is and how it is played; German twin at {HOST}/de/dizzcube/

## Source
- [This site's own source]({SELBST}): the build script of this site
- [DizzCube, the game itself]({HOST}/dizzcube/play/): one self-contained file with its own script; once loaded it opens no connection and stores nothing

## Notes
- Status: sole proprietorship since 1 October 2026. Public since 23 July 2026;
  cut back to a document set on 6 August 2026.
- German entry page: {HOST}/de/. Most pages have a twin in the other language; each
  names it in the hreflang links of its head, and the language switch on the page
  leads there. The legal pages are authoritative in German; an English translation of the
  Impressum is at {HOST}/legal-notice/
"""


# --------------------------------------------------------------------------
# checks
# --------------------------------------------------------------------------

HREF_RE = re.compile(r'(?:href|src)\s*=\s*"([^"]*)"', re.I)
ID_RE = re.compile(r'\sid\s*=\s*"([^"]+)"')
EXTERNAL_RE = re.compile(r"^(?:https?:)?//", re.I)
SRC_RE = re.compile(
    r'<(?:script|img|source|iframe|embed|video|audio)\b[^>]*?\bsrc\s*=\s*"([^"]*)"',
    re.I,
)
LINK_RE = re.compile(r"<link\b[^>]*>", re.I)
ATTR_RE = re.compile(r'\b(rel|href)\s*=\s*"([^"]*)"', re.I)
# rel values that make the browser fetch something; canonical/alternate do not
FETCHING_REL = {
    "stylesheet", "preload", "prefetch", "modulepreload", "preconnect",
    "dns-prefetch", "icon", "shortcut", "apple-touch-icon", "manifest",
}


def targets(tree: dict[str, bytes]) -> tuple[set[str], dict[str, set[str]]]:
    urls: set[str] = set()
    ids: dict[str, set[str]] = {}
    for rel, data in tree.items():
        url = "/" + rel
        urls.add(url)
        if rel.endswith("index.html"):
            urls.add(url[: -len("index.html")])
        if rel.endswith(".html"):
            ids["/" + rel] = set(ID_RE.findall(data.decode("utf-8")))
    for rel in list(urls):
        if rel.endswith("/index.html"):
            ids.setdefault(rel[: -len("index.html")], ids.get(rel, set()))
    return urls, ids


def check_links(tree: dict[str, bytes]) -> list[str]:
    urls, ids = targets(tree)
    faults: list[str] = []
    for rel, data in sorted(tree.items()):
        if not rel.endswith(".html"):
            continue
        text = data.decode("utf-8")
        page_ids = set(ID_RE.findall(text))
        for raw in HREF_RE.findall(text):
            ref = html.unescape(raw)
            if ref.startswith(("mailto:", "tel:", "data:")) or EXTERNAL_RE.match(ref):
                continue
            if ref.startswith("#"):
                if ref[1:] and ref[1:] not in page_ids:
                    faults.append(f"{rel}: dead anchor {ref}")
                continue
            if not ref.startswith("/"):
                faults.append(f"{rel}: relative link {ref!r} (use absolute paths)")
                continue
            path, _, frag = ref.partition("#")
            if path not in urls:
                faults.append(f"{rel}: dead link {path}")
                continue
            if frag:
                known = ids.get(path) or ids.get(path + "index.html") or set()
                if frag not in known:
                    faults.append(f"{rel}: dead anchor {ref}")
    return faults


def check_external(tree: dict[str, bytes]) -> list[str]:
    """No page may pull a subresource from another host. Airplane-mode proof."""
    faults = []
    for rel, data in sorted(tree.items()):
        if not rel.endswith(".html"):
            continue
        text = data.decode("utf-8")
        refs = list(SRC_RE.findall(text))
        for tag in LINK_RE.findall(text):
            attrs = {k.lower(): v for k, v in ATTR_RE.findall(tag)}
            rels = set(attrs.get("rel", "").lower().split())
            if rels & FETCHING_REL:
                refs.append(attrs.get("href", ""))
        for ref in refs:
            if EXTERNAL_RE.match(ref):
                faults.append(f"{rel}: external subresource {ref}")
    return faults


DEPLOY_BLOCKERS = {
    "[IMPRESSUM-DATEN]": "the Impressum still carries the placeholder instead of a "
                         "real, servable address (required by section 5 DDG)",
}


# Words of the house that must never leave it. docs/00 §0f: the network carries
# the principle outward, never the private name for it; the house's rule of
# address: outward, official, in print - always the name the Impressum carries. §0h says
# of itself "es bleibt privat" - but /balance/ quotes docs/00 word for word, and
# a sentence is not a mechanism. This is the mechanism (09.09.2026,
# on David's word "ja bau die Wache").
#
# A hit is a FAULT, not a deploy blocker: the bake refuses to write dist/ at
# all. A dist/ that exists gets committed by habit; one that was never written
# cannot be. And the check reads every git-tracked text file of this
# repository, not only the bake output, because the repository itself is
# public - snapshot/, README.md, the scripts - not just what Netlify serves.
#
# The needles themselves are NOT in this file, and that is the point: this
# repository is public. They live in one private file outside every public
# repository, next to the list sweep.ps1 reads - moved there on 10.09.2026 on
# the legal review's finding that a watch list with its own explanations, once
# published, guards nothing. Set DIZZI_ESSENZ_SPERRE to override the path.
# Fail-closed: when the file is missing or empty, check_essenz_sperre() reports
# a fault and no dist/ is written. A clone of this repository can read
# everything here and cannot bake, which is deliberate. Matching is
# case-insensitive, as a substring, as before.
#
# Format of that file: one needle per line, a TAB, then the reason; anything
# after # is a comment, blank lines are allowed.
ESSENZ_SPERRE = Path(
    os.environ.get("DIZZI_ESSENZ_SPERRE")
    or ROOT.parent.parent / "Projektzentrale" / "30_WERKZEUG" / "pruefung" / "essenz_sperre.txt"
)


def _sperr_woerter() -> dict[str, str]:
    """The private words, read from outside the repository. Raises OSError when
    the file cannot be read, ValueError when a line is malformed or the list is
    empty - check_essenz_sperre() turns both into a fault."""
    woerter: dict[str, str] = {}
    for zeile in ESSENZ_SPERRE.read_text(encoding="utf-8").splitlines():
        z = zeile.split("#", 1)[0].rstrip()
        if not z.strip():
            continue
        nadel, _, grund = z.partition("\t")
        if not nadel.strip() or not grund.strip():
            raise ValueError(f"{ESSENZ_SPERRE}: line without needle or reason: {z!r}")
        woerter[nadel.strip()] = grund.strip()
    if not woerter:
        raise ValueError(f"{ESSENZ_SPERRE} holds no needles")
    return woerter


TEXT_ENDUNGEN = (".html", ".htm", ".txt", ".xml", ".md", ".json", ".py", ".js",
                 ".css", ".ps1", ".cmd", ".sh", ".yml", ".yaml", ".toml", ".csv",
                 ".svg", ".webmanifest")


def check_essenz_sperre(tree: dict[str, bytes], root: Path | None = None) -> list[str]:
    """Every git-tracked text file of the repository plus every file about to be
    baked, read for the words above. Fails closed: if git cannot be asked, that
    is a fault too, because a check that silently skips the public half of the
    repository would be the blind spot it exists to close."""
    root = root or ROOT
    faults: list[str] = []
    try:
        woerter = _sperr_woerter()
    except (OSError, ValueError) as e:
        return [f"the house's private words cannot be read, so nothing was "
                f"checked against them and no dist/ is written: {e}"]

    def lesen(rel: str, data: bytes) -> None:
        text = data.decode("utf-8", "replace").lower()
        for needle, why in woerter.items():
            if needle.lower() in text:
                faults.append(f"{rel}: carries \"{needle}\" - {why}")

    for rel, data in sorted(tree.items()):
        if rel.lower().endswith(TEXT_ENDUNGEN):
            lesen("dist/" + rel, data)

    try:
        roh = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            capture_output=True, text=True, check=True, encoding="utf-8",
        ).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        return faults + [f"cannot ask git what this repository publishes, so the "
                         f"house's private words cannot be checked: {e}"]
    for rel in sorted(p for p in roh.split("\0") if p):
        if rel.startswith("dist/") or not rel.lower().endswith(TEXT_ENDUNGEN):
            continue
        pfad = root / rel
        try:
            lesen(rel, pfad.read_bytes())
        except OSError:
            continue            # tracked but missing here: check_snapshot_links reports that
    return faults


def check_deploy(tree: dict[str, bytes]) -> list[str]:
    """Things that must not be live. They do not block a build or a push."""
    blockers = []
    for rel, data in sorted(tree.items()):
        if not rel.endswith((".html", ".txt", ".xml")):
            continue
        text = data.decode("utf-8", "replace")
        for needle, why in DEPLOY_BLOCKERS.items():
            if needle in text:
                blockers.append(f"{rel}: {why}")
    return blockers


# What a browser fetches for a first visit to the start page: the document, the
# stylesheet, the three fonts it preloads or uses, and the favicon.
ERSTANSICHT = (
    "index.html", "stil.css", "schrift/chakra-400.woff2",
    "schrift/orbitron-var.woff2", "schrift/chakra-600.woff2",
    "bilder/favicon.svg",
)


def md_anker(text: str) -> set[str]:
    """GitHub's heading anchors, reproduced closely enough to be worth trusting:
    lower case, punctuation dropped, EVERY space its own hyphen (two spaces make
    two), repeated headings numbered -1, -2. Fenced blocks are skipped, because
    a '# ' inside a code sample is a comment, not a heading."""
    anker: set[str] = set()
    gezaehlt: dict[str, int] = {}
    fence = False
    for zeile in text.splitlines():
        if zeile.lstrip().startswith(("```", "~~~")):
            fence = not fence
            continue
        if fence or not re.match(r"#{1,6}\s", zeile.lstrip()):
            continue
        slug = re.sub(r"[^\w\s-]", "", zeile.lstrip().lstrip("#").strip().lower())
        slug = re.sub(r"\s", "-", slug)
        n = gezaehlt.get(slug, 0)
        gezaehlt[slug] = n + 1
        anker.add(slug if not n else f"{slug}-{n}")
    return anker


def check_snapshot_links(tree: dict[str, bytes]) -> list[str]:
    """The source links used to point into a second repository, where nothing
    here could follow them: check_links skips external targets by design, so a
    file renamed on the other side left every gate green while the site linked
    into nothing. The extract now sits in AUSZUG/, in this repository, so the
    same links can be resolved - and are, on every build.

    git decides what exists here, not the disk. The disk on a Windows machine
    answers yes to the wrong capitalisation, holds untracked files and knows
    empty folders; GitHub does none of the three. Asking the index instead of
    the filesystem is the difference between checking what will be published
    and checking what happens to lie around."""
    try:
        roh = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "-z"],
            capture_output=True, text=True, check=True, encoding="utf-8",
        ).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        # Fail closed. Falling back to the filesystem would restore exactly the
        # blind spot this function exists to remove.
        return [f"cannot ask git what {AUSZUG}/ holds, so the source links "
                f"cannot be checked: {e}"]

    versioniert = {p for p in roh.split("\0") if p}
    dateien = {p[len(AUSZUG) + 1:] for p in versioniert
               if p.startswith(AUSZUG + "/")}
    if not dateien:
        return [f"git tracks nothing under {AUSZUG}/ - every source link would "
                "be a 404 on the remote, however complete the folder looks here"]
    ordner = {""}
    for d in dateien:
        teile = d.split("/")
        for i in range(1, len(teile)):
            ordner.add("/".join(teile[:i]))

    # Every github.com address in the output has to be one we meant to write.
    # Matching only the correct shape would let the likely typos - wrong branch,
    # wrong repository, /raw/ instead of /blob/ - pass by unseen.
    ERLAUBT = {SELBST, "https://github.com/Dizz-Network-Dizzik"}
    ALLE = re.compile(r"https://github\.com/[^\s\"'<>)]+")
    GUT = re.compile(
        re.escape(SELBST) + r"/(blob|tree)/main/" + re.escape(AUSZUG)
        + r"((?:[/#][^\s\"'<>)]*)?)$"
    )
    # The site also links one file of its own - bake.py, behind the footer
    # figure. It costs nothing to hold that to the same standard.
    EIGEN = re.compile(re.escape(SELBST) + r"/blob/main/([^\s\"'<>)#?]+)$")

    faults: list[str] = []
    gesehen = 0
    for rel, data in sorted(tree.items()):
        if not rel.endswith((".html", ".txt")):
            continue
        if rel.startswith("schrift/"):
            continue  # upstream licence texts, copied verbatim, not ours to edit
        for url in ALLE.findall(html.unescape(data.decode("utf-8"))):
            url = url.rstrip(".,;")
            if url in ERLAUBT:
                continue
            treffer = GUT.fullmatch(url)
            if not treffer:
                eigen = EIGEN.fullmatch(url)
                if eigen and not eigen.group(1).startswith(AUSZUG + "/"):
                    if eigen.group(1) not in versioniert:
                        faults.append(f"{rel}: {url} - git tracks no such file "
                                      "in this repository")
                    continue
                faults.append(f"{rel}: {url} - not a link into {AUSZUG}/ and not "
                              "one of this site's own addresses")
                continue
            gesehen += 1
            art, rest = treffer.group(1), treffer.group(2)
            pfad, _, frag = rest.partition("#")
            pfad = pfad.split("?")[0].strip("/")
            if ".." in pfad.split("/"):
                faults.append(f"{rel}: {url} - climbs out of {AUSZUG}/")
                continue
            if art == "blob" and pfad not in dateien:
                faults.append(f"{rel}: {url} - git tracks no such file")
                continue
            if art == "tree" and pfad not in ordner:
                faults.append(f"{rel}: {url} - git tracks no such folder")
                continue
            if not frag:
                continue
            # An anchor is only checkable where a Markdown file backs it.
            quelle = pfad if pfad.endswith(".md") else f"{pfad}/README.md".lstrip("/")
            if quelle not in dateien:
                continue
            anker = md_anker((ROOT / AUSZUG / quelle).read_text(encoding="utf-8"))
            if frag not in anker:
                faults.append(f"{rel}: {url} - {quelle} has no heading #{frag}")

    if not gesehen:
        # A checker that silently matches nothing reads exactly like a clean run.
        faults.append("no source link into the snapshot found - this check would "
                      "have passed on a site with none")
    else:
        faults += check_linkzahl(gesehen)
    return faults


def check_linkzahl(gemessen: int) -> list[str]:
    """The README quotes how many source links the site carries. A quoted figure
    that nothing measures goes stale in silence, so it gets the same treatment as
    the first-load figure: measured here, at build time, and never trusted."""
    readme = ROOT / "README.md"
    if not readme.exists():
        return []
    genannt = re.findall(r"\*\*(\d+) source links\*\*",
                         readme.read_text(encoding="utf-8"))
    if len(genannt) != 1:
        return [f"README states {len(genannt)} source-link figures in the form "
                "**N source links**; the check needs exactly one"]
    if int(genannt[0]) != gemessen:
        return [f"README says the site carries {genannt[0]} source links; "
                f"measured {gemessen}"]
    return []


def check_readme(tree: dict[str, bytes]) -> list[str]:
    """The README states that first load in bytes. The figure went stale twice -
    once when the stylesheet grew, once when a single link was added to the
    footer - and nothing noticed either time. It is a measurement, so it is
    measured here rather than trusted."""
    readme = ROOT / "README.md"
    if not readme.exists():
        return []
    text = readme.read_text(encoding="utf-8")
    genannt = re.findall(r"\*\*([\d,]+) bytes\*\*", text)
    if len(genannt) != 1:
        return [f"README states {len(genannt)} first-load figures in the form "
                "**N bytes**; the check needs exactly one"]
    ist = sum(len(tree[rel]) for rel in ERSTANSICHT if rel in tree)
    if int(genannt[0].replace(",", "")) != ist:
        return [f"README says the start page costs {genannt[0]} bytes on a first "
                f"visit; measured {ist:,}"]
    return []


# --------------------------------------------------------------------------
# the two maps against the list of applications
# --------------------------------------------------------------------------
# Since 29.11.2026 the maps show
# the applications by name and by what each was built for - no port numbers.
# This check holds each map, as built, against the Proof page of its own
# language: the German map against /de/nachweis/, the English map against
# /proof/. For each pair it compares
#   - the visible names of the entries (the tile names on the map, the bold
#     names on the Proof page), so an entry that carries no link counts too;
#   - the links into the applications page, both ways;
#   - every name of the form "Dizz <Name>" or "Dizzi <Name>" in the visible
#     text of the map, so a foreign entry written as plain text is caught;
#   - every four-digit number in the visible text of the map, with or without
#     a colon, and any ":NNNN" anywhere in the page - except the years listed
#     in KARTE_JAHRE, one by one.
# Fail closed: a page that was not built, or a Proof page that names fewer
# than two applications, is a fault.
# What it does NOT catch, as measured by an independent reader on 29.11.2026:
#   - a foreign name that does not follow "Dizz <Capital>", such as
#     "DizzExample" or "Dizz example";
#   - anything that stands only in an attribute (a title, an aria label);
#   - numbers with five or more digits (":18200") or with separators ("8.200");
#   - links that point at the wrong application (two links swapped), or at
#     the other language's applications page;
#   - a year that is also allowed, such as "Port 2026";
#   - the labels on the ring drawing, which use short forms ("Comm.", "Mgmt");
#   - whether the sentence on a tile is true.
# So the sentence on the map says only what it does: it compares names and
# links with the Proof page and reports four-digit numbers in the map text.
KARTE_PAARE = (("mini-karte/index.html", "de/nachweis/index.html"),
               ("system-map/index.html", "proof/index.html"))
KARTE_JAHRE = {"2026"}          # "Stand: November 2026" / "As of November 2026"
APP_ANKER = re.compile(r'href="(?:/de)?/apps/#([a-z]+)"')
NACHWEIS_NAME = re.compile(r'href="(?:/de)?/apps/#[a-z]+"><b>([^<]+)</b>')
KACHEL_NAME = re.compile(r'<span class="kn">([^<]+)</span>')
DIZZ_NAME = re.compile(r"\bDizzi?[- ][A-Z][a-z]+\b")
VIER_ZIFFERN = re.compile(r"(?<![\d.,])\d{4}(?![\d.,])")
DOPPELPUNKT_PORT = re.compile(r":\d{4}\b")


def _sichtbar(html_text: str) -> str:
    t = re.sub(r"<(script|style)\b.*?</\1\s*>", " ", html_text, flags=re.S | re.I)
    return html.unescape(re.sub(r"<[^>]+>", " ", t))


def _name(n: str) -> str:
    return re.sub(r"[\s-]+", "", html.unescape(n)).lower()


def check_mini_karte(tree: dict[str, bytes]) -> list[str]:
    faults = []
    for karte, nachweis in KARTE_PAARE:
        quelle, data = tree.get(nachweis), tree.get(karte)
        if quelle is None or data is None:
            faults.append(f"{karte} or {nachweis} was not built - the map cannot be "
                          "checked against its list of applications")
            continue
        q = quelle.decode("utf-8")
        soll_namen = {_name(n) for n in NACHWEIS_NAME.findall(q)}
        soll_anker = set(APP_ANKER.findall(q))
        if len(soll_namen) < 2 or len(soll_anker) < 2:
            # A pattern that matches nothing reads exactly like a clean run.
            faults.append(f"{nachweis} names {len(soll_namen)} application(s) - its "
                          "markup has changed and the map cannot be checked against it")
            continue
        text = data.decode("utf-8")
        sicht = _sichtbar(text)
        ist_namen = {_name(n) for n in KACHEL_NAME.findall(text)}
        ist_anker = set(APP_ANKER.findall(text))
        frei = {_name(n) for n in DIZZ_NAME.findall(sicht)}
        for n in sorted(soll_namen - ist_namen):
            faults.append(f"{karte}: no entry for '{n}', which {nachweis} lists")
        for n in sorted((ist_namen | frei) - soll_namen):
            faults.append(f"{karte}: names '{n}', which {nachweis} does not list")
        for a in sorted(soll_anker - ist_anker):
            faults.append(f"{karte}: no link to the application '{a}' that {nachweis} lists")
        for a in sorted(ist_anker - soll_anker):
            faults.append(f"{karte}: links to '{a}', which {nachweis} does not list")
        for m in DOPPELPUNKT_PORT.finditer(text):
            faults.append(f"{karte}: carries a port number ({m.group(0)})")
        for m in VIER_ZIFFERN.finditer(sicht):
            if m.group(0) not in KARTE_JAHRE:
                faults.append(f"{karte}: carries the four-digit number {m.group(0)}, "
                              "which reads as a port number")
    return faults


# --------------------------------------------------------------------------
# the in-app browser watch runs on every bake
# --------------------------------------------------------------------------
# The site froze inside Instagram's built-in browser on 08.08.2026 and every
# gate here was green while it did. The rules that class of fault breaks are
# in pruefung/webview_wache.py; they are called from here rather than left to
# a human to remember, so that "run it before publishing" is not a habit but a
# build step. It judges the tree just built, in memory - a fault caught in
# dist/ has already been written.


def check_webview(tree: dict[str, bytes]) -> list[str]:
    sys.path.insert(0, str(ROOT / "pruefung"))
    try:
        import webview_wache
    except ImportError:      # a missing watch must not read as a clean tree
        return ["pruefung/webview_wache.py cannot be imported - the in-app "
                "browser rules were not checked"]
    return webview_wache.faults_fuer_bake(ROOT, tree)


# --------------------------------------------------------------------------
# the merge-marker watch: nothing half-merged leaves this repository
# --------------------------------------------------------------------------
# On the night of 07.08.2026 two nested conflict blocks from a phone-side merge
# stood committed and PUSHED in README.md, in the middle of a paragraph anybody
# could read on GitHub. A read-through of the chronicle for its stories found
# them. No gate did, and there were six.
#
# Why none of them did is the part worth writing down, because it is the shape
# of the hole rather than the accident: every check in this repository reads
# content. check_links and check_external judge the built pages, pruefen.py
# judges dist/, proofread.py reads the baked prose, kontrast.py reads the
# colours, webview_wache.py reads the markup and the stylesheet. README.md is
# built into nothing, so not one of them ever opened it. The markers sat in the
# one file no content gate reads.
#
# So this watch is not aimed at a place. It is aimed at a class of text, and it
# reads on both levels that class can reach:
#
#   the baked tree   what a reader gets, judged in memory before a byte reaches
#                    dist/ - a marker that survives into a page is this failure
#                    in its published form.
#   the sources      where a merge actually lands. git writes its markers into
#                    the working tree: seiten/, vorlagen/, statisch/, and the
#                    files beside them that nothing builds - README.md, the word
#                    lists under pruefung/, this file. A conflict in a word list
#                    would be the quietest of all: proofread.py reads those
#                    lists as vocabulary, so the three marker lines would enrol
#                    as three more legal words and the gate would stay green.
#
# What is read on disk is DERIVED, never listed. A list of places to look is
# how the last one got through - README.md was on nobody's list - and it would
# need extending by whoever adds the next kind of file, which is the same
# failure again under a different name. The walk therefore takes the whole
# repository and names only what it skips:
#
#   .git/            git's own storage, which holds conflicted blobs by design
#   __pycache__/     compiled copies of sources that are read anyway
#   dist/            the tree in file form. A plain bake writes it from the very
#                    tree judged above; --check proves it equal to that tree in
#                    compare(). Walking it too would only double every fault.
#
# Anything that does not decode as UTF-8 is skipped, and that is a derivation
# rather than a guess: git does not write conflict markers into a file it
# treats as binary, it keeps one side of it whole.
#
# This file is read like every other one. The marker forms below stand in it as
# string literals, indented, in the middle of a line - which is the whole
# difference between naming a marker and being one.

# Three of the four lines git writes mean nothing else in any file here. The
# fourth does: in Markdown a row of equals signs underlines a heading, and
# README.md is Markdown - a bare one is a Setext rule, not a fault. It is
# therefore counted only where the same file also carries one of the three
# unambiguous markers. That pair rule costs nothing, because git never writes
# the divider alone: it stands between two sides whose ends are unmistakable.
# And a watch that fired on a lone one would be red on a correct tree, which is
# how a gate gets switched off within a week.
#
# Seven characters exactly, then a space or the end of the line. git puts a
# label after the space ("HEAD", a branch name); requiring the space alone would
# miss the labelless form other merge tools write, and eight of the same
# character is somebody's divider rather than a marker.
MARKER_RE = re.compile(r"^(?:<{7}|\|{7}|>{7})(?= |$)")
MARKER_MITTE = "======="
NICHT_GELESEN = {".git", "__pycache__", "dist"}


def marker_funde(name: str, text: str) -> list[str]:
    """Every conflict marker in one file as "name:line: what". The pair rule is
    applied here, per file, because a file is the scope git writes a block in."""
    eindeutig, teiler = [], []
    for n, z in enumerate(text.splitlines(), 1):
        if MARKER_RE.match(z):
            eindeutig.append(f"{name}:{n}: git conflict marker - a merge was "
                             f"never finished: {z.strip()[:60]}")
        elif z.rstrip() == MARKER_MITTE:
            teiler.append(f"{name}:{n}: the {MARKER_MITTE} divider of a conflict "
                          "block, in a file that carries a marker")
    return eindeutig + (teiler if eindeutig else [])


def merge_marker_quellen(ordner: Path | None = None) -> list[tuple[str, str]]:
    quellen: list[tuple[str, str]] = []
    for pfad in sorted((ordner or ROOT).iterdir()):
        rel = pfad.relative_to(ROOT)
        if pfad.is_dir():
            if rel.name in NICHT_GELESEN:
                continue
            quellen += merge_marker_quellen(pfad)
        elif pfad.is_file():
            try:
                quellen.append((rel.as_posix(), pfad.read_text(encoding="utf-8")))
            except (UnicodeDecodeError, OSError):
                continue      # not text: git keeps a binary file whole instead
    return quellen


def check_merge_marker(tree: dict[str, bytes]) -> list[str]:
    quellen = merge_marker_quellen()
    if len(quellen) < 30:
        # A watch that reads nothing reports exactly what a clean tree reports.
        return [f"the merge-marker watch read only {len(quellen)} text file(s) "
                "under the repository root - it cannot have seen the sources"]
    faults = []
    for name, text in quellen:
        faults += marker_funde(name, text)
    for rel in sorted(tree):
        try:
            faults += marker_funde(f"dist/{rel}", tree[rel].decode("utf-8"))
        except UnicodeDecodeError:
            continue
    return faults


# --------------------------------------------------------------------------
# no link to one of this site's own .html files
# --------------------------------------------------------------------------
# The host rewrites them. Netlify's pretty URLs turn href="/de/404.html" into
# "/de/404" in the page it serves, so the page in dist/ and the page on the
# live site differ - found on 10.10.2026, when the byte-for-byte live
# comparison drifted on exactly the two 404 pages and on nothing else, and no
# source showed why. The directory form ("/system/") is served unchanged, so
# that is the only form a link inside this site may take. Absolute addresses
# (canonical, hreflang, other hosts) are left alone: the host does not rewrite
# them, and judging other hosts is not this check's business.
SCHEMA_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.I)


def check_html_links(tree: dict[str, bytes]) -> list[str]:
    faults = []
    for rel, data in sorted(tree.items()):
        if not rel.endswith(".html"):
            continue
        for raw in HREF_RE.findall(data.decode("utf-8")):
            ref = html.unescape(raw).strip()
            if not ref or ref.startswith("#") or SCHEMA_RE.match(ref):
                continue
            pfad = ref.split("#", 1)[0].split("?", 1)[0]
            if pfad.lower().endswith(".html"):
                faults.append(f"{rel}: link to {ref} - the host rewrites links to .html "
                              "files, so the live page would drift from dist/; link the "
                              "directory form instead")
    return faults


def compare(tree: dict[str, bytes]) -> list[str]:
    faults = []
    on_disk = {
        p.relative_to(DIST).as_posix(): p.read_bytes()
        for p in DIST.rglob("*") if p.is_file()
    }
    for rel in sorted(set(tree) | set(on_disk)):
        if rel not in on_disk:
            faults.append(f"dist/ is missing {rel}")
        elif rel not in tree:
            faults.append(f"dist/ has a stray {rel}")
        elif on_disk[rel] != tree[rel]:
            faults.append(f"dist/{rel} is stale")
    return faults


def write(tree: dict[str, bytes]) -> None:
    if (DIST / ".git").exists():
        raise SystemExit("refusing to wipe dist/: it contains a .git directory")
    if DIST.exists():
        shutil.rmtree(DIST)
    for rel, data in tree.items():
        dest = DIST / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)


def main(argv: list[str]) -> int:
    check_only = "--check" in argv
    tree = build()

    faults = (check_links(tree) + check_external(tree) + check_snapshot_links(tree)
              + check_mini_karte(tree) + check_webview(tree) + check_merge_marker(tree)
              + check_essenz_sperre(tree))
    if check_only:
        faults += compare(tree) + check_readme(tree) + check_html_links(tree)

    for fault in faults:
        print("FAULT  " + fault, file=sys.stderr)
    if faults:
        print(f"\n{len(faults)} fault(s).", file=sys.stderr)
        return 1

    if check_only:
        print(f"check ok - {len(tree)} files, links and anchors resolve, "
              "no external subresource, dist/ is current.")
    else:
        write(tree)
        total = sum(len(v) for v in tree.values())
        print(f"baked {len(tree)} files into dist/ ({total/1024:.0f} KB total)")

    blockers = check_deploy(tree)
    for blocker in blockers:
        print("DEPLOY BLOCKER  " + blocker, file=sys.stderr)
    if blockers:
        print("\nBuild is fine. Do NOT publish until the above is resolved.",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
