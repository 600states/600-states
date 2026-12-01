"""Lasordningen far aldrig peka pa ett dokument som samma fil sager ar ersatt.

000_LAS_FORST__DOKUMENTSTATUS ar det varje ny session laser forst. Dess
avsnitt 1 sager vilket lagesdokument som galler. Tva ganger pa tre dygn i
november 2026 pekade den pa ett lage som dokumentet SJALVT, nagra rader
langre ner, forklarade vara ersatt:

    2026-11-30  lasordningen sa LAGE_2026-11-29, som ersattes samma dag
    2026-11-30  lasordningen sa LAGE_2026-11-26, ersatt tva ganger sedan dess

Bada gangerna var felet osynligt for den som laste uppifran och ned: raden
sag ut som en instruktion, och motsagelsen lag sjuttio rader bort.

VARFOR JUST DEN HAR INVARIANTEN. Det naturliga provet - "peka pa det
FARSKASTE lagesdokumentet" - kraver en kataloglistning, och den ar i dag
ofullstandig: lagesdokumenten fran 29 och 30 november finns bara i
kunskapsbasen och inte pa disk. Ett prov som bygger pa en lista som saknar
poster provar fel sak. Den har invarianten laser EN fil och jamfor den med
sig sjalv, och den hade fallit bada gangerna.

DOKUMENTET LIGGER INTE I REPOT och ska inte gora det: dess sokvag bar namn
som inte far sta i en publik objektdatabas. Den kommer ur STATES_DOCS,
precis som arkivet kommer ur STATES_DATA. Ar variabeln inte satt hoppas de
tva filprovon over - men regeln sjalv provas anda, pa konstruerad text, sa
att den aldrig kan ruttna tyst.
"""
import hashlib
import os
import re
from pathlib import Path

import pytest

DOKUMENT = "000_LAS_FORST__DOKUMENTSTATUS.md"
SIDECAR = "000_LAS_FORST__DOKUMENTSTATUS_SHA256.txt"

_rot = os.environ.get("STATES_DOCS", "").strip()
DOCS = Path(_rot) if _rot else None
kraver_docs = pytest.mark.skipif(
    not (DOCS and (DOCS / DOKUMENT).exists()),
    reason="STATES_DOCS pekar inte pa en katalog med " + DOKUMENT)


# ---- regeln, som ren funktion ------------------------------------------

LASORDNINGENS_FORSTA = re.compile(r"^1\.\s+.*?`([^`]+)`", re.M)
ERSATT = re.compile(r"ERSATT,\s*\d{4}-\d{2}-\d{2}:\s*`([^`]+)`")


def forsta_i_lasordningen(text):
    """Filnamnet pa lasordningens punkt 1, eller None."""
    m = LASORDNINGENS_FORSTA.search(text)
    return m.group(1) if m else None


def ersatta(text):
    """Varje dokument filen sjalv sager ar ersatt."""
    return set(ERSATT.findall(text))


def motsagelse(text):
    """Pekar lasordningen pa nagot filen sjalv kallar ersatt?"""
    forsta = forsta_i_lasordningen(text)
    return forsta if forsta and forsta in ersatta(text) else None


# ---- regeln provas pa konstruerad text, ALLTID --------------------------

REN = """# rubrik
## 1. LASORDNING VID ATERSTALLNING

1. **`LAGE_2026-11-30.md`** - las denna forst.
2. **`KORORDNING.md`** - dag ett.

> **ERSATT, 2026-11-30: `LAGE_2026-11-29.md` galler inte.**
> **ERSATT, 2026-11-29: `LAGE_2026-11-28.md` galler inte.**
"""


def test_ren_text_ger_ingen_motsagelse():
    assert motsagelse(REN) is None


def test_motsagelsen_hittas():
    """Kontrollprov: utan det har kan funktionen returnera None alltid."""
    trasig = REN.replace("1. **`LAGE_2026-11-30.md`**", "1. **`LAGE_2026-11-29.md`**")
    assert motsagelse(trasig) == "LAGE_2026-11-29.md"


def test_forsta_raden_hittas_aven_med_annan_fetstil():
    assert forsta_i_lasordningen("1. `A.md` - x") == "A.md"
    assert forsta_i_lasordningen("1. **`A.md`** - x") == "A.md"


def test_en_fil_utan_lasordning_ger_none():
    assert forsta_i_lasordningen("ingen lista har") is None


# ---- och pa den riktiga filen, nar den finns ----------------------------

@kraver_docs
def test_lasordningen_pekar_inte_pa_ett_ersatt_dokument():
    text = (DOCS / DOKUMENT).read_text(encoding="utf-8")
    assert forsta_i_lasordningen(text), (
        "dokumentet har ingen lasordning alls - utan den pekar den pa "
        "ingenting, och provet nedan kan inte falla")
    fel = motsagelse(text)
    assert fel is None, (
        "lasordningens punkt 1 pekar pa %s, som samma dokument sager ar "
        "ersatt. En kall session skickas till ett overspelat lage." % fel)


@kraver_docs
def test_sidecaren_stammer_mot_filen():
    """En skrivning till en synkad mapp ar klar forst nar filen lasts
    tillbaka och hashats. 2026-11-26 rapporterade en spegling `written`
    utan att ta, och sidecaren sag korrekt ut mot FEL fil."""
    sc = DOCS / SIDECAR
    if not sc.exists():
        pytest.skip("ingen sidecar bredvid " + DOKUMENT)
    vantat = sc.read_text(encoding="utf-8").split()[0]
    faktisk = hashlib.sha256((DOCS / DOKUMENT).read_bytes()).hexdigest()
    assert faktisk == vantat, (
        "sidecaren sager %s, filen ar %s - skrivningen tog inte, eller "
        "sidecaren raknades om aldrig" % (vantat[:16], faktisk[:16]))
