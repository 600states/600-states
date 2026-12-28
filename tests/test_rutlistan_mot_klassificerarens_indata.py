"""Grind: rutlistan sager det KLASSIFICERAREN FICK, inte bara det bygget sade.

Hette tidigare test_rutlistan_mot_frysta_manifestet och jamforde listans rader
med manifestets neutral_event_representation. Provet var ratt mot sitt
beslut och faller nu med avsikt: efter 57e0963 publiceras den texten inte alls.
PUBLIC_VIEW_SPEC 3 kraver publicistens egen text, exakt den strang som gick in
i klassificeraren. Filen bar darfor namnet pa det facit den gar till - en
grind som heter nagot annat an den provar ar den glidning halva fyndlistan
handlar om.

SKALET TILL PROVET AR OFORANDRAT. Det finns redan ett prov som jamfor listans
rader med payloaden i data_<nyckel>.js. Bada skrivs av samma bygge ur samma
varde, sa det provet fangar att de glider isar - men inte att de glider at
SAMMA hall. Laser bygget fel, blir bada utgangarna fel pa samma satt och det
provet sager fortfarande att allt stammer. Tva elever som skrivit av varandra
lamnar in lika svar; lika ar inte ratt.

FACIT ar nu tvaledat, och bada leden provas:

  listans rad N  ==  site_<nyckel>.json rad N, faltet sc
  faltet sc      ==  classifier_input/batch_*.json, neutral_source_claim
                     for SAMMA observation_id

Det andra ledet ar det som gor facit oberoende: classifier_input ar vad som
faktiskt skickades till modellen, skrivet fore klassificeringen och aldrig
rort sedan. site_json ensamt ar en utgang ur samma kedja som sidan.

ATTA PUBLICERADE DYGN SAKNAR classifier_input I ARKIVET. For dem provas bara
det forsta ledet, och vilka de ar skrivs ut av ett eget prov i stallet for att
tappas tyst. En grind som ar tyst om sina luckor ar en tyst osanning.

PAYLOADEN PROVAS MOT SAMMA FACIT, och inte mot listan. Falt 1 i tiles-listan
ar det lasrutan visar, och ett prov som bara jamfor listan med index 1 fangar
inte att faltordningen forskjutits: da flyttar bada utgangarna likadant. Mot
facit flyttar de inte.

Ordagrant, inte "innehaller": en avkortad eller omskriven mening pa sidan ar
precis det instrumentet pastar att det inte gor.

Kraver arkivet, och skippar utan det hellre an att vattnas ur. Kraver ocksa
ett bygge: i kallan star en mall, raderna finns forst efter bygget.

Skrivet av den andra parten an den som skrev bygget, enligt AGENTS.md.
"""
import html
import io
import json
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


def _statekatalog(dygn):
    return config.DATA / "08_V3_STATES" / ("STATE_" + statepaths.state_id(dygn).replace("/", "_"))


def _site_json(dygn):
    """site_<nyckel>.json: (sc-strangarna, observation_id per rad, filen)."""
    kat = _statekatalog(dygn)
    filer = sorted(kat.glob("site_*.json"))
    if not filer:
        raise FileNotFoundError(str(kat / "site_*.json"))
    s = json.load(io.open(filer[0], encoding="utf-8"))
    s = s if isinstance(s, list) else (s.get("tiles") or list(s.values())[0])
    return [r["sc"].strip() for r in s], [r["o"] for r in s], filer[0]


def _klassificerarens_indata(dygn):
    """observation_id -> neutral_source_claim ur alla batchfiler.

    Ett id som star i tva batchar med olika text ar inget att valja mellan,
    och provet stannar hellre an gissar.
    """
    kat = _statekatalog(dygn) / "classifier_input"
    filer = sorted(kat.glob("batch_*.json"))
    if not filer:
        raise FileNotFoundError(str(kat / "batch_*.json"))
    ut = {}
    for f in filer:
        rader = json.load(io.open(f, encoding="utf-8"))
        rader = rader if isinstance(rader, list) else rader.get("observations", [])
        for r in rader:
            oid, sc = r["observation_id"], r["neutral_source_claim"].strip()
            if oid in ut and ut[oid] != sc:
                raise AssertionError("%s star med tva olika texter i %s" % (oid, kat))
            ut[oid] = sc
    return ut, len(filer)


def _payload(dygn):
    nyckel = statepaths.state_id(dygn).replace("/", "_")
    js = DIST / ("data_%s.js" % nyckel)
    if not js.exists():
        return None, js
    t = js.read_text(encoding="utf-8")
    return json.loads(t.split("=", 1)[1].rstrip().rstrip(";")), js


def _avvikelser(listan, facit):
    """Vad som skiljer. Egen funktion sa kontrollprovet kan mata den.

    Jamfor stracka mot stracka och strippar ingenting: bada sidor ar redan
    strippade dar de lases. En andra strip har hade dolt att den forsta
    slutat gora sitt jobb.
    """
    if len(listan) != len(facit):
        return ["antal rader %d, facitrader %d" % (len(listan), len(facit))]
    return ["rad %d: sidan sager %r, facit sager %r" % (i + 1, a[:60], b[:60])
            for i, (a, b) in enumerate(zip(listan, facit)) if a != b]


def _sidor_med_lista():
    if not DIST.is_dir():
        return []
    return [s for s in sorted(DIST.glob("state-*.html"))
            if _dygn(s) and RAD.search(s.read_text(encoding="utf-8"))]


