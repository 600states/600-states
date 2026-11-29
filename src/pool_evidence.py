"""Bevisfangst pa kandidatpoolen - fore urvalet.

Bevisfangsten hamtar sidan, och sidan bar rubriken. Rubriken ar
klassificerarens input. Darfor maste detta steg ligga fore urvalet, sa att de
600 kan valjas bland kandidater som faktiskt gar att lasa. Se FYND 003.

Cachen ar nycklad pa URL och delas mellan dygn: overlapp hamtas aldrig om.
Resumerbar - kan avbrytas och startas om.
"""
import csv, hashlib, json, re, sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_evidence import fetch_one, load_registry
import statepaths as sp
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import DATA

CACHE = DATA / "07_EVIDENCE" / "pool_titles.jsonl"

def load_cache(path=CACHE):
    out = {}
    if Path(path).exists():
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line); out[r["url"]] = r
    return out

def capture(pool, registry, budget=None, workers=12, path=CACHE):
    """Hamtar rubrik for de kandidater som saknas i cachen. Returnerar (nya, kvar)."""
    cache = load_cache(path)
    todo = [c for c in pool if c["url"] not in cache]
    if budget: todo = todo[:budget]
    if not todo:
        return 0, 0
    allowed = load_registry(registry)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        recs = list(ex.map(lambda c: fetch_one(c["url"], allowed), todo))
    with open(path, "a", encoding="utf-8") as fh:
        for r in recs:
            r.pop("_body", None)
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    cache = load_cache(path)
    return len(recs), sum(1 for c in pool if c["url"] not in cache)

def attach(pool, path=CACHE):
    """Satter page_title och evidence pa kandidaterna. Muterar posterna."""
    cache = load_cache(path)
    for c in pool:
        r = cache.get(c["url"], {})
        c["page_title"] = r.get("page_title") or ""
        c["http_status"] = r.get("http_status")
        c["content_sha256"] = r.get("content_sha256")
        c["evidence_retrieved_at"] = r.get("retrieved_at_utc")
    return pool

# BEVISFONSTRET. EN DEFINITION, OCH DEN LIGGER HAR - inte i basis(), inte i ett
# schema, inte i en docstring. Ett varde som star inuti en funktion gar inte att
# andra utan att lasa kod, och batchstorleken visade vad som hander nar samma
# tal skrivs pa tva stallen: 60 i koden, 50 i specen, i manader.
#
# GRANSEN VAR TIDIGARE HAMTNINGENS KALENDERDYGN I UTC. Den var fel. En hamtning
# 00:30 dygnet efter ar metodologiskt identisk med en 23:50 samma dygn - sidan
# har haft trettio minuter extra pa sig - och klippkanten vid midnatt betyder
# ingenting. Att i stallet hamta UNDER dygnet ar provat och forkastat: det
# fangar varje artikel noll till sextio minuter efter first mention, alltsa
# precis i fonstret dar rubriker skrivs om och stubbar blir artiklar, och det
# kraver en slinga som maste ga i aratal utan att missa en natt. Rotrisken den
# skulle skydda mot ar uppmatt till noll: 600 piloturler, atta manader, inga
# doda lankar.
#
# Beslut 2026-11-11. Hela kedjan acquire -> pool tar 15-20 minuter; tre timmar
# ar marginalen om nagot gar fel, inte malet.
FONSTER_TIMMAR = 3            # efter att observationsdygnet stangde, 24:00 UTC
KORNING_START_UTC = "00:05"   # avsedd start, klart fore 00:30; schemalaggningen byggs senare

# NIVAN GOLVET RAKNAR PA, som en strang och inte fyra kopior av den. Den stod
# som literal i serie(), i run_state och i revisionen, och det ar sa FYND 003
# uppstod: tva definitioner av samma vokabular.
FONSTERNIVAN = "CAPTURED_IN_WINDOW"
BEVISNIVAER = ("NO_EVIDENCE", "RETROSPECTIVE", "CONTEMPORANEOUS_ARCHIVE",
               FONSTERNIVAN)

