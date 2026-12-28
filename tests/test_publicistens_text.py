"""Grind: sidan visar publicistens egen text, aldrig var egen sammanfattning.

PUBLIC_VIEW_SPEC 3, beslut 2026-09-07: en ruta visar den strang som gick in i
klassificeraren, och var genererade sammanfattning av nyheten publiceras inte.
Sidan visade sammanfattningen fram till 57e0963.

FYRA KRAV PROVAS HAR. Det femte och sjatte - att rutlistans och lasrutans text
ar klassificerarens indata - star i test_rutlistan_mot_klassificerarens_indata.

  1. Ingen byggd HTML- eller JS-fil under site/dist bar
     neutral_event_representation. Provet gar till det FRYSTA manifestet for
     varje dygn och soker dess egna 600 strangar i dygnets egna byggda filer,
     och alla dygns strangar i de gemensamma filerna.

     OMFATTNINGEN AR MEDVETET VALD och star har for att den inte ska behova
     gissas: ett dygns sammanfattning soks i det dygnets sida och payload plus
     de filer alla dygn delar. Korsprodukten - varje dygns strangar mot varje
     dygns filer - ar 16 000 x 65 sokningar over en megabyte styck och tar
     minuter. Den smalare mangden tacker varje vag en strang kan ta fran
     manifestet till en publicerad fil, for bygget skriver aldrig ett dygns
     varden till ett annat dygns fil.

  3. Etiketten over rutans text sager strangens harkomst. Vad PYTHON kan na
     provas har: att faltet cs bara bar de tre varden etiketten kan oversatta,
     att det finns rutor av det ovanligaste slaget sa att gloss-vagen inte ar
     tom, och att den statiska etiketten i sidan inte ar den gamla.

     SJALVA OVERSATTNINGEN GOR field.js, OCH DEN PROVAS INTE HAR. Sviten har
     ingen JS-motor, och ett prov som laser field.js kallkod efter stranga
     'Headline' stallar forfattarens fraga tillbaka till forfattaren - AGENTS
     .md. Den vagen ar uppmatt i en webblasare i stallet, och matningen star i
     rapporten. Att gora den till en grind kraver en JS-korning i sviten, och
     det ar ett beslut, inte en detalj.

  5. Kolumnrubrikerna star i samma spalter som raderna. Spaltmatten raknas inte
     ur CSS-kallan rad for rad utan ur en kaskad: rubrikens span ligger INUTI
     details.tiles och traffas darfor av bade .tiles .x och .obs-head .x. Det
     ar den overlappningen felet bor i, och ett prov som laser en regel i taget
     ser den inte.

     AUKTORITETEN AR WEBBLASAREN, inte det har provet. Kaskaden harunder ar en
     modell av de selektorer som bestammer spalterna, och den ar provad mot en
     riktig rendering en gang; se rapporten. En modell som sager att det star
     ratt nar det star fel ar varre an ingen modell, sa den provar OCKSA i
     det smala laget, dar media-blocket lagger om raderna.

     MODELLEN LASER MEDIEFRAGAN och antar den inte. Ett @media-block ar inte
     samma sak som ett smalt lage: en fraga om min-width galler i det BREDA
     laget, och en om prefers-color-scheme i bada. Ett prov som ger varje
     media-block till det smala laget skulle lasa en sadan regel som ett fel
     som inte finns, eller dolja ett som finns. Darfor galler harunder bara
     max-width, och ett eget prov faller om sidan bar en fraga av annat slag
     - da ar modellen for trubbig och ska skrivas om, inte tanjas.

  6. PUBLIC_VIEW_SPEC 0: bilden och manifestet ar byteidentiska fore och efter
     bygget. Jamforelsen ar sha256 mot arkivets egen fil, aldrig filstorlek:
     tva filer av samma langd kan skilja sig i varje byte.

2026/357 har inget verk och ingen lasruta. Den hoppas over genom att proven
valjer sidor som BAR en rutlista, inte genom att nagot undantas vid namn.

Skrivet av den andra parten an den som skrev bygget, enligt AGENTS.md.
"""
import csv
import hashlib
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

SIDA = re.compile(r"state-(\d{4})-(\d{3})\.html$")
STIL = re.compile(r"<style[^>]*>(.*?)</style>", re.S)
GEMENSAMMA = ("index.html", "states.html", "labs.html", "data.js", "field.js")

kraver_bygge = pytest.mark.skipif(
    not DIST.is_dir() or not list(DIST.glob("state-*.html")),
    reason="site/dist saknas - kor python site/build.py forst")


