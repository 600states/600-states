"""Grind: kallan oppnas av ETT klick pa faltet, och av ingenting annat.

Fran och med den har andringen laser ett klick pa en ruta inte bara fast den -
det oppnar ocksa observationens kalla i en ny flik. Raden ar en enda, och
precis darfor ar den latt att lagga pa fel stalle.

VARFOR GRINDEN FINNS. Tre stallen i field.js leder till samma last tillstand:

  klicklyssnaren   rad ~192   show(i); hold(true);
  tangentbordet    rad ~207   if(!locked) hold(true);
  hold() sjalv     rad ~180   satt locked, rita om, skriv adressen

Laggs oppningen i hold() oppnar VARJE piltangenttryck en ny flik - en lasare
som navigerar med tangentbordet far trettio flikar pa en rad. Laggs den i
tangentbordslyssnaren far hen en per tryck anda. Bada ser ut som fungerande
kod, bada klarar en okulär genomlasning, och ingen av dem gar att upptacka
utan att faktiskt trycka pil trettio ganger i en webblasare.

VILLKORET ar inte pynt. matchMedia('(hover: hover)') skiljer mus fran
pekskarm. Med mus har lasaren redan sett panelen genom att hovra, sa klicket
betyder "ta mig dit". Pa en pekskarm finns ingen hovring: klicket ar forsta
kontakten med rutan och betyder "visa mig". Utan villkoret kan ingen titta pa
en ruta i telefonen utan att fa en flik kastad over sig. Stryks villkoret
faller provet.

DODSMATRIS. Varje mutation kord ENSAM mot ett i ovrigt oforandrat trad,
utfallen uppmatta och inte uppraknade:

  oppningen flyttad in i hold()
      -> inte_i_hold + i_klicklyssnaren + villkorad_pa_hovring   3 failed
  oppningen flyttad till keydown
      -> inte_i_tangentbordet + i_klicklyssnaren + villkorad     3 failed
  villkoret matchMedia struket
      -> villkorad_pa_hovring                                    1 failed
  en andra window.open nagon annanstans
      -> en_enda_oppning                                         1 failed
  oppningen helt borttagen
      -> i_klicklyssnaren + en_enda_oppning + villkorad          3 failed
  klicklyssnaren omdopt sa regexen missar
      -> kontrollprov + i_klicklyssnaren + villkorad             3 failed
  omuterat trad                                                  6 passed

TRE MUTATIONER FALLER PA TRE PROV VAR, och det ar inte dubbelmatning utan
foljdfel: flyttas raden ur klicklyssnaren forsvinner bade oppningen OCH dess
villkor darifran, eftersom de star pa samma rad. Det enda provet som isolerar
en mutation helt ar villkorad_pa_hovring, som faller ensamt nar bara
matchMedia stryks. Den som laser ett utfall har ska alltsa lasa VILKA prov som
foll, inte hur manga.

Kontrollprovet ar inte pynt. Utan det kan en ombyggnad av filen gora att
regexarna slutar hitta sina kroppar - och tre tomma strangar ger tre
godkannanden som betyder ingenting. Mutationen "klicklyssnaren omdopt" ar
beviset: den fallet kontrollprovet och inte bara de andra.

Skrivet av den andra parten an den som skrev andringen, enligt AGENTS.md.
"""
import re
from pathlib import Path

import pytest

FALTKOD = Path(__file__).resolve().parent.parent / "site" / "field.js"
KOD = FALTKOD.read_text(encoding="utf-8")


def kropp(kod, start):
    """Texten mellan den forsta { efter start och dess balanserade }."""
    i = kod.index("{", start)
    djup, j = 0, i
    while j < len(kod):
        if kod[j] == "{":
            djup += 1
        elif kod[j] == "}":
            djup -= 1
            if djup == 0:
                return kod[i + 1:j]
        j += 1
    return ""


def _kropp_efter(monster):
    m = re.search(monster, KOD)
    return kropp(KOD, m.end()) if m else ""


KLICK = _kropp_efter(r"cv\s*\.\s*addEventListener\s*\(\s*['\"]click['\"]")
HOLD = _kropp_efter(r"function\s+hold\s*\(")
TANGENT = _kropp_efter(r"keys\s*\.\s*addEventListener\s*\(\s*['\"]keydown['\"]")

OPPNING = r"window\s*\.\s*open\s*\("


def test_i_klicklyssnaren():
    """Ett klick pa en ruta ska oppna dess kalla."""
    assert re.search(OPPNING, KLICK), (
        "field.js oppnar ingen kalla i klicklyssnaren. Antingen ar raden "
        "borttagen, eller sa ligger den nagon annanstans - och da oppnas "
        "flikar fran ett stalle som inte ar ett klick pa verket.")


def test_inte_i_hold():
    """hold() nas ocksa fran tangentbordet. En oppning dar ger en flik per tryck."""
    assert not re.search(OPPNING, HOLD), (
        "field.js oppnar en flik inne i hold(). hold(true) anropas ocksa av "
        "tangentbordslyssnaren, sa varje piltangenttryck skulle oppna en ny "
        "flik. Flytta raden till klicklyssnaren.")


def test_inte_i_tangentbordet():
    """Piltangenterna flyttar lasrutan. De ar inte en begaran om att lamna sidan."""
    assert not re.search(OPPNING, TANGENT), (
        "field.js oppnar en flik i tangentbordslyssnaren. Att flytta sig med "
        "piltangenter ar navigering i faltet, inte en begaran om att oppna "
        "kallan.")


def test_en_enda_oppning():
    """En definition, ett stalle - ocksa for den har raden."""
    antal = len(re.findall(OPPNING, KOD))
    assert antal == 1, (
        f"field.js har {antal} anrop till window.open. Det ska finnas exakt "
        f"ett, i klicklyssnaren. Tva vagar till samma flik glider isar.")


def test_villkorad_pa_hovring():
    """Pa pekskarm ar klicket forsta kontakten med rutan, inte ett val att lamna."""
    assert re.search(r"matchMedia\s*\(\s*['\"]\(\s*hover\s*:\s*hover\s*\)['\"]", KLICK), (
        "Oppningen i klicklyssnaren ar inte villkorad pa matchMedia('(hover: "
        "hover)'). Utan villkoret kastar varje tryck pa en pekskarm upp en ny "
        "flik, och lasaren kan inte titta pa en ruta utan att lamna sidan.")


def test_kontrollprov_de_tre_kropparna_hittades():
    """Utan det har provet betyder de tre nollorna ovan ingenting."""
    for namn, text, markor in (
        ("klicklyssnaren", KLICK, "hit(e)"),
        ("hold()", HOLD, "locked"),
        ("tangentbordslyssnaren", TANGENT, "ArrowRight"),
    ):
        assert markor in text, (
            f"Provet hittade inte {namn} i field.js - sokt efter {markor!r}. "
            f"Filen ar ombyggd, och proven ovan laser tomma strangar. Deras "
            f"godkannanden betyder ingenting forran regexen lagats.")
