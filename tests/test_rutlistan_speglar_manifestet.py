"""Grind: rutlistan pa verkssidan sager samma sak som dygnets payload.

Observationstexten gar ut TVA ganger per verkssida - en gang i listans rader
och en gang i data_<nyckel>.js, som faltet och lasrutan laser. Det ar ett
medvetet val: bada kopiorna skrivs av samma bygge ur samma payload, sa de kan
inte glida isar utan att bygget ar trasigt. "Kan inte" var ett resonemang nar
listan skrevs 2026-12-07. Ett resonemang som inte kan falla en korning ar ett
onskemal, och det har provet ar vad som gor det till ett faktum.

Fyra saker maste halla for varje rad, och ingen av dem provas i kallan:

  1. Antalet rader ar dygnets antal rutor.
  2. Radens lank pekar pa sin EGEN ruta. En lista dar rad 42 oppnar ruta 41
     ser riktig ut och ar vardelos.
  3. Rad och kolumn stammer mot rutnatets bredd. De lagras ingenstans utan
     raknas, sa en andrad bredd far inte ga obemarkt forbi.
  4. Radens text ar ORDAGRANT payloadens. Inte "innehaller", inte "liknar".

Provas pa den BYGGDA sidan, inte pa kallan. I kallan star en mall; raderna
finns bara efter bygget, och det ar den vag en besokare ser. AGENTS.md:
ett prov som laser kallkod stallar forfattarens fraga tillbaka till
forfattaren.

Skrivet av den andra parten an den som skrev bygget, enligt AGENTS.md.
"""
import html
import json
import re
import sys
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parent.parent
DIST = ROT / "site" / "dist"

sys.path.insert(0, str(ROT / "src"))
from render import COLS as RUTOR_X

kraver_bygge = pytest.mark.skipif(
    not DIST.is_dir() or not list(DIST.glob("state-*.html")),
    reason="site/dist saknas - kor python site/build.py forst")

RAD = re.compile(r'<li class="obs".*?</li>', re.S)
LANK = re.compile(r'href="#t(\d+)"')
RADKOL = re.compile(r'class="rc">row (\d+), column (\d+)<')
TEXT = re.compile(r'class="o">(.*?)</span>', re.S)


def _payload(sida):
    """data_<nyckel>.js for en verkssida, eller None om sidan saknar en."""
    m = re.match(r"state-(\d{4})-(\d{3})\.html$", sida.name)
    if not m:
        return None
    fil = DIST / ("data_%s_%s.js" % (m.group(1), m.group(2)))
    if not fil.exists():
        return None
    s = fil.read_text(encoding="utf-8")
    return json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))


def _brott(html_text, tiles):
    """Vad som INTE stammer. Tom lista = listan speglar payloaden.

    Egen funktion for att kontrollprovet nedan ska kunna mata den med en
    konstruerad sida. En grind som bara kan provas mot riktig data gar inte
    att visa att den kan falla.
    """
    rader = RAD.findall(html_text)
    fel = []
    if len(rader) != len(tiles):
        fel.append("antal rader %d, rutor %d" % (len(rader), len(tiles)))
        return fel
    for i, rad in enumerate(rader):
        n = i + 1
        m = LANK.search(rad)
        if not m or int(m.group(1)) != n:
            fel.append("rad %d: lanken pekar pa %s" % (n, m.group(1) if m else "ingenting"))
            continue
        rk = RADKOL.search(rad)
        vantad = ((n - 1) // RUTOR_X + 1, (n - 1) % RUTOR_X + 1)
        if not rk or (int(rk.group(1)), int(rk.group(2))) != vantad:
            fel.append("rad %d: rad/kolumn %s, vantade %s"
                       % (n, rk.groups() if rk else "saknas", vantad))
            continue
        t = TEXT.search(rad)
        if not t or html.unescape(t.group(1)).strip() != tiles[i][1].strip():
            fel.append("rad %d: texten ar inte payloadens" % n)
    return fel


def _sidor_med_lista():
    ut = []
    for sida in sorted(DIST.glob("state-*.html")):
        d = _payload(sida)
        if d is None:
            continue
        h = sida.read_text(encoding="utf-8")
        if RAD.search(h):
            ut.append((sida, h, d["tiles"]))
    return ut


@kraver_bygge
def test_det_finns_sidor_med_rutlista_att_prova():
    """Utan den har raden kan provet nedan passera pa en tom mangd."""
    assert _sidor_med_lista(), "ingen byggd verkssida bar en rutlista"


@kraver_bygge
@pytest.mark.parametrize("sida,h,tiles", _sidor_med_lista() or [(None, None, None)],
                         ids=lambda v: v.name if isinstance(v, Path) else "")
def test_rutlistan_speglar_payloaden(sida, h, tiles):
    if sida is None:
        pytest.skip("site/dist saknas")
    fel = _brott(h, tiles)
    assert not fel, ("%s: listan och payloaden sager olika saker\n  %s"
                     % (sida.name, "\n  ".join(fel[:10])))


def test_kontrollprov_grinden_kan_falla():
    """Utan detta kan provet ovan vara en kontroll som alltid passerar.

    Tre konstruerade fel, ett per sak provet pastar sig vakta.
    """
    tiles = [["#000000", "Forsta observationen"], ["#111111", "Andra observationen"]]

    def rad(n, rad_nr, kol, text):
        return ('<li class="obs"><a href="#t%d"><span class="n">%d</span>'
                '<span class="rc">row %d, column %d</span>'
                '<span class="o">%s</span></a></li>' % (n, n, rad_nr, kol, text))

    ratt = rad(1, 1, 1, tiles[0][1]) + rad(2, 1, 2, tiles[1][1])
    assert _brott(ratt, tiles) == [], "kontrollprovet far inte falla pa ratt data"

    fel_lank = rad(1, 1, 1, tiles[0][1]) + rad(1, 1, 2, tiles[1][1])
    assert _brott(fel_lank, tiles), "en rad som pekar pa fel ruta slapps igenom"

    fel_rk = rad(1, 1, 1, tiles[0][1]) + rad(2, 9, 9, tiles[1][1])
    assert _brott(fel_rk, tiles), "fel rad/kolumn slapps igenom"

    fel_text = rad(1, 1, 1, tiles[0][1]) + rad(2, 1, 2, "nagot annat")
    assert _brott(fel_text, tiles), "en rad med fel text slapps igenom"

    assert _brott(rad(1, 1, 1, tiles[0][1]), tiles), "fel antal rader slapps igenom"