def _dygn(namn):
    m = SIDA.search(namn)
    if not m:
        return None
    from datetime import date, timedelta
    d = date(int(m.group(1)), 1, 1) + timedelta(days=int(m.group(2)) - 1)
    return d.strftime("%Y%m%d")


def _byggda_dygn():
    """(dygn, sida, payloadfil) for varje byggd verkssida som bar ett falt.

    En sida utan falt - 2026/357 - har ingen ruta att visa text i och kommer
    inte med. Urvalet star pa innehall och inte pa en lista med undantag.
    """
    ut = []
    if not DIST.is_dir():
        return ut
    for s in sorted(DIST.glob("state-*.html")):
        dg = _dygn(s.name)
        if not dg or 'id="fieldcv"' not in s.read_text(encoding="utf-8"):
            continue
        js = DIST / ("data_%s_%s.js" % (dg[:4], statepaths.state_id(dg).split("/")[1]))
        ut.append((dg, s, js if js.exists() else None))
    return ut


def _payload(js):
    t = js.read_text(encoding="utf-8")
    return json.loads(t.split("=", 1)[1].rstrip().rstrip(";"))


def _sammanfattningar(dygn):
    """Dygnets 600 neutral_event_representation ur det frysta manifestet."""
    man = statepaths.frozen(statepaths.emotion_manifest(config.DATA, dygn))
    with open(man, encoding="utf-8-sig", newline="") as f:
        return [r["neutral_event_representation"].strip()
                for r in csv.DictReader(f)], man


def _traffar(strangar, text):
    """Vilka av strangarna som star i texten. Tomma strangar raknas inte:
    en tom strang finns i allt och hade gjort provet till brus."""
    return [s for s in strangar if s and s in text]


DYGN = _byggda_dygn()
IDS = [d for d, _, _ in DYGN]


@kraver_bygge
def test_det_finns_byggda_sidor_att_prova():
    """Utan den har raden kan allt harunder passera pa en tom mangd."""
    assert DYGN, "ingen byggd verkssida med falt - proven provar ingenting"
    assert all(js is not None for _, _, js in DYGN), \
        "en verkssida med falt saknar sin payloadfil: " + \
        ", ".join(d for d, _, js in DYGN if js is None)


# ---------- 1. sammanfattningen publiceras inte ----------

@kraver_arkiv
@kraver_bygge
@pytest.mark.parametrize("dygn", IDS or [None])
def test_dygnets_sammanfattning_star_inte_i_dygnets_byggda_filer(dygn):
    if dygn is None:
        pytest.skip("inget bygge")
    sida, js = next((s, j) for d, s, j in DYGN if d == dygn)
    try:
        facit, man = _sammanfattningar(dygn)
    except FileNotFoundError:
        pytest.skip("%s: inget fryst emotionsmanifest i arkivet" % dygn)
    brott = []
    for fil in (sida, js):
        t = fil.read_text(encoding="utf-8")
        tr = _traffar(facit, t)
        if tr:
            brott.append("%s bar %d av %d sammanfattningar ur %s, forsta: %r"
                         % (fil.name, len(tr), len(facit), man.name, tr[0][:80]))
    assert not brott, "\n  ".join(brott)


@kraver_arkiv
@kraver_bygge
def test_ingen_sammanfattning_star_i_sidans_gemensamma_filer():
    """Index, verkslista, labb och de tva skripten laser alla dygn."""
    alla = []
    for dygn in IDS:
        try:
            facit, _ = _sammanfattningar(dygn)
        except FileNotFoundError:
            continue
        alla.extend(facit)
    if not alla:
        pytest.skip("inget fryst manifest i arkivet")
    brott = []
    for namn in GEMENSAMMA:
        p = DIST / namn
        if not p.exists():
            continue
        tr = _traffar(alla, p.read_text(encoding="utf-8"))
        if tr:
            brott.append("%s bar %d sammanfattningar, forsta: %r"
                         % (namn, len(tr), tr[0][:80]))
    assert not brott, "\n  ".join(brott)


@kraver_arkiv
@kraver_bygge
def test_kontrollprov_sokningen_hittar_det_som_faktiskt_star_dar():
    """Tomt resultat ovan betyder antingen 'star inte dar' eller 'provet soker
    fel'. Bara ett prov skiljer dem at: sok efter nagot som MASTE finnas.

    Rutans publicerade text star i payloaden, i samma form som
    sammanfattningarna soks. Hittas inte den ar instrumentet trasigt och
    tystnaden ovan sager ingenting.
    """
    dygn, sida, js = DYGN[0]
    tiles = _payload(js)["tiles"]
    publicerade = [t[1] for t in tiles]
    assert _traffar(publicerade, js.read_text(encoding="utf-8")), \
        "soket hittar inte ens rutornas egen text i payloaden"
    assert _traffar(publicerade[:50], sida.read_text(encoding="utf-8")), \
        "soket hittar inte rutlistans text i sidan"


