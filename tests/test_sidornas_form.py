"""Tre former pa de publika sidorna, provade av den andra parten.

Code byggde halvhojdsregeln, valjaren, menyomradet och verkssidan for
2026/336. Det har provet ar mitt.

VAD SOM FAKTISKT KAN GA SONDER, i fallande ordning:

  1. En verkssida som namner ett ANNAT dygns identitet. Dygnet stavas pa sex
     stallen i varje sidfil - titel, canonical, tva bildsokvagar, datafilen
     och den globala variabeln - medan build.py:s kommentar sager att det
     star en gang. Grinden pa rad 629 fangar bara det forsta. FYND 044.
     En sida som bar 335:s datafil under 336:s titel visar fel verk utan att
     nagot faller.

  2. Halvhojdstalet pa tva stallen. Det styr nu hur verket visas pa bada
     sidorna, och ett varde som skrivs pa tva stallen blir tva varden.

  3. Fyra menyomraden igen. Lagen uppstod genom handkopiering: tre sidor bar
     .t-nav, en bar ingen, och bara tva hade mobilregeln.

Varje fall har en positiv kontroll, sa att nollorna mats med ett instrument
som visats kunna ge ett tal.
"""
import re
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parent.parent
SIDOR = ROT / "site"
BYGG = SIDOR / "build.py"

# Vilken sida som hor till vilket dygn. Lases ur filnamnet, inte ur en tabell:
# en tabell maste hallas i takt, ett filnamn kan inte glida.
VERKSSIDA = re.compile(r"^state-(\d{4})-(\d{3})\.html$")


def _verkssidor():
    träff = [p for p in sorted(SIDOR.glob("state-*.html")) if VERKSSIDA.match(p.name)]
    if not träff:
        pytest.skip("inga verkssidor i site/")
    return träff


def _dygn(p):
    m = VERKSSIDA.match(p.name)
    return m.group(1), m.group(2)


def _andra_dygn(ar, dag, text):
    """Varje dygnsidentitet i texten som INTE ar sidans egen.

    Tre stavningar provas, for de ar de tre som star i en sidfil:
      state-AAAA-DDD   titel, canonical, lankar
      AAAA_DDD         bildsokvag, datafil
      AAAADDD          den globala variabeln window.STATEAAAADDD
    """
    funna = set()
    for m in re.finditer(r"state-(\d{4})-(\d{3})|(\d{4})_(\d{3})|STATE(\d{4})(\d{3})", text):
        g = [x for x in m.groups() if x is not None]
        if len(g) != 2:
            continue
        if (g[0], g[1]) != (ar, dag):          # siffrorna jamfors, inte stavningen
            funna.add(m.group(0))
    return funna


def test_en_verkssida_namner_bara_sitt_eget_dygn():
    """FYND 044. Sex stallen maste folja at, och ingenting raknar dem."""
    fel = []
    for p in _verkssidor():
        ar, dag = _dygn(p)
        frammande = _andra_dygn(ar, dag, p.read_text(encoding="utf-8"))
        if frammande:
            fel.append(f"{p.name} namner {sorted(frammande)}")
    assert not fel, (
        "en verkssida bar ett annat dygns identitet - den visar da fel verk, "
        "fel data eller fel bild utan att nagon grind faller:\n  "
        + "\n  ".join(fel))


def test_dygnsgrinden_kan_falla():
    """POSITIV KONTROLL. Instrumentet maste kunna ge bade noll och ett tal."""
    rent = '<link rel="canonical" href="https://x/state-2026-336.html">' \
           '<img src="img/state_2026_336.png">window.STATE2026336'
    assert _andra_dygn("2026", "336", rent) == set(), (
        "grinden faller pa en ren sida - da bevisar dess nollor ingenting")

    for trasig, vad in [
        ('<script src="data_2026_335.js"></script>', "fel datafil"),
        ('<img src="img/state_2026_315.png">', "fel bild"),
        ('window.STATE2026335', "fel global variabel"),
        ('<link rel="canonical" href="https://x/state-2026-335.html">', "fel canonical"),
    ]:
        assert _andra_dygn("2026", "336", trasig), "grinden slapper igenom: " + vad