def basis(c, day):
    """Bevisnivan for EN kandidat i v3.0-vagen. day ar observationsdygnet, YYYYMMDD.

    CAPTURED_IN_WINDOW galler nar hamtningen skedde EFTER observationens first
    mention och senast FONSTER_TIMMAR efter att dygnet stangde. Nivan het
    tidigare OBSERVED_AT_CAPTURE, vilket betydde "under dygnet" och inte langre
    ar sant om fonstret. Ett namn som beskriver fel sak ar ett pastaende.

    DEN UNDRE GRANSEN AR MED AVSIKT. En sida som hamtades innan historien fanns
    bar inte historien, hur tidigt vi an var. Saknas first_mention_utc gar den
    gransen inte att visa, och da far raden den svagare nivan - aldrig den
    starkare. Att faltet finns vaktas av gate_candidates, fore urvalet.

    BEVISET AR DEN HASHADE SIDAN, inte forsoket. fetch_one stamplar
    retrieved_at_utc aven nar hamtningen misslyckas, sa tidsstampeln ensam
    sager bara nar vi lasade. Utan content_sha256 finns inget bevis att datera.

    capture_state.basis() hor till pilotvagen, kan inte na den starka nivan
    och anropas aldrig harifran. Se FYND 011.
    """
    t = c.get("evidence_retrieved_at")
    if not t or not c.get("content_sha256"):
        return "NO_EVIDENCE"
    d = datetime.fromisoformat(t)
    if d.tzinfo is None:
        # Utan tidszon skulle astimezone() tolka stampeln i maskinens lokala tid
        # och ge ett svar som beror pa var programmet kors. Hellre stopp.
        raise ValueError(f"evidence_retrieved_at saknar tidszon: {t!r}")
    fm = c.get("first_mention_utc")
    if not fm:
        return "RETROSPECTIVE"
    forst = datetime.strptime(fm, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    stangde = datetime.strptime(day, "%Y%m%d").replace(tzinfo=timezone.utc) + timedelta(days=1)
    return (FONSTERNIVAN
            if forst < d.astimezone(timezone.utc) <= stangde + timedelta(hours=FONSTER_TIMMAR)
            else "RETROSPECTIVE")


# GOLVET FOR KANONISKT MEDLEMSKAP. Beslut 2026-11-13, PARAMETER_REGISTER 1.15
# och EVIDENCE_AND_PUBLICATION_SPEC 3.1.
#
# Uppmatt andel rader med innehallshash i de fyra v3-dygnen, samtliga
# retrospektiva: 94,3 % (2026/308), 95,5 % (309), 95,3 % (310), 94,2 % (315).
#
# TALET AR SATT MOT HAMTNINGENS FRAMGANGSGRAD, MEN MATT PA FEL FALT OM MAN
# MATER INNEHALLSHASHEN. I skarp drift hamtas dygnet 00:05-00:25, alltsa inne i
# fonstret: varje rad som far en innehallshash far da ocksa CAPTURED_IN_WINDOW,
# och de fyra talen ovan galler fortfarande som matt pa hur manga sidor som gar
# att hamta alls. Ett dygn hamtat i efterhand har daremot hog hashandel och noll
# fonsterandel - och det ar precis den skillnaden golvet finns till for att se.
# En innehallshash sager att vi HAR sidan, inte att vi hade den i tid.
#
# TALET AR RUNT MED AVSIKT, och det ar sjalva beviset. 0,90 ligger fyra
# procentenheter under den samsta uppmatta kvoten, alltsa klart under utfallen
# men inte anpassat till dem. Hade golvet statt pa 0,941 eller 0,94 hade det
# varit ett tal som lasts av mataren: en troskel trimmad sa att allt man redan
# producerat ramlar in ovanfor den. Ett runt tal gar inte att trimma i efterhand
# utan att synas.
#
# GOLVET HOJS ALDRIG. En hojning skulle gora redan numrerade dygn okanoniska i
# efterhand, och ordningstalet ar hashat och darmed permanent. Visar det sig for
# lagt ar svaret ett nytt kriterium med eget namn, aldrig ett nytt varde har.
GOLV_KANONISK = 0.90

# De tre falten v3.4 lade till. Ett manifest inne i serien som saknar dem gar
# inte att lanka och inte att numrera ur arkivet - se kedja(). Formerna star
# i src/statepaths.py; har star bara vad kedjan kraver av dem.
SERIEFALT = ("series", "canonical_index", "prev_canonical_sha256")

# COMMISSIONED kan inte raknas fram ur rader; den satts for verk utanfor den
# lopande serien och star da i filen. serie() avgor de tva den kan avgora.
SERIER = ("CANONICAL", "COMMISSIONED", "UNQUALIFIED")


# SERIENS FORSTA OBSERVATIONSDYGN. Serien startar 2026-12-01, State 2026/335.
#
# ETT DYGN FORE DETTA KAN ALDRIG BLI CANONICAL, hur hog andelen i fonstret an
# ar. Inkorningskorningarna gors mot det riktiga arkivet, och utan den har
# parametern blir den forsta av dem som rakar klara golvet verk nummer ett -
# varpa 1 december blir nummer tva. Ordningstalet hashas med manifestet, sa
# felet ar oaterkalleligt i samma ogonblick filen fryses, och enda vagen ut ar
# att skriva om varje dygn efter det.
#
# Skyddet lag tidigare i att inkorningen schemalagts efter bevisfonstret. Det
# ar en installning i en schemalaggare, inte en regel i koden: den som flyttar
# korningen en halvtimme ser inte vad hen flyttar.
#
# TALET STAR HAR, EN GANG. Bade korningen som skapar dygnet och kedjan som
# laser arkivet i efterhand gar genom i_serien(). Tva kontroller som bar var
# sitt datum ar tva datum den dag nagon andrar det ena.
SERIESTART = "20261201"           # 2026/335


# LEVERANSFORMENS VANDNING. Commiten som gjorde en observation per begaran
# till standardvagen, 2026-11-27. FYND 025.
#
# DEN STAR HAR FOR ATT DEN AR EN FRYST PARAMETER, inte en versionsuppgift:
# kedjan far inte kora pa en klon vars historik saknar den. Formen avgor om
# ett seriedygn uppfyller row_independence_required, och ett dygn kort i fel
# form gar inte att rata i efterhand - samma skal som ger SERIESTART sin
# plats tre rader upp.
#
# FULL SHA, inte kort. Ett kort prefix ar en prefixsokning: det kan bli
# tvetydigt nar repot vaxer, och en grind som slutar svara entydigt ar
# ingen grind. Lases av gate_leveransform_i_historiken och ingen annanstans.
LEVERANSFORM_COMMIT = "9a758b68b6fd284e17c8320146c25d59202da286"


def i_serien(dygn):
    """Hor dygnet till serien alls? YYYYMMDD i UTC, jamfort som strang.

    Strangjamforelsen ar ingen genvag: YYYYMMDD sorterar kronologiskt och ar
    formatet hela kedjan redan bar. Ett date()-objekt har vore ett andra satt
    att uttrycka samma ordning.
    """
    return str(dygn) >= SERIESTART


def serie(rader):
    """CANONICAL eller UNQUALIFIED for ett dygns manifestrader.

    Andelen ar rader med evidence_basis == CAPTURED_IN_WINDOW delat med antalet
    rader. Serien ar 600 verk fangade i fonstret, inte 600 verk vi rakar ha
    sidorna till: en innehallshash sager att vi HAR sidan, inte att vi hade den
    i tid. Ett retrospektivt dygn far aldrig vara ett av de 600, och pa
    hashandelen ar det omojligt att skilja fran ett dygn hamtat 00:05.

    INGET ANNAT INGAR. Inte http_status, inte evidence_sha256, inte orsaken
    till bortfallet, inte vems fel det var: skuldfragan hor inte hemma i
    berakningen. En rad ar fangad i fonstret eller inte.

    Noll rader ger UNQUALIFIED. Ett tomt dygn ar inte ett kanoniskt dygn, och
    ett undantag har skulle gora det till ett. Likasa ett dygn vars form inte
    bar faltet alls: det som inte sager nar det fangades sager inte att det
    fangades i tid.

    SERIESTARTEN PROVAS INTE HAR. Funktionen ar ren i raderna och vet inte
    vilket dygn de kommer fran; i_serien() ar den fragan, och bada vagarna -
    korningen i run_state och kedja() har - staller den fore denna.
    """
    if not rader:
        return "UNQUALIFIED"
    i_fonstret = sum(1 for r in rader
                     if (r.get("evidence_basis") or "").strip() == FONSTERNIVAN)
    return "CANONICAL" if i_fonstret / len(rader) >= GOLV_KANONISK else "UNQUALIFIED"


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _nyckel(namn):
    """(ar, dagnummer) ur ett katalognamn, eller None.

    Pilotserien heter STATE_001..STATE_010 och matchar darfor inte: den ar
    ersatt for validering och hor inte till den kanoniska serien.
    """
    m = re.fullmatch(r"STATE_(\d{4})_(\d{3})", namn)
    return (int(m.group(1)), int(m.group(2))) if m else None


def _dygn(ar, nr):
    return (date(ar, 1, 1) + timedelta(days=nr - 1)).strftime("%Y%m%d")


def _serie_i_fil(rader):
    """Serien for ett redan skrivet manifest.

    Star den i filen galler den: det ar den frysta posten, och COMMISSIONED gar
    inte att rakna fram. Saknas kolumnen - dygnen fore beslutet - raknas den
    fram ur raderna, for serie() ar en ren funktion av just dem och ger samma
    svar idag som den dagen.
    """
    stod = (rader[0].get("series") or "").strip() if rader else ""
    return stod or serie(rader)


def luckor(DATA, day):
    """Kalenderdygn utan fryst pre-manifest, fran SERIESTART till dygnet fore day.

    EN LUCKA STOPPAR INGENTING. Kedjan ar en kedja av kanoniska dygn, inte av
    kalenderdygn, sa en missad dag bryter den inte - och att stoppa nasta dygn
    skulle gora ett haveri till tva. Luckan ska synas, inte blockera.

    FUNKTIONEN BOR HAR, dar SERIESTART bor. Den lag forut privat i run_state
    och lastes av ingen: loggen den skriver har aldrig haft en lasare. Nu
    laser sajtbygget samma funktion, och den som publicerar ett pastaende om
    obruten produktion far inte rakna luckorna pa sitt eget satt - tva
    definitioner av en lucka ar FYND 004 i kalenderform.

    Dygnet SJALVT raknas inte: det har inte kort an nar fragan stalls.
    """
    d = datetime.strptime(SERIESTART, "%Y%m%d").date()
    slut = datetime.strptime(str(day), "%Y%m%d").date()
    ut = []
    while d < slut:
        dygn = d.strftime("%Y%m%d")
        if not sp.har_pre_manifest(Path(DATA), dygn):
            ut.append(dygn)
        d += timedelta(days=1)
    return ut


def kedja(DATA, day):
    """Arkivets kanoniska kedja fram till, men inte med, day.

    Returnerar (antal_kanoniska_fore, prev_canonical_sha256, brott).

    ORDNINGSTALET RAKNAS FRAM UR ARKIVET och skrivs sedan in i ett manifest som
    hashas, alltsa permanent. Darfor gar lanken bakat med: utan den skulle ett
    saknat manifest bara gora talet ett for litet, tyst, och felet skulle
    frysas in. Med den gar kedjan inte ihop och korningen stannar.

    Dygn fore SERIESTART ingar inte, varken i talet eller i brotten.

    ETT BROTT AR EN MOTSAGELSE MELLAN TVA FRYSTA FAKTA. En FRANVARO ar ingen
    motsagelse: ett dygn som aldrig frus ner ett pre-manifest blev aldrig ett
    verk, och det ar samma sak som ett dygn som aldrig kordes. Serien ar 600
    VERK och inte 600 datum i foljd, sa ett missat dygn kostar en dags
    fordrojning - och ett haveri som dessutom stoppade varje foljande natt
    gjorde en forlorad dag till en forlorad serie. A27a, 2026-11-27.

    Brott ar alltsa: ett dygn med tva former, ett manifest som inte gar att
    lasa, ett manifest inne i serien som saknar v3.4-falten, en lagrad lank
    som inte stammer mot filen fore den, och ett lagrat ordningstal som inte
    ar sin egen plats. Grinden avgor vad de kostar - den har funktionen
    raknar och rapporterar.
    """
    # Lasningen gar genom frozen(), som bade haller fast "ett dygn har en form"
    # och sager ifran nar den byter version. Den sista raden skrivs ut en gang
    # per aldre dygn, alltsa en gang per dygn i serien efter ett versionsbyte.
    # shortcut: brus i utskriften, inte i talen; gor frozen() tystbar om listan
    # blir lang nog att dolja grindarnas rader.
    gransen = (sp.year(day), sp.ordinal(day))
    brott, kanoniska = [], []
    for d in sorted((Path(DATA) / sp.GENERATION_DIR).glob("STATE_*")):
        nyckel = _nyckel(d.name)
        if not nyckel or nyckel >= gransen:
            continue
        # FORE SERIENS START RAKNAS INGENTING, inte ens en fil som sjalv sager
        # CANONICAL: den kan vara skriven innan parametern fanns. Dygnet lases
        # darfor inte alls, och det ar med avsikt aven for brotten - ett
        # avbrutet inkorningsdygn ska inte kunna stoppa seriens forsta dygn.
        if not i_serien(_dygn(*nyckel)):
            continue
        try:
            fil = sp.frozen(sp.pre_manifest(Path(DATA), _dygn(*nyckel)))
        except FileNotFoundError:
            # DYGNET BLEV ALDRIG ETT VERK. Katalogen finns for att nagot steg
            # hann skriva i den, men frysningen skedde inte. Det ar inte
            # skiljbart fran ett dygn utan katalog, och ingendera far stoppa
            # en senare natt. Luckan rapporteras av luckloggen i preflighten
            # och av publiceringens grind, inte har.
            continue
        except ValueError as e:
            # Tva former i samma katalog: tva frysta filer sager olika saker
            # om samma dygn, och vilken som galler ar inte kodens val.
            brott.append(f"{d.name}: {e}")
            continue
        try:
            rader = list(csv.DictReader(open(fil, encoding="utf-8")))
        except (OSError, UnicodeDecodeError, csv.Error) as e:
            # EN OLASBAR FIL FALLER MED BESKED. Ett okastat undantag har gav
            # en spargfoljd i stallet for en grindrad, och den som laser
            # loggen ska se vilket dygn det var.
            brott.append(f"{d.name}: {fil.name} gar inte att lasa: "
                         f"{type(e).__name__}: {e}")
            continue
        # FRAN SERIESTART KRAVS V3.4-FORMEN. A27c, 2026-11-27: ett fryst
        # manifest utan de tre falten raknades som CANONICAL - _serie_i_fil
        # raknar fram serien ur raderna - och BADA kontrollerna nedan hoppades
        # over, for den ena ar villkorad pa att faltet finns och den andra
        # godtog tom strang. Dygnet tog alltsa ett nummer utan att vara lankat,
        # tyst. Ett tal raknat ratt pa fel grund, FYND 014:s form.
        #
        # Fallbacken i _serie_i_fil star kvar oforandrad: den ar ratt for
        # dygnen som frystes fore beslutet, och de ligger alla fore SERIESTART
        # - dar den har slingan aldrig tittar.
        huvud = rader[0] if rader else {}
        saknade = [k for k in SERIEFALT if k not in huvud]
        if saknade:
            brott.append(f"{d.name}: {fil.name} "
                         + ("ar tom" if not rader
                            else "saknar " + ", ".join(saknade))
                         + " - fran SERIESTART kravs v3.4-formen")
            continue
        if _serie_i_fil(rader) == "CANONICAL":
            kanoniska.append((d.name, fil, rader))

    forra = None
    for plats, (namn, fil, rader) in enumerate(kanoniska, 1):
        huvud = rader[0]
        vantad = _sha(forra) if forra else ""
        # Falten FINNS, sedan A27c: slingan ovan slapper inte in ett dygn
        # utan dem. Darfor provas de rakt, utan villkor och utan att tom
        # strang godtas - ett kanoniskt dygn inne i serien bar sitt nummer
        # och sin lank, annars ar talet inte raknat ur arkivet.
        star = (huvud["prev_canonical_sha256"] or "").strip()
        if star != vantad:
            brott.append(f"{namn}: lanken bakat ar {star[:16] or 'tom'}, "
                         f"filen fore ar {vantad[:16] or 'ingen'}")
        if (huvud["canonical_index"] or "").strip() != f"{plats:03d}":
            brott.append(f"{namn}: bar ordningstal "
                         f"{huvud['canonical_index'] or '(tomt)'}, "
                         f"men ar nummer {plats:03d} i arkivet")
        forra = fil
    return len(kanoniska), (_sha(forra) if forra else ""), brott
