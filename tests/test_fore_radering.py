"""Grinden fore radering, provad av den andra parten.

Code skrev tools/fore_radering.py. Det har provet ar mitt, och det provar
den egenskap grinden finns for, inte den den beskriver sig med.

Bakgrunden ar matt: 2026-12-04 togs 32 filer ur arkivet, och forst darefter
kontrollerades att config.py:39 pekar pa en av mapparna. Det gick bra. Att
det gick bra var tur, inte konstruktion.

DET SOM MASTE KUNNA FALLA, i fallande ordning:

  1. Ingenting flyttas nar nagot faller - inte heller de sokvagar som klarade
     sina egna prov. En delvis utford radering ar varre an ingen.
  2. Ingen fil raderas nagonsin. Den flyttas, och originalet gar att hitta.
  3. Katalognamnet provas, inte bara filnamnet. Felet ovan var filer i en
     mapp som koden namner.

Varje fall har en positiv kontroll vid sidan av sig: en nolla matt med ett
instrument som aldrig visats kunna ge ett tal bevisar ingenting. Det ar
Codes eget satt att prova bort grenen 'omskriven' samma dag.
"""
import subprocess
import sys
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parent.parent
GRIND = ROT / "tools" / "fore_radering.py"

# PROVNAMNEN BYGGS AV DELAR, OCH DET AR INGET PYNT. Grinden laser tests/, sa
# ett namn skrivet helt i den har filen traffar sig sjalvt vid varje korning
# och gor varje rent fall rott. Uppmatt: forsta versionen av det har provet
# foll pa sin egen text, i alla tre rena fall. Samma form som punkt 3 i
# fore_push.py och som namnmonster() varnar for i grinden sjalv.
_P = "zz" + "7f3a"
RENT = _P + "_prov" + "fil.dat"      # star ingenstans i koden, inte heller har
BAK = _P + "_b" + "ak"               # katalogen dar kopian ligger
DELSTRANG = "at" + "alog"            # star bara INUTI ordet katalog


