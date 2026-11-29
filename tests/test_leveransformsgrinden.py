"""Leveransformens vandning maste ligga i historiken - OCH grinden maste vara inkopplad.

Code byggde grinden 2026-11-29. Provet ar skrivet av den andra parten.

VAD GRINDEN GOR. gate_leveransform_i_historiken fragar om LEVERANSFORM_COMMIT
- vandningen till en observation per begaran, FYND 025 - ligger i historiken
bakom klonens HEAD. Tre svar fran merge-base --is-ancestor: 0 ligger bakom,
1 gor det inte, 128 klonen kanner inte commiten alls.

VAD DETTA PROV BEVAKAR SOM INGET ANNAT GOR: att grinden ar INKOPPLAD.
Konstanten kan vara ratt, funktionen kan falla korrekt, och hela sviten kan
vara gron medan uppdatera-steget inte anropar den - da stoppar den ingenting.
Det ar samma form som FYND 030: ett tillstand som inte kan intraffa ser
likadant ut som ett som gar igenom. Darfor provas deploy/compose.yml, inte
bara koden.

VAD GRINDEN INTE GOR, och vad provet darfor inte pastar. Den sitter pa
uppdatera-steget, inte pa kedjans start. Startas en tjanst direkt utan att
uppdatera har kort - sa som dag ettens korordning gor - provas ingenting har.
Leveransformen sjalv bevakas pa anvandningsstallet av gate_leveransform i
classify.py. Gransen star skriven har for att den inte ska glidas bort i
efterhand.

KONSTANTEN STAR EN GANG TILL I DEN HAR FILEN, med avsikt. Ett prov som laser
samma konstant som koden provar ingenting: byts bada samtidigt forblir det
gront. Talet nedan ar en oberoende kopia, matt med git rev-parse 9a758b6, och
test_konstanten_ar_vandningens_commit ar det som binder dem.
"""
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROT / "src"))
sys.path.insert(0, str(ROT))

import gates
import pool_evidence

# Oberoende kopia. Se filens docstring.
VANDNINGEN = "9a758b68b6fd284e17c8320146c25d59202da286"


def _git(*argv, cwd):
    return subprocess.run(["git", "-C", str(cwd), *argv],
                          capture_output=True, text=True)


@pytest.fixture
def klon(tmp_path):
    """En riktig klon med tre commits pa main och ett annat ursprung bredvid.

    Riktiga git-anrop, inte en attrapp: grinden ar ett skal runt merge-base,
    och en attrapp hade provat min forestallning om merge-base i stallet for
    merge-base.
    """
    r = tmp_path / "klon"
    r.mkdir()
    _git("init", "-q", "-b", "main", cwd=r)
    # PROJEKTETS EGEN IDENTITET, aven i ett slangrepo. fore_push laser hela
    # objektdatabasen och slapper ingen adress utanfor 600states.com - och
    # en strang i en provfixtur ar en strang i en blob. Byt inte till en
    # example-adress: grinden faller, och blobben overlever ett --amend.
    _git("config", "user.email", "archive@600states.com", cwd=r)
    _git("config", "user.name", "600 STATES", cwd=r)
    shas = []
    for n in ("a", "b", "c"):
        (r / f"{n}.txt").write_text(n)
        _git("add", ".", cwd=r)
        _git("commit", "-q", "-m", n, cwd=r)
        shas.append(_git("rev-parse", "HEAD", cwd=r).stdout.strip())
    # Ett annat ursprung: en historik som aldrig fick vandningen.
    _git("checkout", "-q", "--orphan", "annat_ursprung", cwd=r)
    _git("rm", "-rqf", ".", cwd=r)
    (r / "x.txt").write_text("x")
    _git("add", ".", cwd=r)
    _git("commit", "-q", "-m", "x", cwd=r)
    _git("checkout", "-q", "main", cwd=r)
    return r, shas


# ---------------------------------------------------------------- konstanten

def test_konstanten_ar_vandningens_commit():
    assert pool_evidence.LEVERANSFORM_COMMIT == VANDNINGEN


def test_konstanten_ar_full_sha_inte_ett_prefix():
    """Ett kort prefix ar en prefixsokning och kan bli tvetydigt nar repot vaxer."""
    assert re.fullmatch(r"[0-9a-f]{40}", pool_evidence.LEVERANSFORM_COMMIT)


def test_en_definition_ett_stalle():
    """Ett varde som skrivs pa tva stallen ar tva varden."""
    traffar = []
    for kat in ("src", "tools", "deploy", "tests", "site"):
        for f in sorted((ROT / kat).rglob("*")):
            if not f.is_file() or f.suffix in (".pyc",) or "__pycache__" in f.parts:
                continue
            if f.resolve() == Path(__file__).resolve():
                continue   # den avsiktliga kopian, se docstring
            try:
                if VANDNINGEN in f.read_text(encoding="utf-8", errors="ignore"):
                    # as_posix(), inte str(): str(PurePath) ger plattformens
                    # separator, sa jamforelsen hade varit gron i Linux och rod
                    # pa Windows. Provet ska stalla samma fraga i bada.
                    traffar.append(f.relative_to(ROT).as_posix())
            except OSError:
                pass
    assert traffar == ["src/pool_evidence.py"], traffar


# ------------------------------------------------------------------- formen

def _kallan():
    import inspect
    return inspect.getsource(gates.gate_leveransform_i_historiken)


