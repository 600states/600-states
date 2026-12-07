"""Grind: rutlistan pa sidan sager det MANIFESTET sager, inte bara det bygget sade.

Det finns redan ett prov som jamfor listans rader med payloaden i
data_<nyckel>.js. Bada skrivs av samma bygge ur samma varde, sa det provet
fangar att de glider isar - men inte att de glider at SAMMA hall. Laser bygget
fel i manifestet, eller forvanskar texten pa vagen, blir bada utgangarna fel
pa samma satt och det provet sager fortfarande att allt stammer. Tva elever
som skrivit av varandra lamnar in lika svar; lika ar inte ratt.

Det har provet gar till facit. Det laser dygnets FRYSTA emotionsmanifest ur
arkivet och kraver att listans rad N bar rad N:s neutral_event_representation,
ordagrant och i samma ordning.

Varfor ordagrant och inte "innehaller": en avkortad eller omskriven mening pa
sidan ar precis det instrumentet pastar att det inte gor. Kedjan
nyhet -> observation -> emotion -> farg far inte tappa ett led i visningen.

Kraver arkivet, och skippar utan det hellre an att vattnas ur till att prova
nagot annat - samma linje som instrumentgrinden. Kraver ocksa ett bygge: i
kallan star en mall, raderna finns forst efter bygget.

Manifestet slas upp genom statepaths.frozen(), aldrig genom en egen glob.
AGENTS.md: stegen som LASER en fardig dag gar den vagen, och den sager ifran
nar den byter fil i stallet for att tyst ta nagon annan version.

Skrivet av den andra parten an den som skrev bygget, enligt AGENTS.md.
"""
import csv
import html
import re
import sys
from pathlib import Path

import pytest

from conftest import kraver_arkiv

ROT = Path(__file__).resolve().parent.parent
DIST = ROT / "site" / "dist"

sys.path.insert(0, str(ROT / "src"))
sys.path.insert(0, str(ROT))
import config
import statepaths

RAD = re.compile(r'<li class="obs".*?</li>', re.S)
TEXT = re.compile(r'class="o">(.*?)</span>', re.S)
SIDA = re.compile(r"state-(\d{4})-(\d{3})\.html$")

kraver_bygge = pytest.mark.skipif(
    not DIST.is_dir() or not list(DIST.glob("state-*.html")),
    reason="site/dist saknas - kor python site/build.py forst")


def _dygn(sida):
    """YYYYMMDD for en verkssida, eller None om filnamnet inte ar en sadan."""
    m = SIDA.search(sida.name)
    if not m:
        return None
    from datetime import date, timedelta
    d = date(int(m.group(1)), 1, 1) + timedelta(days=int(m.group(2)) - 1)
    return d.strftime("%Y%m%d")


def _listans_texter(sida):
    h = sida.read_text(encoding="utf-8")
    ut = []
    for rad in RAD.findall(h):
        t = TEXT.search(rad)
        ut.append(html.unescape(t.group(1)).strip() if t else None)
    return ut


def _manifestets_texter(dygn):
    man = statepaths.frozen(statepaths.emotion_manifest(config.DATA, dygn))
    with open(man, encoding="utf-8-sig", newline="") as f:
        return [r["neutral_event_representation"].strip() for r in csv.DictReader(f)], man


def _avvikelser(listan, facit):
    """Vad som skiljer. Egen funktion sa kontrollprovet kan mata den.

    Jamfor stracka mot stracka och strippar ingenting: bada sidor ar redan
    strippade dar de lases. En andra strip har hade dolt att den forsta
    slutat gora sitt jobb.
    """
    if len(listan) != len(facit):
        return ["antal rader %d, manifestrader %d" % (len(listan), len(facit))]
    return ["rad %d: sidan sager nagot annat an manifestet" % (i + 1)
            for i, (a, b) in enumerate(zip(listan, facit)) if a != b]


def _sidor_med_lista():
    if not DIST.is_dir():
        return []
    return [s for s in sorted(DIST.glob("state-*.html"))
            if _dygn(s) and RAD.search(s.read_text(encoding="utf-8"))]


@kraver_arkiv
@kraver_bygge
def test_det_finns_sidor_att_jamfora_mot_manifestet():
    """Utan den har raden kan provet nedan passera pa en tom mangd."""
    assert _sidor_med_lista(), "ingen byggd verkssida bar en rutlista"


@kraver_arkiv
@kraver_bygge
@pytest.mark.parametrize("sida", _sidor_med_lista() or [None],
                         ids=lambda s: s.name if s is not None else "")
def test_listan_sager_det_manifestet_sager(sida):
    if sida is None:
        pytest.skip("site/dist saknas")
    dygn = _dygn(sida)
    try:
        facit, man = _manifestets_texter(dygn)
    except FileNotFoundError:
        pytest.skip("%s: inget fryst emotionsmanifest i arkivet" % dygn)
    fel = _avvikelser(_listans_texter(sida), facit)
    assert not fel, (f"{sida.name} mot {man.name}:\n  " + "\n  ".join(fel[:10]))


def test_kontrollprov_grinden_kan_falla():
    """Utan detta kan provet ovan vara en kontroll som alltid passerar."""
    facit = ["Forsta observationen", "Andra observationen"]
    assert _avvikelser(list(facit), facit) == [], "far inte falla pa ratt data"
    assert _avvikelser(["Forsta observationen", "nagot annat"], facit), \
        "en rad som sager nagot annat an manifestet slapps igenom"
    assert _avvikelser(["Andra observationen", "Forsta observationen"], facit), \
        "omkastad ordning slapps igenom"
    assert _avvikelser(["Forsta observationen"], facit), \
        "for fa rader slapps igenom"