def _kor(arkiv, *argv):
    """Kor grinden i en egen process med arkivet utpekat av STATES_DATA."""
    if not GRIND.exists():
        pytest.skip("tools/fore_radering.py saknas")
    r = subprocess.run([sys.executable, str(GRIND), *map(str, argv)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=str(ROT),
                       env={**_miljo(), "STATES_DATA": str(arkiv)})
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _miljo():
    import os
    return {k: v for k, v in os.environ.items() if k != "STATES_DATA"}


def _arkiv(tmp_path, filer):
    """Bygger ett engangsarkiv. filer: {relativ sokvag: innehall}."""
    a = tmp_path / "arkiv"
    for rel, data in filer.items():
        p = a / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(data, encoding="utf-8")
    return a


def test_namnprovet_ar_inte_blint(tmp_path):
    """POSITIV KONTROLL. Grinden maste kunna slappa igenom nagot.

    Utan den har sager alla FALLER-prov nedan bara att grinden alltid faller,
    vilket en grind som returnerar 1 utan att lasa nagot ocksa gor.
    """
    a = _arkiv(tmp_path, {RENT: "x", BAK + "/" + RENT: "x"})
    kod, ut = _kor(a, RENT)
    assert kod == 0, "grinden faller pa ett rent fall:\n" + ut
    assert "FELKOD 0" in ut, "felkoden star inte pa egen rad:\n" + ut


def test_ingenting_flyttas_nar_nagot_faller(tmp_path):
    """Tre filer, tva felfria och en utan kopia. Ingen av de tre far rora sig.

    Det har ar grindens hela skal. En korning som flyttar det den hinner
    innan den faller lamnar arkivet i ett tillstand ingen bad om.
    """
    a = _arkiv(tmp_path, {
        "a/" + RENT: "ett", BAK + "/a_" + RENT: "ett",
        "b/" + RENT: "tva", BAK + "/b_" + RENT: "tva",
        "c/ensam_" + RENT: "ingen kopia finns av den har",
    })
    kod, ut = _kor(a, "a/" + RENT, "b/" + RENT, "c/ensam_" + RENT)
    assert kod == 1, "grinden foll inte pa en fil utan kopia:\n" + ut
    assert "ingen kopia kvar" in ut, ut
    for rel in ("a/" + RENT, "b/" + RENT, "c/ensam_" + RENT):
        assert (a / rel).exists(), (
            "grinden foll men flyttade anda " + rel + " - en delvis utford "
            "radering ar det tillstand grinden finns for att undvika")
    assert not (a / "_to_delete").exists(), "staging skapades trots att grinden foll"


def test_filen_flyttas_och_raderas_aldrig(tmp_path):
    """En godkand korning far inte ta bort nagot. Originalet ska ga att hitta."""
    a = _arkiv(tmp_path, {RENT: "innehall", BAK + "/" + RENT: "innehall"})
    kod, ut = _kor(a, RENT)
    assert kod == 0, ut
    assert not (a / RENT).exists(), "filen lag kvar pa sin plats"
    traff = list((a / "_to_delete").rglob(RENT))
    assert traff, "filen gick inte att hitta i _to_delete - den ar raderad:\n" + ut
    assert traff[0].read_text(encoding="utf-8") == "innehall", "innehallet andrades"
    manifest = list((a / "_to_delete").rglob("MANIFEST.tsv"))
    assert manifest, "inget manifest skrevs"
    rader = manifest[0].read_text(encoding="utf-8")
    assert RENT in rader and len([r for r in rader.splitlines() if not r.startswith("#")]) == 1


def test_katalognamnet_provas_inte_bara_filnamnet(tmp_path):
    """Filen heter nagot oskyldigt - katalogen heter nagot koden namner.

    Det var exakt formen pa felet 2026-12-04: filerna sade ingenting, mappen
    stod i config.py. En grind som bara laser filnamnet hade slappt igenom
    just det fall den finns for.
    """
    a = _arkiv(tmp_path, {"config.py/" + RENT: "x", BAK + "/" + RENT: "x"})
    kod, ut = _kor(a, "config.py/" + RENT)
    assert kod == 1, (
        "grinden slapper igenom en fil i en katalog som koden namner:\n" + ut)
    assert "namnet star i koden" in ut, ut
    assert (a / "config.py" / RENT).exists(), "flyttades trots att grinden foll"


def test_ordgransen_slapper_igenom_delstrangar(tmp_path):
    """Ett namn som bara star INUTI langre ord ar ingen referens.

    Code matte 93 traffar pa ett vanligt ord i loptext. Ordgransen loser det
    fallet. Provat har med en delstrang som star i varje forekomst av ett
    vanligt kodord men aldrig som eget ord: traffar grinden anda ar gransen
    borta, och da drunknar varje korning i loptext.

    OBS: ett vanligt ord som OCKSA star for sig sjalvt traffar fortfarande,
    och ska gora det. Grindens regel ar namnet som eget ord, och
    en katalog som heter sa ar inte sakrare for att namnet ar vanligt. Det ar
    en kostnad, inte ett fel, och den batalas i loptext den dagen nagon doper
    en katalog till ett svenskt ord.
    """
    a = _arkiv(tmp_path, {DELSTRANG + "/" + RENT: "x", BAK + "/" + RENT: "x"})
    kod, ut = _kor(a, DELSTRANG + "/" + RENT)
    assert kod == 0, (
        "ordgransen haller inte - delstrangen traffar inuti ett langre "
        "ord:\n" + ut[:1500])


def test_kopia_som_sjalv_star_pa_tur_raknas_inte(tmp_path):
    """Tva identiska filer, bada pa vag bort. Ingen av dem ar den andras kopia."""
    a = _arkiv(tmp_path, {"a/" + RENT: "samma", "b/" + RENT: "samma"})
    kod, ut = _kor(a, "a/" + RENT, "b/" + RENT)
    assert kod == 1, (
        "grinden lat tva filer vara varandras kopia medan bada lamnade "
        "arkivet - efterat finns ingen av dem kvar:\n" + ut)
    assert (a / "a" / RENT).exists() and (a / "b" / RENT).exists()


def test_staging_raknas_inte_som_arkiv(tmp_path):
    """En fil som redan ligger i _to_delete ar inte en kopia kvar i arkivet."""
    a = _arkiv(tmp_path, {RENT: "x", "_to_delete/2026-01-01/" + RENT: "x"})
    kod, ut = _kor(a, RENT)
    assert kod == 1, (
        "en fil i _to_delete raknades som kopia - da flyttas den sista "
        "kopian bort och ingenting ligger kvar i arkivet:\n" + ut)
    assert (a / RENT).exists()


def test_sokvag_utanfor_arkivet_stoppar_hela_satsen(tmp_path):
    """En dalig sokvag far inte bara hoppas over - den stoppar korningen."""
    a = _arkiv(tmp_path, {RENT: "x", BAK + "/" + RENT: "x"})
    utanfor = tmp_path / "nagon_annanstans.dat"
    utanfor.write_text("x", encoding="utf-8")
    kod, ut = _kor(a, RENT, utanfor)
    assert kod == 1, "en sokvag utanfor arkivet stoppade inte korningen:\n" + ut
    assert "utanfor arkivet" in ut, ut
    assert (a / RENT).exists(), "den godkanda filen flyttades anda"


def test_grinden_raderar_aldrig(tmp_path):
    """Lases ur koden: inga raderande anrop, bara flytt."""
    if not GRIND.exists():
        pytest.skip("tools/fore_radering.py saknas")
    kod = GRIND.read_text(encoding="utf-8")
    import re
    kropp = re.sub(r'""".*?"""', "", kod, flags=re.S)
    for farligt in ("os.remove", "os.unlink", ".unlink(", "shutil.rmtree", "os.rmdir"):
        assert farligt not in kropp, (
            "fore_radering.py anropar " + farligt + " - den ska flytta, aldrig "
            "radera. Raderingen ar en manniskas beslut pa manifestets rader")
    assert "shutil.move" in kropp, "grinden flyttar inte - vad gor den da?"
