"""Grind fore radering: spegelbilden av tools/fore_push.py.

fore_push.py haller tillbaka det som inte far ut ur repot. Den har haller
tillbaka det som inte far bort ur arkivet, och ORDNINGEN ar hela poangen:
provet gar fore flytten, inte efter.

Uppmatt 2026-12-04: 32 filer togs ur arkivet, och forst darefter
kontrollerades att config.py:39 pekar pa en av mapparna. Det gick bra. Att det
gick bra var inte en grinds fortjanst, for det fanns ingen grind.

Tva prov, bada fore varje flytt:

1. NAMNET. Varje del av sokvagen relativt arkivet - filnamnet OCH varje
   katalognamn ovanfor det - soks som delstrang i src/, tools/, tests/ och
   config.py. Katalognamnen maste med: felet ovan var filer i en mapp som koden
   namner, och ett prov som bara laser filnamnet hade sluppit igenom precis det
   fall grinden finns for.
2. KOPIAN. En fil flyttas bara om en bit-identisk kopia (sha256) ligger kvar i
   arkivet efter flytten. _to_delete/ raknas inte som arkivet, och inte heller
   de andra filerna i samma korning: en kopia som sjalv star pa tur ar ingen
   kopia.

Faller nagot av dem: varje traff skrivs ut med fil och radnummer, felkod 1, och
INGENTING flyttas - inte heller de sokvagar som klarade sina egna prov. En
delvis utford radering ar det tillstand grinden finns for att undvika.

Ingen fil raderas nagonsin har. Den flyttas till _to_delete/<ar-manad-dag>/ med
samma relativa sokvag under den, och raderingen ar darefter en manniskas
beslut, taget pa en manifestrad som sager sha256, ursprunglig sokvag och
tidpunkt.

Datumstampeln ar ingen dygnsharledning. Den matter NAR en flytt gjordes, som
fetch_evidence stamplar retrieved_at_utc, och den valjer inget dygn som
produceras: reglernas enda funktion for det, statepaths.senast_stangda_dygnet,
har ingenting med en flytt ur arkivet att gora.
"""
import hashlib
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "src"))
import config
from atomic import atomic_write

KOD = ("src", "tools", "tests", "config.py")
STAGING = "_to_delete"
MANIFEST = "MANIFEST.tsv"


def kodfiler(repo):
    """Filerna vars innehall namnet provas mot. Binarer hoppas over senare."""
    for post in KOD:
        p = repo / post
        if p.is_file():
            yield p
        elif p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file():
                    yield f


def namndelar(rel):
    """Filnamnet och varje katalognamn ovanfor det, utan dubbletter."""
    return list(dict.fromkeys(rel.parts))