# ---------- 3. etiketten och harkomsten ----------

KANDA_CS = {"P", "S", "U"}
ETIKETTER = {"Headline", "URL text", "Page title"}


@kraver_bygge
@pytest.mark.parametrize("dygn", IDS or [None])
def test_harkomsten_bar_bara_varden_etiketten_kan_oversatta(dygn):
    """Ett okant varde ger etiketten 'Source text' - alltsa ingen losmening,
    men inte heller den harkomst radens varde har. Dyker ett fjarde varde upp
    ar det en matning som ska synas, inte tystas."""
    if dygn is None:
        pytest.skip("inget bygge")
    js = next(j for d, _, j in DYGN if d == dygn)
    okanda = sorted({t[11] for t in _payload(js)["tiles"]} - KANDA_CS)
    assert not okanda, "%s bar harkomstvarden etiketten inte kanner: %s" % (
        js.name, okanda)


@kraver_bygge
def test_den_overifierade_sidtiteln_finns_och_forbehallet_kan_inte_tappas_tyst():
    """Glossen 'unverified' ar hela skillnaden mellan en hamtad sidtitel och en
    publicerad rubrik. Om ingen ruta nagonsin bar U ar den vagen otestad overallt
    och forbehallet kan forsvinna utan att nagot sager till."""
    antal = {}
    for _, _, js in DYGN:
        for t in _payload(js)["tiles"]:
            antal[t[11]] = antal.get(t[11], 0) + 1
    assert antal.get("U"), (
        "ingen byggd ruta bar den overifierade sidtiteln - forbehallet ar da "
        "oprovat i varje dygn pa sidan: " + repr(antal))


@kraver_bygge
@pytest.mark.parametrize("dygn", IDS or [None])
def test_sidans_egen_etikett_ar_en_harkomst_och_inte_den_gamla_raden(dygn):
    """Den statiska etiketten star i sidan innan field.js har kort. Den far
    inte vara den gamla 'Evidence', som bar bevisnivan under samma ord som
    kallsidans hash - omdopningen 2026-12-03 tog bort just den glidningen."""
    if dygn is None:
        pytest.skip("inget bygge")
    sida = next(s for d, s, _ in DYGN if d == dygn)
    h = sida.read_text(encoding="utf-8")
    m = re.search(r'<dt class="claim-dt">(.*?)</dt>', h)
    assert m, "%s saknar etiketten over rutans text" % sida.name
    assert m.group(1).strip() in ETIKETTER, \
        "%s: etiketten %r ar ingen harkomst" % (sida.name, m.group(1))
    assert "Source hash" in h, "%s tappade raden for kallsidans hash" % sida.name


# ---------- 5. rubrikerna star over sina spalter ----------

ROLLER = ("n", "rc", "o", "rg")
BEHALLARE = ("grid-template-columns", "gap", "font-size")
SPANN = ("grid-column", "text-align")


def _regler(css):
    """(media, selektor, deklarationer) for varje regel, i kallordning.

    media ar None pa toppniva och fragan inom parentes i ett @media-block.
    Kommentarer tas bort forst: en selektor i en kommentar ar ingen selektor.
    """
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    ut, media, huvud, i = [], None, [], 0
    # Klammerrakning, inte en regex. Ett @media-block INNEHALLER klamrar, sa
    # ett monster som slutar vid forsta } laser blocket som en vanlig regel och
    # ger alla dess deklarationer till toppnivan - precis det fel som gor att
    # ett smalt lage inte gar att skilja fran ett brett.
    while i < len(css):
        c = css[i]
        if c == "{":
            namn = "".join(huvud).strip()
            huvud = []
            if namn.startswith("@media"):
                media = namn
                i += 1
                continue
            j, djup = i + 1, 1
            while j < len(css) and djup:
                djup += (css[j] == "{") - (css[j] == "}")
                j += 1
            d = {}
            for bit in css[i + 1:j - 1].split(";"):
                if ":" in bit:
                    k, v = bit.split(":", 1)
                    d[k.strip()] = v.strip()
            if not namn.startswith("@"):
                for s in namn.split(","):
                    ut.append((media, s.strip(), d))
            i = j
            continue
        if c == "}":
            media, huvud = None, []
        else:
            huvud.append(c)
        i += 1
    return ut


