"""Claims gate i kod: den tillbakadragna formuleringen far inte sta kvar pa sajten.

MESSAGE_BANK avsnitt 0.1 ar listan over formuleringar som aldrig far anvandas.
Listan har hittills bott i ett dokument, och ETT DOKUMENT KAN INTE FALLA EN
KORNING. Den 2026-11-28 drogs "the series opens on 1 December 2026" tillbaka,
rattelsen gjordes i site/index.html - och samma pastaende stod kvar pa tre
stallen till. Ingenting markte det. Darfor detta test.

SKALET TILL ATT PASTAENDET AR TILLBAKADRAGET: sidan kan inte visa dag ettens
verk den 1 december. step_site grindar pa gate_forankrad_stampel, som kraver
minst en Bitcoin-attestering, och forankringen tog ett dygn i provet. Verket
OBSERVERAS den 1:a och PUBLICERAS den 2:a. "Opens" ar det enda ordet pa sajten
som kan lasas som ett lofte om nagot synligt den dagen.

TVA SATT ATT GOMMA SIG, och bada star i den har filen:

  1. mailto-kroppen ar procentkodad. "series%20opens%20on%201%20December" ar
     osynlig for ett vanligt grep efter "series opens". Den forsta matningen
     den 2026-11-28 missade just den raden.
  2. HTML-entiteter och radbrytningar bryter en mening mitt itu.

Texten normaliseras darfor fore provningen: procentavkodning, entiteter,
gemener, blanksteg hopdragna. Att normaliseringen verkligen behovs provas av
ett eget test langst ner - utan det vore det har ett grep som pastar sig vara
en grind.

VAD TESTET INTE AR: det ar inte hela claims gate. Det provar EN rad ur 0.1,
den som ar en ordagrann formulering och darfor maskinprovbar. Rader som
"sag inte att urvalet sanker bevisgraden" ar pastaenden om varlden och kan
inte provas har. MONSTER nedan vaxer med en rad per tillbakadragen
formulering som ar ett ord, inte ett resonemang.

VARFOR OCKSA site/dist: dist ar det som laddas upp. Kallan kan vara rattad och
dist bara gammalt bygge - da star pastaendet kvar for lasaren. dist ligger
utanfor git och saknas i en farsk klon; da hoppas den delen over.
"""
import html as htmllib
import re
import sys
from pathlib import Path
from urllib.parse import unquote

import pytest

ROT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROT / "src"))
sys.path.insert(0, str(ROT))

KALLAN = ROT / "site"
DIST = KALLAN / "dist"
BOKEN = ROT / "tools" / "bygg_bok.py"

# En rad per tillbakadragen formulering ur MESSAGE_BANK 0.1. Skalet star i
# docstringen ovan och i 0.1; har star bara det som kan falla.
MONSTER = (
    ("series opens",
     'MESSAGE_BANK 0.1, 2026-11-28: "the canonical series opens on ..." - '
     'serien BORJAR den 1 december, men ingenting blir synligt da. '
     'Skriv "begins", eller sag "observed".'),
    (r"opens on 1 december",
     'MESSAGE_BANK 0.1, 2026-11-28: samma pastaende, aven i mailto-kroppen. '
     'Sag ingenting om vad dagen ger - skriv "Write to the archive".'),
    (r"\bopens 1 december",
     'MESSAGE_BANK 0.1, 2026-11-28: "Opens 1 December 2026" - skriv "Begins".'),
    (r"the 335th will\b",
     'MESSAGE_BANK 0.1, 2026-11-28: "The 335th will" lovar kanoniskt medlemskap. '
     'Golvet ar 90 % och utfallet UNQUALIFIED finns; dag ettens egen sida bar den '
     'grenen. Skriv "The 335th is the first that can be".'),

    # --- 2026-11-30 / 12-01: A54 och nedrakningen ----------------------
    # Samma sjukdom som raderna ovan: ett pastaende om utfallet av en
    # grind som inte har kort, eller om en mekanism som inte finns.
    ("materially distinct",
     'MESSAGE_BANK 0.1, 2026-11-30 (A54): materialiteten mats LEXIKALT - '
     'ordoverlapp, Jaccard 0,25. Det frysta protokollet kraver ett angivet '
     'skal per DISTINCT, och det finns inte. Skriv "600 distinct '
     'observations" och forklara mattet i samma region.'),
    ("the same information state is not",
     'MESSAGE_BANK 0.1, 2026-11-30 (A54): meningen beskriver en MEKANISM, '
     'och det ar den en granskare citerar. Skriv "Near-identical wording '
     'is not." Termen far sta kvar dar den FORKLARAS.'),
    ("qualifying information states",
     'MESSAGE_BANK 0.1, 2026-12-01 (A54): termen forsvann fran metodraden '
     'och far inte ligga kvar odefinierad. Skriv "qualifying observations".'),
    ("until the first state",
     'MESSAGE_BANK 0.1, 2026-12-01: en nedrakning till "the first State" '
     'lovar utfallet av en grind som inte har kort. CANONICAL avgors av '
     'dygnet, golvet ar 90 %, och 2026/334 landade pa 93,3 %. '
     'Skriv "until the first observation day".'),
    ("before the first state",
     'MESSAGE_BANK 0.1, 2026-12-01: samma pastaende i #first-raknaren och i '
     'mailto-kropparna, dar det dessutom ar procentkodat. '
     'Skriv "before the first observation day", eller ingenting alls.'),
    ("the first state, 2026/335",
     'MESSAGE_BANK 0.1, 2026-12-01: samma pastaende i klartext, utan '
     'nedrakning. Skriv "2026/335 is observed on ... Whether it becomes a '
     'State is decided by the day itself."'),
    ("opening notice",
     'MESSAGE_BANK 0.1, 2026-12-01: "Get the opening notice" ar sant tills forsta '
     'verket ar ute och osant dagen efter. Samma form som nedrakningen, och den '
     'ersatte ett annat utgaende pastaende pa index.html rad 624 sa sent som '
     '2026-11-30. Skriv "Write to the archive" - en adress gar aldrig ut. '
     'Galler aven mailto-amnet och brodtexten, dar frasen ar procentkodad.'),
    (">the first state<",
     'MESSAGE_BANK 0.1, 2026-12-01: aven som ren etikett - en navlank som '
     'heter "The first State" pastar att det finns en. Skriv "Day one".'),

    # --- 2026-12-06: boken in i grinden ---------------------------
    ("published the same day",
     'MESSAGE_BANK 0.1: "its manifest hashed and published the same day" '
     '- manifestet fryses och hashas NAR DYGNET STANGT, och ingenting '
     'publiceras dagligen. Samma pastaende togs bort fran sajten '
     '2026-11-22, FYND 018. Skriv "rendered deterministically from the '
     'frozen manifest. The same manifest always gives the same image."'),
)


