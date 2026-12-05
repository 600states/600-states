"""Filnamnsposten slapper igenom varldens ord, inte vara.

Code byggde den fjarde nyckelformen. Det har provet ar mitt.

VAD SOM KAN GA SONDER:

  Posten ar bredare an de tre andra: den star pa ett MONSTER och inte pa
  ett stalle, sa den tacker filer som annu inte finns. Det ar meningen -
  varje dygn ger nya manifest - men det ar ocksa risken. Blir monstret
  for brett slapper grinden igenom ett verkligt lackage i en fil som rakar
  heta nagot liknande.

  Darfor provas BADA riktningarna. Ett prov som bara visar att det
  tillatna slapps igenom mater halva grinden.
"""
import re

import pytest

import sys
from pathlib import Path
ROT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROT / "tools"))
import fore_push


def posten():
    """Filnamnsposten, hamtad ur TILLATET - inte en kopia av den.

    En kopia hade provat min forestallning om posten och inte posten.
    """
    for p, t, _ in fore_push.TILLATET:
        if isinstance(t, tuple) and t[0] == "fil":
            return p, t[1]
    pytest.fail("ingen filnamnspost i TILLATET - provet har inget att prova")


def test_posten_galler_bara_kommersiell_strategi():
    kategori, _ = posten()
    assert kategori == "kommersiell strategi", (
        f"filnamnsposten star pa {kategori!r}. En sokvag eller ett namn i en "
        "bevisfil ska fortfarande falla grinden.")


def test_monstret_traffar_bevisfilerna():
    _, monster = posten()
    for namn in ("600_STATES_2026_335_EMOTION_MANIFEST_v3.4_CONSENSUS.csv",
                 "600_STATES_2026_337_PRE_EMOTION_MANIFEST_v3.4.csv",
                 "600_STATES_2026_338_EMOTION_MANIFEST_v3.4_CONSENSUS.csv"):
        assert re.match(monster, namn), f"monstret missar {namn}"


def test_monstret_traffar_inte_nagot_annat():
    """Det har ar den riktiga provningen. Tar monstret for mycket ar
    posten ett hal och inte ett undantag."""
    _, monster = posten()
    for namn in ("COPYRIGHT.md", "README.md", "config.py", "build.py",
                 "600states.pub", "MATNINGAR.md", "LICENSE",
                 "600_STATES_2026_337_TIMESTAMP.json",
                 "600_STATES_2026_337_SIGNATURE.json",
                 "600_STATES_Color_Protocol_v0.4_GOLDEN_MASTER_FROZEN.json",
        # KALLREGISTRET AR EN .csv SOM BORJAR PA 600_STATES. Ett monster
        # som vidgades till alla CSV-filer skulle svepa in det, och da
        # vore en lokal sokvag eller ett namn i det frysta kallregistret
        # tillatet. Funnen av Code vid falsifieringen 2026-12-05, dar min
        # negativa lista inte bar en enda .csv och provet darfor inte kunde
        # falla pa ett CSV-brett monster.
        "600_STATES_Source_Registry_v2.0_FROZEN.csv"):
        assert not re.match(monster, namn), (
            f"monstret traffar {namn}, som inte ar en bevis-CSV")


def test_bevisfilerna_i_repot_tacks_av_monstret():
    """Posten ska tacka de filer som FINNS, inte bara dem jag tankte mig."""
    _, monster = posten()
    kat = ROT / "site" / "evidence"
    csvar = sorted(p.name for p in kat.rglob("*.csv"))
    assert csvar, "inga csv-filer under site/evidence - provet har inget att prova"
    utan = [n for n in csvar if not re.match(monster, n)]
    assert not utan, "dessa bevis-CSV:er tacks inte av monstret: " + ", ".join(utan)