def test_grinden_laser_konstanten_och_inte_en_egen_literal():
    k = _kallan()
    assert "pool_evidence.LEVERANSFORM_COMMIT" in k
    assert VANDNINGEN not in k


def test_felkoden_lases_pa_egen_rad_aldrig_genom_ett_ror():
    """FYND 017: lases exitkoden genom ett ror ar det rorets kod som avgor."""
    k = _kallan()
    assert "--is-ancestor" in k
    assert ".returncode" in k
    assert "shell=True" not in k
    assert "|" not in k


# -------------------------------------------------------------------- utfall

def test_slapper_igenom_nar_vandningen_ligger_bakom_head(klon, monkeypatch):
    r, shas = klon
    monkeypatch.setattr(pool_evidence, "LEVERANSFORM_COMMIT", shas[0])
    gates.gate_leveransform_i_historiken(r)          # far inte kasta


def test_slapper_igenom_nar_head_ar_vandningen_sjalv(klon, monkeypatch):
    """Kontrollprov mot en grind som av misstag kraver STRIKT bakom.

    Dygnet da vandningen committades ar ett giltigt lage. Faller det har
    provet medan det foregaende ar gront ar jamforelsen fel vag.
    """
    r, shas = klon
    monkeypatch.setattr(pool_evidence, "LEVERANSFORM_COMMIT", shas[2])
    gates.gate_leveransform_i_historiken(r)


def test_faller_pa_en_historik_utan_vandningen(klon, monkeypatch):
    r, shas = klon
    monkeypatch.setattr(pool_evidence, "LEVERANSFORM_COMMIT", shas[0])
    _git("checkout", "-q", "annat_ursprung", cwd=r)
    with pytest.raises(gates.GateFailure) as e:
        gates.gate_leveransform_i_historiken(r)
    assert "felkod 1" in str(e.value)


def test_faller_pa_en_grund_klon(klon, monkeypatch, tmp_path):
    """Det tysta fallet: HEAD ar ratt, men klonen ager inte historiken.

    En klon som inte kan bevisa sin historik har ingen. 128, inte 1.
    """
    r, shas = klon
    grund = tmp_path / "grund"
    subprocess.run(["git", "clone", "-q", "--depth", "1",
                    f"file://{r}", str(grund)], capture_output=True)
    monkeypatch.setattr(pool_evidence, "LEVERANSFORM_COMMIT", shas[0])
    with pytest.raises(gates.GateFailure) as e:
        gates.gate_leveransform_i_historiken(grund)
    assert "felkod 128" in str(e.value)


def test_utskriften_namner_bade_vandningen_och_head(klon, monkeypatch, capsys):
    """En grind som faller utan att saga mot vad ar ett larm utan adress."""
    r, shas = klon
    monkeypatch.setattr(pool_evidence, "LEVERANSFORM_COMMIT", shas[0])
    _git("checkout", "-q", "annat_ursprung", cwd=r)
    huvud = _git("rev-parse", "HEAD", cwd=r).stdout.strip()
    with pytest.raises(gates.GateFailure):
        gates.gate_leveransform_i_historiken(r)
    ut = capsys.readouterr().out
    assert shas[0] in ut and huvud in ut


# ------------------------------------------------------------- inkopplingen

def _uppdatera_blocket():
    rader = (ROT / "deploy" / "compose.yml").read_text(encoding="utf-8").splitlines()
    start = next(i for i, l in enumerate(rader) if re.match(r"^  uppdatera:\s*$", l))
    slut = next((i for i in range(start + 1, len(rader))
                 if re.match(r"^  \S", rader[i])), len(rader))
    return "\n".join(rader[start:slut])


def test_uppdatera_steget_anropar_grinden():
    """Utan den har raden kan allt ovan vara gront medan grinden aldrig kors."""
    b = _uppdatera_blocket()
    assert "src/gates.py" in b


def test_grinden_kors_efter_pullen_i_samma_steg():
    """&& och inte en andra tjanst: grinden ska prova DEN klon pullen skrev."""
    b = _uppdatera_blocket()
    rad = next(l for l in b.splitlines() if "src/gates.py" in l)
    assert "pull --ff-only" in rad
    assert rad.index("pull --ff-only") < rad.index("src/gates.py")
    assert "&&" in rad[rad.index("pull --ff-only"):rad.index("src/gates.py")]


def test_ingangen_utifran_finns_och_gar_ut_med_ett():
    """Det uppdatera-steget faktiskt kor: python src/gates.py <klon>.

    Provas mot en grund klon av det riktiga repot - HEAD ar ratt, historiken
    saknas - sa att den riktiga konstanten anvands, inte en monkeypatchad.
    """
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        grund = Path(d) / "grund"
        kl = subprocess.run(["git", "clone", "-q", "--depth", "1",
                             f"file://{ROT}", str(grund)], capture_output=True)
        if kl.returncode != 0:
            pytest.skip("kunde inte klona arbetsklonen grunt")
        p = subprocess.run([sys.executable, str(ROT / "src" / "gates.py"), str(grund)],
                           capture_output=True, text=True, cwd=str(ROT))
    assert p.returncode == 1, p.stdout + p.stderr
    assert "STOPP" in p.stdout


def test_ingangen_utifran_gar_ut_med_noll_pa_arbetsklonen():
    p = subprocess.run([sys.executable, str(ROT / "src" / "gates.py"), str(ROT)],
                       capture_output=True, text=True, cwd=str(ROT))
    assert p.returncode == 0, p.stdout + p.stderr
    assert "OK" in p.stdout