SMAL_FRAGA = re.compile(r"\(\s*max-width\s*:", re.I)


def _galler_smalt(media):
    """Om ett @media-blocks regler ska raknas med i det smala laget.

    Bara max-width. En min-width-fraga galler i det breda laget och en om
    prefers-color-scheme i bada, sa att ge dem till det smala laget vore att
    hitta pa ett fel eller dolja ett.
    """
    return bool(SMAL_FRAGA.search(media or ""))


def _berakna(regler, klasser, smalt):
    """Vardet varje egenskap far for ett element med dessa klasser.

    Modellerar kaskaden for de selektorer som bestammer spalterna: hogre
    specificitet vinner, lika specificitet avgors av kallordningen. I det
    smala laget galler ocksa media-blockens regler, och de star SENARE i
    kallan - det ar precis darfor en regel skriven efter blocket kan sla
    tillbaka det.
    """
    ut = {}
    for ordning, (media, sel, d) in enumerate(regler):
        if media and not (smalt and _galler_smalt(media)):
            continue
        delar = [p for p in sel.replace(">", " ").split() if p]
        # En del ar antingen .klass eller ett elementnamn. Bada star i
        # mangden: raden ar ett <a>, och utan typselektorn matchas .tiles a
        # inte alls - da ser provet inga spalter pa raden och jamfor mot None.
        if not delar or not all(p.lstrip(".") in klasser for p in delar):
            continue
        spec = len(delar)
        for k, v in d.items():
            gammal = ut.get(k)
            if gammal is None or spec >= gammal[0]:
                ut[k] = (spec, v, ordning)
    return {k: v[1] for k, v in ut.items()}


@kraver_bygge
@pytest.mark.parametrize("dygn", IDS or [None])
@pytest.mark.parametrize("smalt", [False, True], ids=["brett", "smalt"])
def test_rubrikraden_star_i_samma_spalter_som_raderna(dygn, smalt):
    if dygn is None:
        pytest.skip("inget bygge")
    sida = next(s for d, s, _ in DYGN if d == dygn)
    stil = STIL.search(sida.read_text(encoding="utf-8"))
    assert stil, "%s har ingen stilmall att rakna pa" % sida.name
    regler = _regler(stil.group(1))

    # Raden ar ett <a> inuti li.obs i details.tiles. Rubriken ar .obs-head,
    # som OCKSA ligger inuti .tiles och darfor traffas av bada familjerna.
    radv = _berakna(regler, {"tiles", "obs", "a"}, smalt)
    rubrik = _berakna(regler, {"tiles", "obs-head"}, smalt)
    assert radv, "hittar ingen regel for radens behallare"
    assert rubrik, "hittar ingen regel for rubrikraden"

    fel = []
    for k in BEHALLARE:
        a, b = radv.get(k), rubrik.get(k)
        if a != b:
            fel.append("behallaren: %s ar %r pa raden och %r pa rubriken" % (k, a, b))
    for roll in ROLLER:
        r = _berakna(regler, {"tiles", "obs", "a", roll}, smalt)
        h = _berakna(regler, {"tiles", "obs-head", roll}, smalt)
        for k in SPANN:
            if r.get(k) != h.get(k):
                fel.append("spalten %s: %s ar %r pa raden och %r pa rubriken"
                           % (roll, k, r.get(k), h.get(k)))
    assert not fel, "%s i %s lage:\n  %s" % (
        sida.name, "smalt" if smalt else "brett", "\n  ".join(fel))


@kraver_bygge
@pytest.mark.parametrize("dygn", IDS or [None])
def test_sidans_mediefragor_ar_av_det_slag_modellen_kan_lasa(dygn):
    """Modellen kanner ett enda slags fraga: max-width. Bar sidan en annan -
    min-width, prefers-color-scheme, print - sager provet ovan nagot om ett
    lage det inte har modellerat, och tystnaden dar ar inte ett besked.

    Provet faller alltsa pa en fraga det inte kanner. Det ar meningen: da ska
    modellen skrivas om efter sidan, inte sidan hallas tillbaka av modellen.
    """
    if dygn is None:
        pytest.skip("inget bygge")
    sida = next(s for d, s, _ in DYGN if d == dygn)
    stil = STIL.search(sida.read_text(encoding="utf-8"))
    assert stil, "%s har ingen stilmall att rakna pa" % sida.name
    fragor = {m.strip() for m in re.findall(r"@media[^{]*", stil.group(1))}
    okanda = sorted(f for f in fragor if not _galler_smalt(f))
    assert not okanda, "%s bar mediefragor modellen inte kan lasa: %s" % (
        sida.name, okanda)