def namnmonster(namn):
    """Namnet som eget ord, inte som delstrang mitt inne i ett annat.

    Uppmatt under bygget 2026-12-04: ren delstrangssokning pa katalognamnet
    "under" gav 93 traffar i src/, tools/ och tests/ - loptext som
    "observationsdygnet" och "underkatalog", inte en enda referens till
    katalogen. En grind som skriver 93 rader loptext ar en grind man slutar
    lasa, och en grind man slutar lasa ar ingen grind; samma matning som gjorde
    att fore_push.py inte provar leverantorens listpris.

    Gransen ar \\w och bindestreck pa bada sidor. En katalog som config.py
    namner i klartext traffar fortfarande - det ar fallet grinden finns for -
    men ett namn som rakar sta inuti ett langre ord gor det inte.

    Inget verkligt arkivnamn star utskrivet i den har filen, och det ar inget
    pyntskal: grinden laser tools/, sa ett namn skrivet har hade traffat sig
    sjalvt vid varje korning pa just den katalogen. Samma fel som punkt 3 i
    fore_push.py - en kontroll som faller pa ordet faller pa sin egen regelbok.
    """
    return [(n, re.compile(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])")) for n in namn]


def namntraffar(repo, namn):
    """(namn, fil, radnr, rad) for varje forekomst."""
    monster = namnmonster(namn)
    for f in kodfiler(repo):
        try:
            data = f.read_bytes()
        except OSError:
            continue
        if b"\0" in data:
            continue                    # binar fil: inga rader att prova
        for radnr, rad in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
            for n, rx in monster:
                if rx.search(rad):
                    yield n, f, radnr, rad


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for bit in iter(lambda: fh.read(1 << 20), b""):
            h.update(bit)
    return h.hexdigest()


def arkivfiler(arkiv):
    """Arkivets filer utom staging. Det som star pa tur ar inte arkivet."""
    for rot, kataloger, filer in os.walk(arkiv):
        kataloger[:] = [k for k in kataloger if (Path(rot) / k) != (arkiv / STAGING)]
        for f in filer:
            yield Path(rot) / f


def finns_kopia(mal, arkiv, flyttas):
    """Ligger en bit-identisk kopia av mal kvar i arkivet EFTER flytten?

    Storleken sallar forst, sha256 avgor. Bara kandidater med exakt ratt
    storlek hashas - annars laser grinden hela arkivet for varje fil.
    """
    digest = sha256(mal)
    storlek = mal.stat().st_size
    for annan in arkivfiler(arkiv):
        if annan in flyttas:
            continue                    # lamnar arkivet i samma korning
        try:
            if annan.stat().st_size != storlek:
                continue
        except OSError:
            continue
        if sha256(annan) == digest:
            return digest, annan
    return digest, None


def slut(kod):
    """Felkoden pa egen rad, i stdout.

    En korning som gar genom ett ror - tee, less, en logg - tappar exitkoden
    for den som laser loggen efterat. Koden skrivs darfor ut OCKSA som text,
    och returneras anda: raden ar for lasaren, exitkoden for skalet.
    """
    print("FELKOD {}".format(kod))
    return kod


def main(argv):
    # En sokvag kan bara vilka tecken som helst, och terminalen pa Windows ar
    # cp1252. Utan detta dor utskriften mitt i en rapport om en stoppad flytt.
    sys.stdout.reconfigure(errors="backslashreplace")
    if not argv:
        print("Anvandning: fore_radering.py <sokvag i arkivet> [...]")
        print("Provar namn och kopia, flyttar sedan till "
              + STAGING + "/<ar-manad-dag>/.")
        return slut(2)

    arkiv = config.require_data().resolve()
    fall = []

    # Sokvagarna vidgas till filer. En katalog ar ingen enhet att flytta: det
    # ar filerna i den som ska provas, en i taget, och manifestet har en rad
    # per fil.
    mal = []
    for arg in argv:
        p = Path(arg)
        p = (p if p.is_absolute() else arkiv / p).resolve()
        if arkiv not in p.parents:
            fall.append(("utanfor arkivet", p, "ligger inte under " + str(arkiv)))
        elif not p.exists():
            fall.append(("finns inte", p, "ingen sadan fil eller katalog"))
        elif p == (arkiv / STAGING) or (arkiv / STAGING) in p.parents:
            fall.append(("redan i staging", p, "ligger redan under " + STAGING + "/"))
        elif p.is_dir():
            inne = sorted(f for f in p.rglob("*") if f.is_file())
            if not inne:
                fall.append(("tom katalog", p, "inga filer att flytta"))
            mal.extend(inne)
        else:
            mal.append(p)
    mal = sorted(dict.fromkeys(mal))

    dag = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    bas = arkiv / STAGING / dag

    # Prov 1: namnet, med varje katalognamn ovanfor filen.
    namn = list(dict.fromkeys(d for m in mal for d in namndelar(m.relative_to(arkiv))))
    for n, f, radnr, rad in namntraffar(HERE.parent, namn):
        fall.append(("namnet star i koden",
                     "{}:{}".format(f.relative_to(HERE.parent).as_posix(), radnr),
                     '"{}" i: {}'.format(n, rad.strip()[:160])))

    # Prov 2: kopian, och att platsen i staging ar ledig.
    flyttas = set(mal)
    hashar = {}
    for m in mal:
        digest, kopia = finns_kopia(m, arkiv, flyttas)
        hashar[m] = digest
        if kopia is None:
            fall.append(("ingen kopia kvar", m.relative_to(arkiv).as_posix(),
                         "sha256 " + digest[:16] + " finns ingen annanstans i arkivet"))
        dit = bas / m.relative_to(arkiv)
        if dit.exists():
            fall.append(("platsen upptagen", m.relative_to(arkiv).as_posix(),
                         "finns redan: " + str(dit)))

    if fall:
        for sort, var, detalj in fall:
            print("FALL  {:<22} {}".format(sort, var))
            print("      " + detalj)
            print()
        print("GRINDEN FALLER: {} traffar. Ingenting flyttat.".format(len(fall)))
        return slut(1)

    # Manifestet skrivs om efter VARJE flyttad fil, atomiskt. Ett avbrott mitt
    # i lamnar da ett manifest som beskriver exakt de filer som faktiskt har
    # flyttats - ett manifest skrivet forst hade ljugit om en avbruten korning,
    # och ett skrivet sist hade tappat alltihop.
    manifest = bas / MANIFEST
    rader = (manifest.read_text(encoding="utf-8").splitlines() if manifest.exists()
             else ["# sha256\tursprunglig_sokvag\ttidpunkt_utc"])
    for m in mal:
        dit = bas / m.relative_to(arkiv)
        dit.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(m), str(dit))
        rader.append("{}\t{}\t{}".format(
            hashar[m], m.relative_to(arkiv).as_posix(),
            datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
        with atomic_write(manifest) as fh:
            fh.write("\n".join(rader) + "\n")
        print("FLYTTAD  " + m.relative_to(arkiv).as_posix())

    print("\n{} filer flyttade till {}".format(len(mal), bas))
    print("Manifest: {}".format(manifest))
    print("Ingenting raderat. Raderingen ar ditt beslut, pa manifestets rader.")
    return slut(0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