SIDOR = _sidor_med_lista()


@kraver_arkiv
@kraver_bygge
def test_det_finns_sidor_att_jamfora_mot_facit():
    """Utan den har raden kan proven nedan passera pa en tom mangd."""
    assert SIDOR, "ingen byggd verkssida bar en rutlista"


@kraver_arkiv
@kraver_bygge
@pytest.mark.parametrize("sida", SIDOR or [None],
                         ids=lambda s: s.name if s is not None else "")
def test_listan_sager_det_site_json_sager(sida):
    """Forsta ledet: sidans rad N ar rad N:s sc, ordagrant och i ordning."""
    if sida is None:
        pytest.skip("site/dist saknas")
    try:
        facit, _, fil = _site_json(_dygn(sida))
    except FileNotFoundError:
        pytest.skip("%s: ingen site_json i arkivet" % sida.name)
    fel = _avvikelser(_listans_texter(sida), facit)
    assert not fel, (f"{sida.name} mot {fil.name}:\n  " + "\n  ".join(fel[:10]))


@kraver_arkiv
@kraver_bygge
@pytest.mark.parametrize("sida", SIDOR or [None],
                         ids=lambda s: s.name if s is not None else "")
def test_sc_ar_det_klassificeraren_fick(sida):
    """Andra ledet, pa observation_id och aldrig pa radordning: ett id ar ett
    id, och en text som hamnat pa fel ruta ser riktig ut och ar vardelos."""
    if sida is None:
        pytest.skip("site/dist saknas")
    dygn = _dygn(sida)
    try:
        sc, oid, fil = _site_json(dygn)
        indata, antal = _klassificerarens_indata(dygn)
    except FileNotFoundError as e:
        pytest.skip("%s: saknas i arkivet (%s)" % (dygn, Path(str(e)).name))
    saknade = [o for o in oid if o not in indata]
    assert not saknade, "%s: %d observation_id saknas i classifier_input, forsta %s" % (
        fil.name, len(saknade), saknade[0])
    fel = ["%s: site_json sager %r, batchfilen sager %r" % (o, a[:60], indata[o][:60])
           for o, a in zip(oid, sc) if indata[o] != a]
    assert not fel, ("%s mot %d batchfiler:\n  " % (fil.name, antal)) + "\n  ".join(fel[:10])


@kraver_arkiv
@kraver_bygge
@pytest.mark.parametrize("sida", SIDOR or [None],
                         ids=lambda s: s.name if s is not None else "")
def test_payloadens_falt_ett_ar_samma_facit_som_listan(sida):
    """Lasrutan laser payloaden, listan byggs i HTML. De fylls pa tva skilda
    satt och far inte saga olika saker om samma ruta.

    Provet gar till facit och inte till listan, sa att en forskjutning i
    faltordningen inte kan ga obemarkt forbi: flyttar falt 1 nagon annanstans
    flyttar bada utgangarna likadant, men ingen av dem foljer med facit.

    observation_id i falt 12 provas av samma skal: det binder raden till
    facit, och utan det kan provet ovan matcha ratt text mot fel ruta.
    """
    if sida is None:
        pytest.skip("site/dist saknas")
    dygn = _dygn(sida)
    try:
        facit, oid, fil = _site_json(dygn)
    except FileNotFoundError:
        pytest.skip("%s: ingen site_json i arkivet" % dygn)
    payload, js = _payload(dygn)
    if payload is None:
        pytest.skip("%s: ingen byggd payload" % js.name)
    tiles = payload["tiles"]
    fel = _avvikelser([t[1] for t in tiles], facit)
    assert not fel, (f"{js.name} falt 1 mot {fil.name}:\n  " + "\n  ".join(fel[:10]))
    fel = _avvikelser([t[12] for t in tiles], oid)
    assert not fel, (f"{js.name} falt 12 (observation_id) mot {fil.name}:\n  "
                     + "\n  ".join(fel[:10]))


@kraver_arkiv
@kraver_bygge
def test_luckan_i_facit_sags_rakt_ut():
    """Vilka dygn som INTE kan provas mot classifier_input. Listan raknas om
    vid varje korning; en tom lista ar ocksa ett besked: kontrollen kordes."""
    utan = []
    for s in SIDOR:
        kat = _statekatalog(_dygn(s)) / "classifier_input"
        if not sorted(kat.glob("batch_*.json")):
            utan.append(s.name)
    tackta = len(SIDOR) - len(utan)
    assert tackta, (
        "inget dygn kan provas mot classifier_input - andra ledet i facit ar "
        "da oprovat overallt: " + ", ".join(utan))
    print("\nandra ledet provat pa %d av %d dygn. Utan classifier_input: %s"
          % (tackta, len(SIDOR), ", ".join(utan) or "inga"))


def test_kontrollprov_grinden_kan_falla():
    """Utan detta kan proven ovan vara kontroller som alltid passerar."""
    facit = ["Forsta observationen", "Andra observationen"]
    assert _avvikelser(list(facit), facit) == [], "far inte falla pa ratt data"
    assert _avvikelser(["Forsta observationen", "nagot annat"], facit), \
        "en rad som sager nagot annat an facit slapps igenom"
    assert _avvikelser(["Andra observationen", "Forsta observationen"], facit), \
        "omkastad ordning slapps igenom"
    assert _avvikelser(["Forsta observationen"], facit), \
        "for fa rader slapps igenom"