def normalisera(text: str) -> str:
    """Samma mening, oavsett hur den ar kodad i filen.

    Procentkodningen forst: mailto-kroppen ar hela pastaendet, skrivet med
    %20 mellan orden. Sedan entiteterna, sedan gemener och ett blanksteg
    mellan ord. Utan det forsta steget provar det har testet ingenting alls
    for den rad som faktiskt gommde sig.
    """
    return re.sub(r"\s+", " ", htmllib.unescape(unquote(text))).lower()


def normalisera_kallkod(text: str) -> str:
    """Python skarvar langa strangar over flera rader. Mellan fragmenten
    star ett citattecken, en radbrytning och ett citattecken till, och en
    mening delad dar ar osynlig for ett monster skrivet som en mening.
    Citattecknen bort forst, sedan samma normalisering som for HTML.

    Utan det har steget provar testet nedan ingenting alls for de tva
    pastaenden som faktiskt star skarvade i generatorn.
    """
    return normalisera(re.sub(r"[\"']", "", text))


def brott_i(text: str):
    """Vilka monster som traffar, med sitt skal. Tom lista = ren text."""
    t = normalisera(text)
    return [(m, skal) for m, skal in MONSTER if re.search(m, t)]


def sidor(katalog: Path):
    if not katalog.exists():
        return []
    return sorted(p for p in katalog.glob("*.html"))


def _rapport(sida: Path, trafflista):
    """Vilken rad det star pa - annars far lasaren leta i 800 rader."""
    rader = []
    for nr, rad in enumerate(sida.read_text(encoding="utf-8").splitlines(), 1):
        if brott_i(rad):
            rader.append(nr)
    namn = ", ".join(m for m, _ in trafflista)
    skal = "\n  ".join(skal for _, skal in trafflista)
    return ("%s rad %s: %s\n  %s"
            % (sida.name, rader or "okand", namn, skal))


def test_kallans_sidor_finns():
    """Kontroll mot ett test som provar noll filer och sager gront."""
    assert sidor(KALLAN), "inga html-sidor i site/ - testet provar ingenting"


def test_ingen_tillbakadragen_formulering_i_kallan():
    brott = [_rapport(s, t) for s in sidor(KALLAN) if (t := brott_i(s.read_text(encoding="utf-8")))]
    assert not brott, "tillbakadragen formulering i publik text:\n" + "\n".join(brott)


def test_ingen_tillbakadragen_formulering_i_bygget():
    """dist ar det som laddas upp. Ratt kalla och gammalt bygge ar inte ratt."""
    byggda = sidor(DIST) + sorted(DIST.glob("*/*.html"))
    if not byggda:
        pytest.skip("site/dist saknas - inget bygge att prova")
    brott = [_rapport(s, t) for s in byggda if (t := brott_i(s.read_text(encoding="utf-8")))]
    assert not brott, ("tillbakadragen formulering i BYGGET - kallan kan vara "
                       "rattad utan att bygget ar det. Bygg om: "
                       "python site/build.py\n" + "\n".join(brott))


