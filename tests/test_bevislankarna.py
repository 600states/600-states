"""Varje evidence-lank pa en verkssida pekar pa en fil som finns.

Code bygger bevisavsnittet och kopieringen av site/evidence till dist.
Det har provet ar mitt.

VAD SOM KAN GA SONDER:

  Verkssidan sager "Each height and root can be looked up ... against this
  manifest's hash" och "verified ... against the published public key".
  Bada pastaendena forutsatter att .ots och nyckeln GAR att hamta. En
  granskare som foljer dem och far 404 lamnas samre an om avsnittet inte
  fanns: sidan pastar da en kontroll som inte kan goras. FYND 018:s form.

  Det kan handa utan att nagot annat faller, av tva skal:

  1. Bygget skriver sida for sida och lamnar dist halvskriven nar en senare
     grind faller - FYND 043, oatgardat. En sida kan ligga i dist med
     lankar till filer som aldrig kopierades.
  2. site och dist ar tva katalogtrad. En lank som fungerar i site kan vara
     trasig i dist, och det ar dist som publiceras.

Darfor provas BADA traden med samma funktion. Hittas inga sidor alls i ett
trad faller provet pa det ocksa: ett prov som tyst inte hittar nagot att
prova ar en nolla matt med ett instrument som aldrig gett ett tal.
"""
import re
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parent.parent
SIDOR = ROT / "site"
DIST = SIDOR / "dist"

kraver_bygge = pytest.mark.skipif(
    not (DIST / "index.html").exists(),
    reason="site/dist saknas - kor python site/build.py forst")

# Bara href som borjar med evidence/. En absolut adress eller en lank till
# nagon annans sajt ar inte var fil och kan inte provas har.
LANK = re.compile(r'href="(evidence/[^"]+)"')


def trasiga_lankar(trad):
    """(sida, lank) for varje evidence-lank i tradet som saknar sin fil."""
    sidor = sorted(trad.glob("state-*.html"))
    assert sidor, f"inga verkssidor i {trad} - provet har inget att prova"
    trasiga = []
    for sida in sidor:
        for lank in LANK.findall(sida.read_text(encoding="utf-8")):
            if not (trad / lank).is_file():
                trasiga.append((sida.name, lank))
    return trasiga


def test_site_har_inga_trasiga_bevislankar():
    trasiga = trasiga_lankar(SIDOR)
    assert not trasiga, "evidence-lankar utan fil i site/:\n" + "\n".join(
        f"  {s} -> {l}" for s, l in trasiga)


@kraver_bygge
def test_dist_har_inga_trasiga_bevislankar():
    """DIST AR DET SOM PUBLICERAS. Att site ar helt bevisar inte att dist ar
    det; kopieringen till dist ar ett eget steg som kan utebli."""
    trasiga = trasiga_lankar(DIST)
    assert not trasiga, "evidence-lankar utan fil i site/dist/:\n" + "\n".join(
        f"  {s} -> {l}" for s, l in trasiga)


def test_grinden_kan_falla(tmp_path):
    """FYND 017. En grind som aldrig visats falla ar ett onskemal.

    Tva sidor: en med en lank till en fil som finns, en med en lank till en
    som inte gor det. Hittas bara den andra mater instrumentet ratt sak.
    """
    (tmp_path / "evidence" / "2026-336").mkdir(parents=True)
    (tmp_path / "evidence" / "2026-336" / "finns.csv").write_text("x")
    (tmp_path / "state-2026-336.html").write_text(
        '<a href="evidence/2026-336/finns.csv">a</a>', encoding="utf-8")
    (tmp_path / "state-2026-337.html").write_text(
        '<a href="evidence/2026-337/saknas.csv">b</a>', encoding="utf-8")

    assert trasiga_lankar(tmp_path) == [
        ("state-2026-337.html", "evidence/2026-337/saknas.csv")]


def test_provet_kraver_att_det_finns_sidor(tmp_path):
    """En tom katalog ska falla, inte passera tyst."""
    with pytest.raises(AssertionError, match="inget att prova"):
        trasiga_lankar(tmp_path)
