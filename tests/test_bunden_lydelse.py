"""En lydelse som hor hemma pa EN sida far inte spridas till de andra.

SKILLNADEN MOT test_publika_pastaenden: det provet forbjuder en formulering
overallt. Det har provar en lydelse som ar SANN pa en sida och OSANN pa de
andra, och som darfor inte kan forbjudas rakt av.

VAR SKALET STAR: i A59 rad 1 och avsnitt 3.1, inte har. Det har repot ar
publikt, och en motivering som stavar ut den uppgift lydelsen handlar om
faller under sin egen grind - samma skal som fore_push.py anger for att dess
ordlista bor i dataarkivet och aldrig i tillatlistans texter. Uppmatt
2026-12-07: tre rader i den har filen fallde `kommersiell strategi`.

VAD SOM HANDE, och varfor provet finns:

"Nothing here can be bought." skrevs 2026-11-28 i bokavsnittet pa
state-2026-315.html, gavoverkets sida. Nar bokavsnittet kopierades till ett
nytt dygn foljde raden med - till 2026/335 den 3 december, till 2026/336 och
2026/337 den 6 december. Den stod da pa fyra sidor och var publikt osann pa
tre av dem - skalet star i A59 rad 1 och hor inte hemma i ett publikt repo.
Sajten sade dar tva saker som inte kan vara sanna samtidigt. FYND 030:s form.

A59 rad 1 registrerar lydelsen pa EN fil. Den stod pa fyra. Registret och
sajten gled isar och ingenting markte det - A59 avsnitt 4 namngav just det
provet som "det som gar att bygga" och det var inte byggt.

VAD PROVET STOPPAR, BADA HALLEN:

  1. lydelsen dyker upp pa en sida den inte hor hemma pa - en kopiering
  2. lydelsen forsvinner fran den sida den HOR hemma pa - en overstadning

Punkt 2 ar lika viktig: gavoverkets sida ska baras av sin egen lydelse tills
mottagaren bekraftat gavan och trycket ar bestallt (A59 avsnitt 3.1). En
stadning som tar bort den tyst gor sidan osann at andra hallet.

VAD PROVET INTE AR: det tacker inte A59:s ovriga rader. Formen ar byggd for
att vaxa - en rad i BUNDNA per lydelse som hor hemma pa en namngiven fil.
Rader vars "var" ar en EGENSKAP ("sidor med bokavsnitt") och inte ett filnamn
kan inte provas har.
"""
import sys
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROT))

KALLAN = ROT / "site"
DIST = KALLAN / "dist"

# lydelse -> filnamnet den hor hemma pa, och skalet.
BUNDNA = (
    ("Nothing here can be bought.", "state-2026-315.html",
     "A59 rad 1 och avsnitt 3.1 bar skalet och villkoret. Lydelsen horde till "
     "gavoverket 2026/315 och byts forst nar bada villkoren dar ar uppfyllda. "
     "Pa ett numrerat verk motsager den vad index.html sager pa samma sajt."),
)


def _sidor(katalog: Path):
    return sorted(katalog.glob("state-*.html"))


def _prova(katalog: Path, vad: str):
    sidor = _sidor(katalog)
    if not sidor:
        pytest.skip("inga verkssidor i %s - provet provar ingenting" % vad)
    brott = []
    for lydelse, hemma, skal in BUNDNA:
        bar = [s.name for s in sidor if lydelse in s.read_text(encoding="utf-8")]
        if hemma not in [s.name for s in sidor]:
            continue
        spridd = [n for n in bar if n != hemma]
        if spridd:
            brott.append("%s: %r star pa %s men hor bara hemma pa %s\n  %s"
                         % (vad, lydelse, ", ".join(spridd), hemma, skal))
        if hemma not in bar:
            brott.append("%s: %r saknas pa %s, dar den HOR hemma\n  %s"
                         % (vad, lydelse, hemma, skal))
    assert not brott, "bunden lydelse pa fel sida:\n" + "\n".join(brott)


def test_bunden_lydelse_i_kallan():
    _prova(KALLAN, "kallan")


def test_bunden_lydelse_i_bygget():
    """dist ar det som laddas upp. Ratt kalla och gammalt bygge ar inte ratt."""
    if not DIST.exists():
        pytest.skip("site/dist saknas - inget bygge att prova")
    _prova(DIST, "bygget")


def test_varje_bunden_lydelse_kan_falla():
    """Utan detta kan BUNDNA bara en lydelse som inte star nagonstans.

    En rad vars lydelse ingen sida bar ar en grind som alltid ar gron.
    """
    sidor = _sidor(KALLAN)
    if not sidor:
        pytest.skip("inga verkssidor i site/")
    texter = {s.name: s.read_text(encoding="utf-8") for s in sidor}
    for lydelse, hemma, _ in BUNDNA:
        assert hemma in texter, "BUNDNA pekar pa %s som inte finns" % hemma
        assert lydelse in texter[hemma], (
            "%r star inte pa %s - raden i BUNDNA ar inaktuell och provet "
            "ovan kan aldrig falla pa den" % (lydelse, hemma))