def test_kontrollprov_spaltjamforelsen_kan_falla():
    """En kaskadmodell som alltid ger lika ar ingen kontroll."""
    css = (".tiles a{grid-template-columns:3.5em 1fr}"
           ".tiles .rg{text-align:left}"
           "@media (max-width:860px){.tiles .rg{text-align:left}}"
           ".obs-head{grid-template-columns:3.5em 1fr}"
           ".obs-head .rg{text-align:right}")
    regler = _regler(css)
    rad = _berakna(regler, {"tiles", "obs", "a", "rg"}, True)
    rubrik = _berakna(regler, {"tiles", "obs-head", "rg"}, True)
    assert rad.get("text-align") == "left"
    assert rubrik.get("text-align") == "right", \
        "modellen later en regel efter media-blocket forsvinna"
    assert rad.get("text-align") != rubrik.get("text-align"), \
        "modellen ser ingen skillnad dar det finns en"


def test_kontrollprov_bara_max_width_raknas_som_smalt():
    """Att slappa in fel fraga ger ett pahittat fel eller doljer ett riktigt."""
    assert _galler_smalt("@media (max-width:860px)")
    assert _galler_smalt("@media screen and (max-width: 860px)")
    assert not _galler_smalt("@media (min-width:861px)")
    assert not _galler_smalt("@media (prefers-color-scheme: dark)")
    assert not _galler_smalt("@media print")
    assert not _galler_smalt(None)

    # Och att skillnaden syns i kaskaden, inte bara i funktionen: en regel i
    # ett min-width-block far inte vinna over toppnivan i det smala laget.
    css = (".tiles .rg{text-align:left}"
           "@media (min-width:861px){.tiles .rg{text-align:right}}")
    r = _berakna(_regler(css), {"tiles", "obs", "a", "rg"}, True)
    assert r.get("text-align") == "left", \
        "en min-width-regel raknas som smal och ger ett fel som inte finns"


# ---------- 6. bilden och manifestet ar oforandrade ----------

def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bit in iter(lambda: f.read(1 << 20), b""):
            h.update(bit)
    return h.hexdigest()


@kraver_arkiv
@kraver_bygge
@pytest.mark.parametrize("dygn", IDS or [None])
def test_publicerade_filer_ar_byteidentiska_med_arkivets(dygn):
    """Bygget kopierar, det skriver inte om. Jamforelsen ar sha256 och inte
    storlek: tva filer av samma langd kan skilja sig i varje byte."""
    if dygn is None:
        pytest.skip("inget bygge")
    sid = statepaths.state_id(dygn).replace("/", "-")
    kat = DIST / "evidence" / sid
    arkiv = config.DATA / "08_V3_STATES" / ("STATE_" + sid.replace("-", "_"))
    if not kat.is_dir() or not arkiv.is_dir():
        pytest.skip("%s: inget publicerat bevis eller ingen arkivkatalog" % dygn)
    provade, fel = 0, []
    for p in sorted(kat.iterdir()):
        k = arkiv / p.name
        if not k.exists():
            continue              # nycklar och annat som inte kommer ur dygnet
        provade += 1
        if _sha(p) != _sha(k):
            fel.append(p.name)
    assert provade, "%s: ingen publicerad fil har en motsvarighet i arkivet" % dygn
    assert not fel, "%s: publicerad kopia skiljer sig fran arkivets: %s" % (
        dygn, ", ".join(fel))


@kraver_arkiv
@kraver_bygge
@pytest.mark.parametrize("dygn", IDS or [None])
def test_den_publicerade_bilden_ar_byteidentisk_med_arkivets(dygn):
    if dygn is None:
        pytest.skip("inget bygge")
    sid = statepaths.state_id(dygn).replace("/", "_")
    arkiv = config.DATA / "08_V3_STATES" / ("STATE_" + sid)
    kallor = sorted(arkiv.glob("*_CONSENSUS.png"))
    bilder = sorted(DIST.glob("img/state_%s.png" % sid)) or \
        sorted(DIST.glob("img/state_%s.png" % sid.split("_")[1]))
    if not kallor or not bilder:
        pytest.skip("%s: ingen bild att jamfora" % dygn)
    assert _sha(bilder[0]) == _sha(kallor[0]), (
        "%s: %s skiljer sig fran arkivets %s" % (dygn, bilder[0].name, kallor[0].name))