def test_ingen_tillbakadragen_formulering_i_bokens_generator():
    """Boken ar publik text och gar till TRYCK.

    MESSAGE_BANK avsnitt 0: grinden tacker varje yta en lasare nar, och
    0.7 behandlar boken sarskilt. Provet laste site/ och site/dist och
    aldrig generatorn. Tre tillbakadragna formuleringar stod i PDF:en som
    byggdes 2026-12-06, en av dem rattad bort fran sajten fem dagar
    tidigare. Upptackten var en slump - generatorn lastes av ett annat
    skal. En regel som inte kan falla en korning ar ett onskemal.
    """
    assert BOKEN.exists(), "tools/bygg_bok.py saknas - provet provar ingenting"
    traff = brott_i(normalisera_kallkod(BOKEN.read_text(encoding="utf-8")))
    assert not traff, ("tillbakadragen formulering i bokens generator:\n  "
                       + "\n  ".join("%s: %s" % (m, s) for m, s in traff))


def test_strangskarven_gommer_ingenting():
    """DETTA AR SKALET TILL normalisera_kallkod. Sa har star meningen i
    generatorn, och sa har ser den ut for ett vanligt monster."""
    skarvad = ('"of the monitored global news flow, reviewed for qualifying "\n'
               '     "information states.", white),')
    assert not brott_i(skarvad), \
        "skarven var ingen skarv - provet provar fel sak"
    assert brott_i(normalisera_kallkod(skarvad)), \
        "skarvad mening slipper forbi grinden"


# --- att grinden kan falla, och inte faller pa fel sak ------------------

def test_procentkodningen_gommer_ingenting():
    """DETTA AR SKALET TILL NORMALISERINGEN. Den forsta matningen 2026-11-28
    missade mailto-raden for att den sag ut sa har."""
    kodad = ("body=Please%20tell%20me%20before%20the%20series%20opens%20"
             "on%201%20December%202026.")
    assert "series opens" not in kodad          # osynlig for ett vanligt grep
    assert brott_i(kodad), "procentkodad text slipper forbi grinden"


def test_entitet_och_radbrytning_gommer_ingenting():
    assert brott_i("the canonical series\n    opens on 1 December 2026")
    assert brott_i("the canonical series&nbsp;opens on 1 December 2026")


def test_grinden_traffar_den_ratta_meningen():
    assert brott_i("It is not a canonical State, and the canonical series "
                   "opens on 1 December 2026.")
    assert brott_i("Opens 1 December 2026")


def test_grinden_faller_inte_pa_nagot_annat():
    """Ordet ar inte forbjudet - pastaendet ar. Alla fyra star pa sajten."""
    for ren in ("Write to the archive",
                # 2026-12-01: de beslutade lydelserna. Faller nagon av dem
                # ar monstret skrivet mot en FRAS i stallet for en MENING.
                "600 distinct observations",
                "No two tiles repeat the same information state.",
                "The same event is allowed. Near-identical wording is not.",
                "reviewed for qualifying observations",
                "4 days until the first observation day.",
                "The first observation day is today.",
                "Observing since 1 December 2026",
                "2026/335 is observed on 1 December 2026 and can never be "
                "observed again. Whether it becomes a State is decided by "
                "the day itself.",
                '<a href="#first">Day one</a>',
                "<b>No flag opens it.</b> Redoing a day requires deleting the "
                "lock file by hand",
                "// already near the opening: stagger these at load",
                "A settled question is not reopened by asking",
                "Begins 1 December 2026",
                "The 335th is the first that can be",
                "The 336th will be next",
                # 2026-12-06: bokens beslutade lydelser.
                "rendered deterministically from the frozen manifest. "
                "The same manifest always gives the same image.",
                "A calibration work. Not a State, and it will not become one.",
                ):
        assert not brott_i(ren), "falskt positiv: " + ren


def test_varje_monster_kan_falla():
    """Ett monster som ingenting kan traffa ar ett onskemal. Att det finns
    EN strang som faller for varje rad i MONSTER provas har, sa att en
    framtida rad inte kan laggas till som ren dekoration."""
    exempel = {"series opens": "the canonical series opens on 1 December",
               r"opens on 1 december": "it opens on 1 December 2026",
               r"\bopens 1 december": "Opens 1 December 2026",
               r"the 335th will\b": "334 days will never be a State. The 335th will.",
               "materially distinct": "600 materially distinct observations",
               "the same information state is not":
                   "The same event is allowed. The same information state is not.",
               "qualifying information states":
                   "reviewed for qualifying information states",
               "until the first state": "0 days until the first State.",
               "before the first state":
                   "days left before the first State is observed",
               "the first state, 2026/335":
                   "The first State, 2026/335, is observed on 1 December 2026",
               ">the first state<": '<a href="#first">The first State</a>',
               "opening notice": "Get the opening notice",
               # 2026-12-06: boken. Strangen ar den som faktiskt stod i
               # tools/bygg_bok.py och som grinden fallde pa.
               "published the same day":
                   "its manifest hashed and published the same day"}
    assert set(exempel) == {m for m, _ in MONSTER}, (
        "MONSTER och exempellistan har glidit isar - varje monster ska ha "
        "en strang som visar att det kan falla")
    for m, strang in exempel.items():
        assert re.search(m, normalisera(strang)), "monstret traffar inget: " + m