def test_halvhojdstalet_star_pa_ett_stalle():
    """Ett varde som skrivs pa tva stallen blir tva varden."""
    kall = BYGG.read_text(encoding="utf-8")
    m = re.search(r'^VERK_TAK\s*=\s*["\']([^"\']+)["\']', kall, re.M)
    assert m, "VERK_TAK star inte i site/build.py - halvhojdsregeln har inget hem"
    tal = m.group(1)

    # Talet som eget varde, inte som delstrang: 50vh far inte traffa inuti
    # 150vh. Samma lardom som namnmonster() i fore_radering.py.
    rx = re.compile(r"(?<![\w.-])" + re.escape(tal) + r"(?![\w-])")
    fel = []
    for p in sorted(SIDOR.glob("*.html")):
        if rx.search(p.read_text(encoding="utf-8")):
            fel.append(p.name)
    assert not fel, (
        f"talet {tal} star skrivet i {fel} vid sidan av VERK_TAK i build.py - "
        "bygget fyller in det, och tva stallen glider isar")

    # Och det ska verkligen fyllas in, inte bara finnas.
    assert re.search(r'fyll_css\([^)]*["\']verk-tak["\']', kall), (
        "VERK_TAK star i build.py men fylls aldrig in i nagon sida")


def test_menyomradet_star_pa_ett_stalle():
    """Lagen var fyra menyer. Markorerna ar det som haller dem till en."""
    sidor = sorted(p for p in SIDOR.glob("*.html"))
    if len(sidor) < 2:
        pytest.skip("for fa sidor")

    utan = [p.name for p in sidor
            if "<!-- MENY -->" not in p.read_text(encoding="utf-8")]
    assert not utan, (
        f"sidor utan menymarkor: {utan} - de far da ingen meny, eller en egen")

    # Kallan: exakt en sida bar innehallet mellan markorerna, de andra en
    # kommentar. Bar tva sidor markup ar vi tillbaka i handkopieringen.
    med_innehall = []
    for p in sidor:
        t = p.read_text(encoding="utf-8")
        inne = t.split("<!-- MENY -->", 1)[1].split("<!-- /MENY -->", 1)[0]
        if "<nav" in inne:
            med_innehall.append(p.name)
    assert len(med_innehall) == 1, (
        f"menyns markup star i {med_innehall} - den ska sta i EN kallfil och "
        "foras in av bygget pa de ovriga")


def test_valjaren_ligger_i_template_och_bar_ingen_knapp():
    """Utan skript ska sidan visa listan, inte en valjare som inte fungerar.

    Och formen ar den beslutade: ingen ram, ingen platta, bara texten
    och en pil.
    """
    p = SIDOR / "states.html"
    if not p.exists():
        pytest.skip("states.html saknas")
    t = p.read_text(encoding="utf-8")

    assert "<template" in t and "choose" in t, "valjaren finns inte"
    # CSS-regeln MASTE sta utanfor template - den galler nar valjaren klonats
    # in. Det ar MARKUPEN som inte far sta dar.
    utanfor = t.split("<template", 1)[0] + t.rsplit("</template>", 1)[-1]
    assert not re.search(r'class="[^"]*choose-pick', utanfor), (
        "valjarens markup star utanfor <template> - utan JavaScript renderas "
        "da en valjare som inte kan valja nagot")
    assert not re.search(r"<select", utanfor), (
        "ett <select> star utanfor <template>")

    regel = re.search(r"\.choose-pick\{([^}]*)\}", t)
    assert regel, ".choose-pick har ingen egen regel"
    kropp = regel.group(1)
    assert "border:0" in kropp.replace(" ", ""), "valjaren bar en ram"
    assert "background:none" in kropp.replace(" ", "") or \
           "background:transparent" in kropp.replace(" ", ""), "valjaren bar en platta"
