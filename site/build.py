"""Bygger den publika sidan till en uppladdningsbar mapp.

    python site/build.py            -> site/dist
    python site/build.py <malmapp>  -> dit du pekar

Repot bar sidan, inte dess innehall. data.js och de fyra renderingarna
genereras hit ur dataarkivet vid varje bygge, av samma skal som resten av
koden: bevis ligger i bevisrepot och verken ar inte MIT-licensierade. Se
COPYRIGHT.md. Sokvagen till arkivet kommer ur STATES_DATA, aldrig hardkodad.

Malmappen blir exakt det som ska ligga i public_html. Ingenting annat.
"""
import html as html_mod
import io, json, os, re, shutil, subprocess, sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import config
import statepaths as sp
import pool_evidence
# Rutnatets bredd, ur Grid Specification v1.0 dar renderingen hamtar den.
# Rutlistan raknar rad och kolumn med samma tal som lagger ut rutorna i bilden:
# en egen bredd har hade kunnat peka ut en annan plats an verket visar.
from render import COLS as RUTOR_X

HERE = Path(__file__).resolve().parent


def _d(day: str) -> date:
    """YYYYMMDD -> datum. Samma strang som kedjan raknar sina dygn ur."""
    return datetime.strptime(day, "%Y%m%d").date()

DAYS = ["001", "002", "003", "004"]     # kalibreringsdygnen sidan visar
FIELD_DAY = "001"                       # dygnet bakom det klickbara faltet


def manifest_for(state_dir: Path, day: str) -> Path:
    """Nyaste konsensusmanifestet for dygnet. Versionen globbas: arkivet star
    pa v3.1 medan statepaths.py redan pekar pa v3.2, och sidan ska inte ga
    sonder pa den skillnaden."""
    found = sorted(state_dir.glob("600_STATES_????_%s_EMOTION_COLOR_MANIFEST_v*_CONSENSUS.csv" % day))
    if not found:
        raise SystemExit("hittar inget konsensusmanifest i " + str(state_dir))
    return found[-1]


def pre_manifest_for(state_dir: Path, day: str) -> Path:
    """Nyaste pre-manifestet for dygnet. Versionen globbas av samma skal som
    ovan, och skalet ar harskarpare: sidan bygger datafiler for tre dygn som
    star pa var sin version - 001 pa v3.1, 315 pa v3.3, 335 pa v3.4 - medan
    sp.pre_manifest() ar hardkodad pa v3.4 och hade svarat nej for tva av dem."""
    found = sorted(state_dir.glob("600_STATES_????_%s_PRE_EMOTION_MANIFEST_v*.csv" % day))
    if not found:
        raise SystemExit("hittar inget pre-manifest i " + str(state_dir))
    return found[-1]


# Den svagaste bevisnivan, hamtad ur pool_evidence eget vokabular och inte
# skriven en femte gang - FYND 003 uppstod just sa. BEVISNIVAER ar en stege
# fran svagast till starkast, och bara den svagaste far sakna bevishash.
INGET_BEVIS = pool_evidence.BEVISNIVAER[0]
HEXHASH = re.compile(r"^[0-9a-f]{64}$")


# Dygnet bakom talet pa 600 LABS. Ett annat dygn an faltets, sa talet kan inte
# lasas ur data.js payload - det raknas ur dygnets eget manifest, pa samma falt.
# Dygnet star ocksa i spannets namn i labs.html: andras konstanten harunder utan
# att prosan foljer med, hittar bygget inget span och stannar. Det ar avsikten.
LABS_DAY = "308"
LABS_DIR = "STATE_2026_308"

# Kalibreringsverket med en egen sida och en egen adress. Dygnet ar INTE ett
# seriedygn och far darfor inte ligga i startsidans falt: faltet ar dygn 001 och
# tre av sidans tal raknas ur det. Tva dygn i samma widget vore tvetydigheten
# tillbaka. Nyckeln ar arkivets katalognamn, dygnet det som star i filnamnen.
SIDA_315 = "state-2026-315.html"
# DYGNET SOM INTE BLEV ETT VERK. 2026/357 frystes INCOMPLETE_SOURCE och
# producerade inget; sidan sager vad som hande och bar dygnets bevis.
# Den byggs som SIDA_315: utanfor serien, utan manifest, och den fylls
# inte - sidan har ingen data-span, sa bygget kan inte satta ett varde
# dar inget varde finns. Seriens langd och verkens numrering ror den inte.
SIDA_357 = "state-2026-357.html"

# DYGN SOM INTE BLEV ETT VERK, och som darfor star i verkslistan utan att
# raknas som ett. Nyckeln, dygnet som sidan skriver det, och det korta skalet
# listan visar. Sidan de lankar till ar verkets_sida() pa samma nyckel, precis
# som for ett verk - adressen foljer dygnet, inte utfallet.
#
# LISTAN BOR HAR och inte i luckor(): den funktionen laser arkivet och svarar
# pa om ett dygn har kort, medan den har sager vad SIDAN ska visa om ett dygn
# som inte blev ett verk. Tva olika fragor, och att lata den ena svara pa den
# andra vore FYND 004 en gang till.
UTAN_VERK = {
    "2026_357": ("23 December 2026",
                 "One of the day&rsquo;s 96 source files was absent when the "
                 "archive froze it, so the day was frozen incomplete and "
                 "nothing was produced from it."),
}
NYCKEL_315 = "2026_315"
DYGN_315 = "315"

# SERIENS DYGN. Raderna harunder stod forut som tva block med fyra konstanter
# var, och kommentaren lovade en slinga den dag det fanns en handfull dygn att
# generalisera ur. Nu ar de tre, och ett tredje block vore tolv rader som bara
# skiljer sig i ett tal.
#
# DYGNET STAR EN GANG PER POST. Nyckeln och ordningstalet raknas ur det med
# samma funktioner som kedjan bygger sina filnamn med, och sidnamnet ur
# nyckeln med verkets_sida() dar listan anvands. Flera stavningar av samma
# dygn vore FYND 004 i datumform - det ar samma skal som forut, nu for tre.
#
# 315 STAR UTANFOR OCH SKA GORA DET. Kalibreringsverket ar inget seriedygn:
# listan styr vilka sidor som byggs och vilket dygn startsidan lankar till,
# och dar hor det inte hemma.
SERIEN = [{"dag": d, "nyckel": sp.state_key(d), "dygn": "%03d" % sp.ordinal(d)}
          for d in ("20261201", "20261202", "20261203", "20261204", "20261205",
                    "20261206", "20261207", "20261208", "20261209",
                    "20261210", "20261211", "20261212", "20261213", "20261214", "20261215", "20261216", "20261217", "20261218", "20261219", "20261220", "20261221", "20261222", "20261224", "20261225", "20261226", "20261227", "20261228", "20261229", "20261230", "20261231")]

# ETT VERK FAR ALDRIG TA MER AN HALVA FONSTRETS SYNLIGA HOJD. Regeln galler
# bade startsidan och states.html, och darfor star talet HAR och ingen
# annanstans: skrivet i var sidas stilmall vore det samma matt pa tva stallen,
# och tva matt som ska vara ett glider isar den dag bara det ena andras -
# FYND 004:s form, den har gangen i CSS.
#
# Priset ar att talet bara gar att granska i bygget och inte dar sidan skrivs.
# Det priset bars av provet, som haller de byggda sidornas :root mot kallans
# enda forekomst - inte av att flytta filen.
VERK_TAK = "50svh"


def distinkta_farger(data_root: Path, day: str, katalog: str) -> int:
    """Distinkta hexvarden i ett dygns konsensusmanifest."""
    import csv
    m = manifest_for(data_root / "08_V3_STATES" / katalog, day)
    rader = list(csv.DictReader(io.open(m, encoding="utf-8", newline="")))
    if len(rader) != 600:
        raise SystemExit("vantade 600 rader i %s, fick %d" % (m.name, len(rader)))
    return len({r["hex"].strip().lower() for r in rader})


def reproducerar(data_root: Path, nyckel: str, day: str) -> int:
    """Hur manga av dygnets 600 rutor fargprotokollet raknar fram pa nytt.

    Sidan for 2026/315 pastar att fargen reproducerar. Talet raknas darfor vid
    varje bygge, ur det frysta manifestet i arkivet, med samma funktion som
    renderar - aldrig skrivet for hand. Slutar dygnet reproducera sager sidan
    det sjalv i stallet for att fortsatta pasta motsatsen.

    Samma falt som tests/test_color_protocol.py provar for dygn 001: kolumnen
    hex i det frysta manifestet, mot hex_of_row ur de fyra protokollfalten.
    """
    import csv
    sys.path.insert(0, str(HERE.parent / "src"))
    from color_protocol import hex_of_row
    m = manifest_for(data_root / "08_V3_STATES" / ("STATE_" + nyckel), day)
    rader = list(csv.DictReader(io.open(m, encoding="utf-8", newline="")))
    if len(rader) != 600:
        raise SystemExit("vantade 600 rader i %s, fick %d" % (m.name, len(rader)))
    return sum(1 for r in rader if hex_of_row(r).upper() == r["hex"].upper())


def render_for(state_dir: Path, day: str) -> Path:
    found = sorted(state_dir.glob("600_STATES_????_%s_v*_CONSENSUS.png" % day))
    if not found:
        raise SystemExit("hittar ingen rendering i " + str(state_dir))
    return found[-1]


def _block(html: str, namn: str):
    """Ett element markt data-when-<namn>, med sin indragning.

    Fem taggar racker, och de ar de fem sidan faktiskt bar ett pastaende
    i: ett stycke, ett block, en mening inne i ett stycke, en punkt i en
    lista och en lank till ett verk. Ett anspraak som star mitt i en
    mening ska inte behova en egen rubrik for att ga att valja bort.

    Lanken kom till med hjaltens andra ruta: det verket ar ett pastaende
    om att serien har mer an ett verk, och den dagen det ar seriens enda
    ar rutan samma dubblering som sidan annars faller pa."""
    return re.search(r"[ \t]*<(p|div|span|li|a)\b[^>]*\bdata-when-%s\b[^>]*>.*?</\1>\n?"
                     % namn, html, re.S)


def valj(html: str, sida: str, aktiv, alternativ) -> str:
    """Behall ETT av sidans data-when-block och ta bort de ovriga.

    BADA TEXTERNA STAR I KALLFILEN. Ett seriedygn kan bli CANONICAL eller
    UNQUALIFIED och vilket det blir vet ingen i forvag; en sida som bara bar
    det ena utfallet publicerar ett osant pastaende den dag dygnet gar den
    andra vagen. Bygget VALJER darfor mellan texter som gar att lasa i
    kallfilen, i stallet for att satta ihop en mening sjalvt - en mening som
    bara finns i bygget gar inte att granska dar sidan skrivs.

    Samma mekanism bar bevislaget, som ar tre tillstand och inte tva, och
    signaturen, som ar ett eget bevis i en egen post.

    aktiv=None tar bort alla alternativ. Saknas ett block stannar bygget: ett
    bortfallet block ar ett utfall sidan inte langre kan uttrycka, och det ska
    inte ga att tappa bort tyst.

    shortcut: grinden kraver ETT block per utfall, inte varje forekomst. Star
    samma utfall pa tva stallen och det ena tas bort byggs sidan anda, med
    utfallet sagt en gang i stallet for tva. Uppgradera den dagen sidan har
    fler an tva utfall att halla reda pa, eller nar ett bortfall har kostat
    nagot - en rakning per namn i bygget vore sidans layout skriven har.
    """
    for namn in alternativ:
        if not _block(html, namn):
            raise SystemExit("hittar inget data-when-%s-block i %s - sidan kan "
                             "inte langre saga det utfallet" % (namn, sida))
    # ALLA forekomster, inte den forsta: ett utfall kan behova sagas bade i
    # ingressen och i brodtexten, och ett kvarlamnat block vore sidan som
    # pastar bada utfallen samtidigt.
    for namn in alternativ:
        while True:
            m = _block(html, namn)
            if not m:
                break
            behall = re.sub(r"\s+data-when-%s\b" % namn, "", m.group(0)) if namn == aktiv else ""
            html = html[:m.start()] + behall + html[m.end():]
    return html


def fyll(html: str, sida: str, namn: str, varde) -> str:
    """Ett span i kallfilen, ifyllt av bygget. Samma form som data-tests."""
    html, n = re.subn(r"(<span data-%s>)[^<]*(</span>)" % namn,
                      lambda m: m.group(1) + str(varde) + m.group(2), html, count=1)
    if n != 1:
        raise SystemExit("hittar ingen plats for %s i %s" % (namn, sida))
    return html


def fyll_css(html: str, sida: str, namn: str, varde: str) -> str:
    """En egenskap i sidans :root, satt av bygget. Samma arende som fyll().

    Ett span gar inte att stoppa in i en stilmall, sa platsen ar egenskapen
    sjalv: sidan deklarerar den med ett vardelost varde, och bygget skriver
    det riktiga. Saknas deklarationen stannar bygget - en sida som tappat
    den skulle rakna med en egenskap som inte finns, och i CSS ar det inget
    fel utan en tyst nolla.
    """
    html, n = re.subn(r"(--%s:)[^;]*(;)" % namn,
                      lambda m: m.group(1) + varde + m.group(2), html, count=1)
    if n != 1:
        raise SystemExit("hittar ingen plats for --%s i %s" % (namn, sida))
    return html


MENY_MARKUP = ("<!-- MENY -->", "<!-- /MENY -->")
MENY_CSS = ("/* MENY */", "/* /MENY */")


def meny_omrade(html: str, sida: str, markor) -> tuple:
    """Var menyomradet borjar och slutar i en sida. Tva index, inte texten.

    MARKORERNA AR KOMMENTARER, en i markupen och en i stilmallen, och de star
    i var sida for sig. Saknas de stannar bygget: en sida utan menyomrade
    hade byggts utan meny, och det ar precis sa verkssidorna blev utan en.
    """
    start, slut = markor
    i = html.find(start)
    if i < 0:
        raise SystemExit("%s saknar menyns markor %s" % (sida, start))
    if html.find(start, i + 1) >= 0:
        raise SystemExit("%s bar %s tva ganger - da gar det inte att veta "
                         "vilket omrade som ar menyn" % (sida, start))
    j = html.find(slut, i + len(start))
    if j < 0:
        raise SystemExit("%s saknar menyns markor %s" % (sida, slut))
    return i + len(start), j


def meny_for(kalla: str, sida: str) -> str:
    """Menyns markup for en sida, med den aktiva lanken markerad.

    AKTIV SIDA AR DEN LANK SOM PEKAR PA DEN. Harledningen ersatter en tabell
    over sidor och menyposter: en tabell hade behovt skrivas om varje gang
    menyn fick en post, och den dagen nagon glomde det hade fel post lyst.
    Startsidan far ingen markering - menyn lankar inte till den - och inte
    ett verk heller, som inte ar en av menyns sidor.
    """
    a, b = meny_omrade(kalla, "index.html", MENY_MARKUP)
    bit = kalla[a:b]
    lank = '<a href="/%s"' % sida
    if lank in bit:
        bit, n = re.subn(re.escape(lank), lank + ' aria-current="page"', bit)
        if n != 1:
            raise SystemExit("menyn lankar %d ganger till %s - da markeras "
                             "mer an en post som den oppna sidan" % (n, sida))
    return bit


def satt_meny(html: str, sida: str, kalla: str) -> str:
    """Menyns markup och regler fran index.html in i en sida.

    ETT MENYOMRADE, INTE FYRA. Sidorna bar menyn fardig, for de ska ga att
    spara och oppna ensamma, men den skrivs pa ett enda stalle. Fyra
    handskrivna kopior gled isar: labs.html saknade logotypens hemetikett
    och verkssidorna saknade raden helt.
    """
    a, b = meny_omrade(kalla, "index.html", MENY_CSS)
    for markor, ny in ((MENY_MARKUP, meny_for(kalla, sida)),
                       (MENY_CSS, kalla[a:b])):
        i, j = meny_omrade(html, sida, markor)
        html = html[:i] + ny + html[j:]
    # Grinden: en meny, en aktiv post. Ett omrade som inte bytts ut - eller
    # bytts ut mot fel sak - ska inte ga att tappa tyst.
    n = html.count('<nav class="t-nav"')
    if n != 1:
        raise SystemExit("%s bar %d navigationsrader efter menyn, ska bara en"
                         % (sida, n))
    k = html.count('aria-current="page"')
    if k > 1:
        raise SystemExit("%s markerar %d menyposter som oppen sida" % (sida, k))
    return html


def fyll_mall(text: str, sida: str, varden: dict) -> str:
    """Fyll {v-namn} i kallfilens text med arkivets varden.

    SAMMA ARENDE SOM fyll(): meningen star i kallfilen och bygget satter
    bara vardena. Spannet racker inte overallt - en adress, en bildfil och
    en alternativtext ar attribut, inte text, och ett span gar inte att
    stoppa in i ett attribut. Prefixet v- gor platshallaren omojlig att
    forvaxla med en klammerparentes i sidans CSS eller skript, sa grinden
    nedan kan leta efter kvarglomda platshallare utan falska traffar.

    Saknas en platshallare stannar bygget: ett varde utan plats ar ett
    varde sidan inte langre visar, och det ska inte ga att tappa tyst.
    """
    for namn, varde in varden.items():
        bit = "{v-%s}" % namn
        if bit not in text:
            raise SystemExit("hittar ingen plats for %s i %s" % (bit, sida))
        text = text.replace(bit, html_mod.escape(str(varde), quote=True))
    return text


def gate_obeskuret(html: str, sida: str) -> None:
    """Verket far aldrig beskaras. Bildrutorna har verkets egen form, 3:2, sa
    det finns ingen yta att skara bort - och darfor heller ingen object-fit.
    Provet galler hjaltens bada rutor, ocksa den som bar ett kalibreringsverk.

    TVA SATT ATT TAPPA DET, och grinden provar bada. Rutan kan bli av med sin
    aspect-ratio, och da kommer hojden ur radsparet i stallet for ur verket
    medan .tile klipper det som inte far plats. Eller sa kan nagon satta
    object-fit:cover pa bilden, och da fylls rutan genom att kanter skars
    bort - tyst, i en ruta som ser riktig ut. Det ar skalet till att provet
    star i bygget och inte i ogat: ingetdera syns pa sidan, bara i filen.
    """
    # BADA RUTORNA PROVAS. Den nedre ar en lank nar den bar ett publicerat
    # verk och en div nar den bar ett kalibreringsverk, sa taggen duger inte
    # att kanna igen dem pa - klassen gor det. Antalet ar tva efter valj(),
    # alltid: en grind som nojer sig med att hitta EN ruta slapper igenom den
    # dagen den andra tappas.
    rutor = re.findall(r'<(?:a|div)\b[^>]*\bclass="[^"]*\bt-pic\b[^"]*"', html)
    if len(rutor) != 2:
        raise SystemExit("%s: hjalten ska bara tva bildrutor, hittar %d - "
                         "grinden kan inte prova en ruta som inte star dar"
                         % (sida, len(rutor)))
    css = re.search(r"<style>(.*?)</style>", html, re.S)
    if not css:
        raise SystemExit("hittar ingen stilmall i " + sida)
    regler = [(s.strip(), re.sub(r"\s+", "", d))
              for s, d in re.findall(r"([^{}]+)\{([^{}]*)\}", css.group(1))]
    if not any(".t-pic" in s and "aspect-ratio:3/2" in d for s, d in regler):
        raise SystemExit("%s: hjaltens bildrutor saknar aspect-ratio:3/2 - "
                         "utan den kommer rutans hojd nagon annanstans ifran "
                         "an ur verket, och .tile klipper resten" % sida)
    for s, d in regler:
        if "object-fit:cover" in d and re.search(r"\.t-pic\b|\.pic\b|\.second\b", s):
            raise SystemExit("%s: regeln \"%s\" satter object-fit:cover pa en "
                             "verksbild - den fyller rutan genom att skara bort "
                             "verkets kanter" % (sida, s))


def fyll_verkssidan(html: str, sida: str, f: dict) -> str:
    """Ett verks egen sida: valjer sina block och fyller sina tal ur arkivet.

    EN IFYLLNING, INTE EN PER DYGN. Raderna stod forut inne i grenen for
    2026/335. Nar seriens andra dygn fick sin sida fanns tva vagar: kopiera
    dem, eller lyfta ut dem. En kopia ar tva definitioner av vad en verkssida
    ar, och de hade glidit isar den dag bara den ena ratades - FYND 004:s
    form, den har gangen i bygget. Sidorna ar likadana for att de fylls av
    samma funktion, inte for att nagon holl dem lika.
    """
    # Sidan valjer sina texter ur arkivets falt och fyller sina tal.
    html = valj(html, sida, "canonical" if f["series"] == "CANONICAL"
                else "unqualified", ("canonical", "unqualified"))
    # ETT BEVISLAGE, INTE TRE. step_site slapper inget dygn till sidan
    # utan forankrad stampel (gate_forankrad_stampel), sa de tva ovriga
    # lapparna kunde aldrig renderas. valj() star kvar for att den
    # stannar bygget om blocket forsvinner. FYND 030.
    html = valj(html, sida, "anchored", ("anchored",))
    html = valj(html, sida, "signed" if f["signatur"] else "unsigned",
                ("signed", "unsigned"))
    for namn, nyckel in (("state-id", "state_id"), ("observed", "observerat"),
                         ("window", "fonster"), ("floor", "golv"),
                         ("sha", "sha"), ("distinct", "distinkta")):
        html = fyll(html, sida, namn, f[nyckel])
    if f["series"] == "CANONICAL":
        html = fyll(html, sida, "index", f["index"])
    html = fyll(html, sida, "stamp-at", f["stamplad_at"])
    html = fyll(html, sida, "anchor", f["forankring"])
    if f["signatur"]:
        html = fyll(html, sida, "signature", f["signatur"])
    # TVA GRINDAR SOM FANGAR DET JAG GLOMMER. Ett kvarlamnat block ar
    # tva utfall pa en sida; ett tomt span ar ett pastaende utan tal.
    # Bada faller bygget i stallet for att ligga ute.
    kvar = sorted(set(re.findall(r"data-when-[a-z]+", html)))
    if kvar:
        raise SystemExit("%s bar kvar ovalda block: %s" % (sida, kvar))
    kvar = sorted(set(re.findall(r"<span data-[a-z-]+>&mdash;</span>", html)))
    if kvar:
        raise SystemExit("%s bar tomma span: %s" % (sida, kvar))
    print("  %-14s %s, forankrad: %s, signatur: %s"
          % ("sidan:", f["series"], "ja" if f["forankring"] else "nej",
             "ja" if f["signatur"] else "nej"))
    return html


def gate_inga_platshallare(html: str, sida: str) -> None:
    """Ingen {v-namn} far ligga kvar. En platshallare ute ar ett tomt tal."""
    kvar = sorted(set(re.findall(r"\{v-[a-z-]+\}", html)))
    if kvar:
        raise SystemExit("%s bar kvar ofyllda platshallare: %s" % (sida, kvar))


def luckans_logg(dygn: str) -> str:
    """Forsta raden i _LUCKOR.log som namner dygnet, eller tom strang.

    LOGGEN BLIR LAST HAR. Den har skrivits av varje korning A sedan den kom
    till och lasts av ingenting - en logg utan lasare ar en fil, inte en
    matning. Arkivet svarar pa OM det finns en lucka; loggen svarar pa NAR
    den sags och av vilken korning, och det ar den uppgiften en publicerad
    mening om ett forlorat dygn behover for att ga att folja.
    """
    if not config.LUCKLOGG.exists():
        return ""
    # LUCKANS DYGN, INTE KORNINGENS. Raden lyder "... korning 20261122
    # luckor 1: 20261121", och ett blott `dygn in rad` matchade korningens
    # eget datum - alltsa sa loggen att den sett en lucka den aldrig
    # rapporterat. Bara listan efter kolonet raknas.
    for rad in io.open(config.LUCKLOGG, encoding="utf-8"):
        m = re.search(r"luckor \d+: (.*)$", rad)
        if m and dygn in [x.strip() for x in m.group(1).split(",")]:
            return rad.strip()
    return ""


def gate_obruten_produktion(data_root: Path, html: str, sida: str) -> str:
    """Sidan far inte pasta obruten produktion medan en lucka finns.

    GRINDEN STOPPAR INTE BYGGET. Ett tappat dygn fylls aldrig - dygnet har
    passerat - sa en grind som vagrade bygga pa en lucka hade gjort sajten
    opublicerbar for alltid, vilket ar samma form som felet A27a rattade:
    ett forlorat dygn som blir en forlorad serie. Grinden byter i stallet ut
    pastaendet mot ett som ar sant, och bada texterna star i kallfilen.

    TRE TILLSTAND, INTE TVA:

      ingen lucka                 anspraaket star kvar
      lucka som loggen sett       luckmeningen, med radens tid och korning
      lucka som loggen INTE sett  luckmeningen, och ett eget besked om att
                                  loggen tiger. Det ar inte ett fel och
                                  faller inte: en utebliven korning A har
                                  inte skrivit nagon rad, och att vagra
                                  publicera da vore att lata en utebliven
                                  korning stoppa utgivningen.

    Dygnet SJALVT raknas inte - nattens korning har inte skett nar bygget
    gors - och det foljer av att luckor() stannar vid dygnet fore.
    """
    idag = datetime.now(timezone.utc).strftime("%Y%m%d")
    luckor = pool_evidence.luckor(data_root, idag)
    html = valj(html, sida, "lucka" if luckor else "obruten", ("obruten", "lucka"))
    if not luckor:
        print("  %-14s inga luckor efter %s" % ("produktion:", pool_evidence.SERIESTART))
        return html

    html = fyll(html, sida, "missed",
                "%d day%s" % (len(luckor), "" if len(luckor) == 1 else "s"))
    html = fyll(html, sida, "missed-days",
                ", ".join("%s-%s-%s" % (d[:4], d[4:6], d[6:]) for d in luckor))
    print("  %-14s %d lucka/luckor: %s" % ("produktion:", len(luckor), ", ".join(luckor)))
    for dygn in luckor:
        rad = luckans_logg(dygn)
        print("                 %s: %s" % (dygn, rad if rad else
                                           "ARKIVET HAR LUCKAN, LOGGEN HAR INTE SETT DEN"))
    return html


def dygnet_finns(data_root: Path, day: str, nyckel: str, dygn: str) -> bool:
    """Har dygnet kort an? Tre filer kravs, och de skrivs av tre olika steg.

    Sidan byggs for ett dygn som ligger i framtiden tills natten har kort det.
    Att stoppa hela bygget tills dess vore att gora sajten obyggbar i en vecka;
    att bygga en sida av tomma falt vore varre. Bygget sager vilket det blev.
    """
    st = data_root / "08_V3_STATES" / ("STATE_" + nyckel)
    return (sp.pre_manifest(data_root, day).exists()
            and bool(sorted(st.glob("600_STATES_????_%s_EMOTION_COLOR_MANIFEST_v*_CONSENSUS.csv" % dygn)))
            and (st / ("site_%s.json" % nyckel)).exists())


# SERIENS DYGN I ARKIVET. Kalibreringsdygnen heter STATE_001 och faller
# utanfor med avsikt: de ar inte seriedygn och bar inga verk.
SERIEDYGN = re.compile(r"^STATE_(\d{4})_(\d{3})$")


def dygn_ur_nyckel(nyckel: str) -> str:
    """2026_335 -> 20261201. Motsatsen till sp.state_key(), och provad mot den."""
    ar, ordningstal = nyckel.split("_")
    day = (date(int(ar), 1, 1) + timedelta(days=int(ordningstal) - 1)).strftime("%Y%m%d")
    if sp.state_key(day) != nyckel:
        raise SystemExit("nyckeln %s och dygnet %s gar isar - ordningstalet "
                         "raknas olika pa tva stallen" % (nyckel, day))
    return day


def verkets_sida(nyckel: str) -> str:
    """2026_335 -> state-2026-335.html. Adressen verket redan ligger pa."""
    return "state-%s.html" % nyckel.replace("_", "-")


def kort_hash(sha: str) -> str:
    """De tolv forsta tecknen, tre punkter, de sju sista.

    HELA HASHEN STAR PA VERKSSIDAN. Listan behover en form som gar att kanna
    igen mot den, inte en som gar att verifiera - en hash i full langd i en
    faktarad ar en rad som bara ar en hash.
    """
    if len(sha) != 64:
        raise SystemExit("manifesthashen ar inte 64 tecken: %r" % sha)
    return sha[:12] + "…" + sha[-7:]


def publicerade_dygn(data_root: Path) -> list:
    """Dygnsnycklar vars verk ar publicerade, i stigande ordning.

    FYRA KRAV, OCH ALLA FYRA:

      pre-manifestet            dygnet har kort
      fargmanifestet            fargen ar raknad
      sha256 pa emotions-       dygnet ar fryst, och hashen ar den som
      manifestet                stampeln och signaturen intygar
      TIMESTAMP.json vars       verket ligger i minst en kalender. Ett dygn
      forankring.kalendrar      som pa sin hojd ar stamplat ar inte
      ar en lista med minst     publicerat: stampeln ar ett lofte om
      ett element               forankring, forankringen ar beviset.

    Faller nagot av de fyra ar dygnet inte publicerat. Det finns ingen flagga
    som slar av kravet och ingen annan vag fram: den har listan ar det enda
    stalle sidan far veta av vilka verk som finns.

    VERSIONEN GLOBBAS, som i dygnet_finns() och manifest_for(). sp.color_manifest()
    star hardkodad pa v3.4 och svarar nej for 2026_315, som ar v3.3 rakt igenom -
    och da hade ett dygn fallit pa en stavning i ett filnamn i stallet for pa sin
    forankring. Kravet galler bevisen, inte versionsnumret de bar.
    """
    ut = []
    for st in sorted((data_root / "08_V3_STATES").iterdir()):
        if not SERIEDYGN.match(st.name):
            continue
        nyckel = st.name[len("STATE_"):]
        krav = ("600_STATES_%s_PRE_EMOTION_MANIFEST_v*.csv",
                "600_STATES_%s_EMOTION_COLOR_MANIFEST_v*_CONSENSUS.csv",
                "600_STATES_%s_EMOTION_MANIFEST_v*_CONSENSUS.csv.sha256")
        if not all(sorted(st.glob(m % nyckel)) for m in krav):
            continue
        post = sp.timestamp_record(data_root, dygn_ur_nyckel(nyckel))
        if not post.exists():
            continue
        kal = (json.loads(io.open(post, encoding="utf-8").read())
               .get("forankring") or {}).get("kalendrar")
        if not isinstance(kal, list) or not kal:
            continue
        ut.append(nyckel)
    return ut


def dygnets_falt(data_root: Path, day: str, nyckel: str, dygn: str, distinkta: int) -> dict:
    """Sidans tal och tillstand, ur arkivets egna filer. Inget skrivs for hand.

    Varje varde kommer fran det stalle i kedjan som AGER det:

      series och canonical_index  pre-manifestet. De falten finns bara i v3.4
                                  och skrivs av run_state nar dygnet fryses.
      bevisandelen                raknad over samma rader, pa evidence_basis
                                  mot pool_evidence.FONSTERNIVAN. Golvet lases
                                  ur GOLV_KANONISK och star inte en andra gang.
      manifestets sha256          sidecaren bredvid emotionsmanifestet - samma
                                  hash som stampeln och signaturen intygar.
      bevislaget                  tidsstampelposten: stamplad, forankrad eller
                                  ingetdera. TXID FINNS INTE och namns inte,
                                  se FYND 025; posten bar blockhojd och
                                  merkle-rot per kalender.
      signaturen                  signaturposten, en egen fil och ett eget
                                  bevis. Saknas den sager sidan det.

    RADERNA MASTE VARA ENSE om series och ordningstal. De skrivs per rad av
    kedjan, och tva varden i samma manifest vore ett dygn som ar tva dygn.
    """
    import csv
    st = data_root / "08_V3_STATES" / ("STATE_" + nyckel)
    rader = list(csv.DictReader(io.open(sp.pre_manifest(data_root, day),
                                        encoding="utf-8", newline="")))
    if len(rader) != 600:
        raise SystemExit("vantade 600 rader i pre-manifestet for %s, fick %d"
                         % (sp.state_id(day), len(rader)))
    for falt in ("series", "canonical_index", "evidence_basis"):
        if falt not in rader[0]:
            raise SystemExit("pre-manifestet for %s saknar %s - ar det v3.4?"
                             % (sp.state_id(day), falt))
    for falt in ("series", "canonical_index"):
        varden = {r[falt].strip() for r in rader}
        if len(varden) != 1:
            raise SystemExit("raderna ar oense om %s i %s: %s"
                             % (falt, sp.state_id(day), sorted(varden)))
    series = rader[0]["series"].strip()
    i_fonstret = sum(1 for r in rader
                     if (r.get("evidence_basis") or "").strip() == pool_evidence.FONSTERNIVAN)

    sidecar = sp.sha_sidecar(sp.emotion_manifest(data_root, day))
    if not sidecar.exists():
        raise SystemExit("saknas: " + sidecar.name + " - dygnet ar inte fryst")

    ts = json.loads(io.open(sp.timestamp_record(data_root, day), encoding="utf-8").read()) \
        if sp.timestamp_record(data_root, day).exists() else {}
    sig = json.loads(io.open(sp.signature_record(data_root, day), encoding="utf-8").read()) \
        if sp.signature_record(data_root, day).exists() else {}
    stampel, forankring = ts.get("stampel") or {}, ts.get("forankring") or {}
    kal = forankring.get("kalendrar") or []
    signatur = (sig.get("signatur") or {}).get("betrodd_kommentar") or ""

    d = _d(day)
    return {
        "state_id": sp.state_id(day),
        "observerat": "%d %s %d" % (d.day, d.strftime("%B"), d.year),
        "series": series,
        "index": rader[0]["canonical_index"].strip(),
        "fonster": "%d of %d" % (i_fonstret, len(rader)),
        "golv": "%.0f%%" % (pool_evidence.GOLV_KANONISK * 100),
        "sha": io.open(sidecar, encoding="utf-8").read().split()[0],
        "distinkta": distinkta,
        "stamplad_at": stampel.get("at") or "",
        # ANTALET KALENDRAR SOM TAL, bredvid den renderade strangen. states.html
        # sager hur manga block verket ar bundet till, och att rakna dem ur
        # strangen harunder hade gett sex: varje kalender bar ett &middot; och
        # entiteten slutar pa semikolon. Talet kommer darfor fran listan.
        "kalendrar": len(kal),
        # Blockhojd OCH merkle-rot per kalender, hela roten: den ska ga att
        # sla upp tecken for tecken i en blockutforskare.
        "forankring": "; ".join("block %s &middot; merkleroot %s"
                                % (k["block_height"], k["merkle_root"]) for k in kal),
        "signatur": html_mod.escape(signatur),
    }


def verkets_falt(data_root: Path, nyckel: str) -> dict:
    """dygnets_falt() for en nyckel. Dygnet och ordningstalet raknas ur nyckeln
    i stallet for att skrivas en gang till."""
    day = dygn_ur_nyckel(nyckel)
    dygn = "%03d" % sp.ordinal(day)
    return dygnets_falt(data_root, day, nyckel, dygn,
                        distinkta_farger(data_root, dygn, "STATE_" + nyckel))


def bygg_states(data_root: Path, html: str, sida: str, nycklar: list) -> str:
    """En post per publicerat verk, nyast forst, ur sidans egen mall.

    MALLEN STAR I KALLFILEN. Bygget upprepar den och fyller dess varden; det
    skriver ingen markup och ingen mening sjalvt, av samma skal som valj():
    det som bara finns i bygget gar inte att granska dar sidan skrivs.

    ALLA VERK STAR I LISTAN, alltid. Sidans egen ingress sager att den bar
    varje publicerat verk, och ett skript som hamtar in resten gor meningen
    osann for den som laser utan skript. Tva former: ett eller tva verk ger
    poster i tva spalter, verket till vanster och hela dess bevisrad till
    hoger; tre eller fler ger rutnatet. Antalet skrivs som attribut pa listan
    och CSS valjer pa det - samma princip som hjalten, och ingen :has().

    GRINDEN RAKNAR POSTERNA pa den byggda sidan mot det antal formen ska bara.
    Ett verk som tappats i ett reguljart uttryck ar ett verk som inte finns for
    den som laser sidan, och serien ar da kortare pa sajten an i arkivet.
    """
    # MALLEN HITTAS PA data-mall, POSTERNA RAKNAS PA class="work". Tva olika
    # markeringar med avsikt: kande grinden igen posterna pa samma strang som
    # mallen hittades med kunde den aldrig rakna fel, och en grind som inte kan
    # stoppa ett bygge ar ett onskemal.
    m = re.search(r"[ \t]*<li\b[^>]*\bdata-mall\b[^>]*>.*?</li>\n", html, re.S)
    if not m:
        raise SystemExit("hittar ingen postmall i " + sida)
    mall = m.group(0).replace(" data-mall", "")

    # LUCKMALLEN, med sitt kommentarblock, lyfts ur sidan fore posterna byggs.
    # Den ligger efter verksmallen, sa m.start() och m.end() star kvar.
    ml = re.search(r"[ \t]*<li\b[^>]*\bdata-mall-lucka\b[^>]*>.*?</li>\n",
                   html, re.S)
    if not ml:
        raise SystemExit("hittar ingen luckmall i " + sida)
    mall_lucka = ml.group(0).replace(" data-mall-lucka", "")
    html = html[:ml.start()] + html[ml.end():]

    # VERKEN OCH LUCKORNA I SAMMA ORDNING. Nyckeln sorterar kronologiskt som
    # strang, sa ett dygn utan verk hamnar dar det hor hemma i tiden och inte
    # sist i listan.
    alla = sorted(list(nycklar) + list(UTAN_VERK))

    poster = []
    for nyckel in reversed(alla):
        if nyckel in UTAN_VERK:
            dag, skal = UTAN_VERK[nyckel]
            poster.append(fyll_mall(mall_lucka, sida, {
                "sida": verkets_sida(nyckel),
                "ankare": verkets_sida(nyckel)[:-len(".html")],
                "bild": "img/no_state_%s.png" % nyckel,
                "id": nyckel.replace("_", "/"),
                "dag": dag,
                "skal": skal}))
            continue
        # shortcut: kallfilen provas, inte den byggda sidan. Ett publicerat
        # dygn vars kallfil finns men vars sida inte byggdes (den kraver
        # dessutom site_<nyckel>.json) skulle fortfarande lankas. Uppgradera
        # nar sidorna byggs ur en lista i stallet for ur en konstant per dygn.
        if not (HERE / verkets_sida(nyckel)).exists():
            raise SystemExit("det publicerade verket %s har ingen sida %s - "
                             "listan skulle lanka till en 404"
                             % (nyckel, verkets_sida(nyckel)))
        f = verkets_falt(data_root, nyckel)
        # Raden sager Anchored och raknar block. Ett dygn utan kalendrar kan
        # inte na hit - publicerade_dygn() kraver minst en attestering - men
        # raden skulle da pasta en forankring som inte finns, och det ska den
        # inte kunna gora ens i en framtid dar kravet skrivs om.
        if not f["kalendrar"]:
            raise SystemExit("%s: %s har ingen forankring - raden skulle saga "
                             "Anchored om ett dygn som inte ar forankrat"
                             % (sida, f["state_id"]))
        varden = {
            "sida": verkets_sida(nyckel),
            # Ankaret ar sidans namn utan andelse: valjaren hoppar hit, och
            # adressen till posten i listan blir da verkssidans adress med
            # ett nummertecken framfor - en sak att komma ihag, inte tva.
            "ankare": verkets_sida(nyckel)[:-len(".html")],
            "bild": "img/state_%s.png" % nyckel,
            "id": f["state_id"],
            "dag": f["observerat"],
            "serie": f["series"],
            "index": f["index"],
            "fonster": f["fonster"],
            "golv": f["golv"],
            "distinkta": f["distinkta"],
            "manifest": kort_hash(f["sha"]),
            "stamplad": f["stamplad_at"],
            "block": f["kalendrar"],
        }
        poster.append(valj(fyll_mall(mall, sida, varden), sida,
                           "signed" if f["signatur"] else "unsigned",
                           ("signed", "unsigned")))

    if not poster:
        raise SystemExit("%s: inga publicerade verk - sidan sager att den bar "
                         "varje verk i serien" % sida)
    # BARA DET NYASTE VERKETS BILD LADDAS DIREKT. Mallen bar loading="lazy" pa
    # varje bild - listan vaxer med ett verk om dygnet - och den forsta posten
    # far den struken: det verket star i fonstret nar sidan oppnas, och en lat
    # laddad bild som redan syns kommer alltid senare an den behovde.
    poster[0], k = re.subn(r'(<img\b[^>]*?) loading="lazy"', r"\1",
                           poster[0], count=1)
    if k != 1:
        raise SystemExit('postmallen i %s har ingen loading="lazy" att stryka '
                         "- da laddas hela serien direkt" % sida)

    manga = len(alla) >= 3
    html = html[:m.start()] + "".join(poster) + html[m.end():]
    html, k = re.subn(r'(<ul class="works" data-n=")[^"]*(")',
                      r"\g<1>%s\g<2>" % ("many" if manga else len(alla)),
                      html, count=1)
    if k != 1:
        raise SystemExit("hittar ingen plats for antalet verk i " + sida)
    n = html.count('<li class="work"')
    if n != len(nycklar):
        raise SystemExit("%s bar %d poster men serien ar %d verk lang"
                         % (sida, n, len(nycklar)))
    print("  %-14s %d post%s av %d verk, nyast forst: %s"
          % ("states:", n, "" if n == 1 else "er", len(nycklar),
             ", ".join(reversed(nycklar))))
    return html


def bygg_rutlistan(html: str, sida: str, payload: dict) -> str:
    """En rad per ruta under faltet: nummer, plats i rutnatet, observationen.

    SKALET: faltet svarar en ruta i taget. Sexhundra klick ar ingen lasning,
    ingenting gar att skumma, och det som bara finns i en canvas finns inte for
    en sokmotor eller for den som laser utan skript. Listan ar samma sexhundra
    rader i samma ordning, i sidans egen kalla.

    MALLEN STAR I KALLFILEN, som i bygg_states(): bygget upprepar den och fyller
    dess varden. Det skriver ingen markup och ingen mening sjalvt.

    RADERNA KOMMER UR PAYLOADEN som redan byggts till data_<nyckel>.js. En egen
    lasning av manifestet hade varit samma sexhundra texter ur tva kallor, och
    de hade kunnat sluta saga olika saker - FYND 004:s form.

    RAD OCH KOLUMN RAKNAS, de lagras ingenstans. Talet kommer ur RUTOR_X, se
    importen hogst upp.
    """
    m = re.search(r"[ \t]*<li\b[^>]*\bdata-mall\b[^>]*>.*?</li>\n", html, re.S)
    if not m:
        raise SystemExit("hittar ingen radmall for rutlistan i " + sida)
    mall = m.group(0).replace(" data-mall", "")

    rader = [fyll_mall(mall, sida, {"n": i,
                                    "rad": (i - 1) // RUTOR_X + 1,
                                    "kol": (i - 1) % RUTOR_X + 1,
                                    "text": t[1],
                                    # Utgivaren, alltsa domanen som faktiskt
                                    # hamtades - inte review_region, som ar
                                    # GDELT:s gissning ur textens ortnamn.
                                    "doman": t[9]})
             for i, t in enumerate(payload["tiles"], 1)]
    html = html[:m.start()] + "".join(rader) + html[m.end():]
    # GRINDEN RAKNAR PA KLASSEN och inte pa strangen mallen hittades med: en
    # grind som kanner igen raderna pa data-mall kunde aldrig rakna fel.
    n = html.count('<li class="obs"')
    if n != payload["n"]:
        raise SystemExit("%s: rutlistan bar %d rader men dygnet har %d rutor"
                         % (sida, n, payload["n"]))
    print("  %-14s %d rader under faltet" % ("rutlistan:", n))
    return html


def bevishash(pre: dict, obs: str, ruta) -> str:
    """Rutans bevishash ur pre-manifestet. Tom strang dar ingen sida kunde hashas.

    EN HALVRIKTIG BEVISRAD AR VARRE AN INGEN, sa tre saker provas per rad:

      raden hittas pa observation_id   och inte pa sin plats i filen. De tre
                                       kallorna ligger i samma ordning i dag,
                                       och en join pa ordningen hade tigit den
                                       dagen de inte gor det.
      formen                           64 hexadecimala tecken, eller tomt.
                                       Ett avhugget varde ar inte ett bevis.
      tomheten har ett skal            dar dygnet bar evidence_basis ska en tom
                                       hash betyda NO_EVIDENCE, och NO_EVIDENCE
                                       ska betyda tom hash. Bada hallen.

    ATT TOMT ALLS AR TILLATET ar inte en uppmjukning. 27 av 600 rutor i 2026/335
    och 35 av 600 i 2026/315 bar NO_EVIDENCE: ingen sida gick att hamta och
    hasha, och boken sager det pa sin egen sida. Ett krav pa hash i varje rad
    hade stannat bygget for ett dygn som redan ar kanoniskt och publicerat.
    Dygn 001 star pa v3.1 och har ingen basis-kolumn - da provas formen, som ar
    allt den filen lovar.
    """
    rad = pre.get(obs)
    if rad is None:
        raise SystemExit("ruta %s: observation_id %s finns inte i pre-manifestet - "
                         "bevisraden skulle bli nagon annans" % (ruta, obs))
    h = (rad.get("evidence_sha256") or "").strip()
    if h and not HEXHASH.match(h):
        raise SystemExit("ruta %s: evidence_sha256 ar inte 64 hexadecimala "
                         "tecken: %r" % (ruta, h))
    basis = rad.get("evidence_basis")
    if basis is not None and (basis.strip() == INGET_BEVIS) != (h == ""):
        raise SystemExit("ruta %s: evidence_basis sager %s men hashen ar %s"
                         % (ruta, basis.strip(), "tom" if not h else "satt"))
    return h


def build_data(data_root: Path, out: Path, nyckel: str = FIELD_DAY,
               day: str = FIELD_DAY, fil: str = "data.js",
               variabel: str = "STATE001") -> dict:
    """Skriver data.js: 600 rutor med farg, tolkning OCH kallan bakom.

    Kedjan nyhet -> observation -> emotion -> farg far aldrig kortas av, sa de
    tva kallorna joinas rad for rad och skriptet stannar hellre an skriver en
    halvriktig fil. En sida som pastar att varje ruta bar sitt eget bevis far
    inte skeppa en ruta vars bevis har flyttat.

    TREDJE KALLAN ar pre-manifestet, och den joinas INTE pa radordningen utan
    pa observation_id: den bar ett enda falt hit, evidence_sha256, och ett
    bevis som pekar pa fel ruta vore varre an inget bevis. Falten se
    bevishash()."""
    state_dir = data_root / "08_V3_STATES" / ("STATE_" + nyckel)
    site_json = state_dir / ("site_%s.json" % nyckel)
    if not site_json.exists():
        raise SystemExit("saknas: " + str(site_json))

    site = json.load(io.open(site_json, encoding="utf-8"))
    site = site if isinstance(site, list) else (site.get("tiles") or list(site.values())[0])
    import csv
    manifest = list(csv.DictReader(io.open(manifest_for(state_dir, day), encoding="utf-8")))
    pre = {}
    for r in csv.DictReader(io.open(pre_manifest_for(state_dir, day),
                                    encoding="utf-8", newline="")):
        pre[r["observation_id"]] = r

    if not (len(site) == len(manifest) == 600):
        raise SystemExit("vantade 600 rader i bada kallorna, fick %d och %d" % (len(site), len(manifest)))
    if len(pre) != 600:
        raise SystemExit("vantade 600 unika observation_id i pre-manifestet, "
                         "fick %d - en join pa id:t kraver att id:t ar ett id"
                         % len(pre))

    tiles = []
    for a, b in zip(site, manifest):
        if a["o"] != b["observation_id"] or a["h"] != b["hex"]:
            raise SystemExit("kallorna ar oense om ruta %s" % a.get("i"))
        if not a["u"].startswith(("http://", "https://")):
            raise SystemExit("ruta %s saknar anvandbar kall-URL" % a.get("i"))
        tiles.append([
            b["hex"],
            # PUBLIC_VIEW_SPEC 3: publicistens egen text, exakt den strang som
            # gick in i klassificeraren - inte var egen neutral_event_
            # representation, som ar modellens efterhandsformulering om
            # namngivna privatpersoner och darfor aldrig publiceras. Faltet
            # kommer fran site_<nyckel>.json, dar build_site.py skriver det ur
            # classifier_input. Manifestet bar det inte: det ar enda skalet att
            # falt 1 kommer ur a och inte ur b.
            a["sc"].strip(),
            b["primary_emotion"],
            b["secondary_emotion"],
            b["primary_agreement"],
            round(float(b["intensity"]), 2),
            round(float(b["confidence"]), 2),
            b["classification_note"].strip(),
            a["u"], a["d"], a["t"], a["cs"], a["o"],
            # Sist, som index 13. De tretton fore star kvar i sin ordning:
            # site/build.py och field.js laser dem pa plats, t[11] och t[12].
            bevishash(pre, a["o"], a.get("i")),
        ])

    agreement = {}
    for t in tiles:
        agreement[t[4]] = agreement.get(t[4], 0) + 1

    payload = {"tiles": tiles, "agreement": agreement,
               "distinct": len(set(t[0] for t in tiles)), "n": len(tiles)}
    with io.open(out / fil, "w", encoding="utf-8") as f:
        f.write("window.%s=" % variabel)
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")
    print("  %-14s %7d bytes  %s" % (fil, (out / fil).stat().st_size, agreement))
    return payload


TALORD = {"ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
          "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
          "nineteen": 19, "twenty": 20}


def gate_hjaltens_rakning(html: str) -> int:
    """Siffran i hjalten ska vara lika med antalet kapitel pa sidan.

    Sidan pastod "wrong eleven times" och listade tio kapitel. Felet ar inte
    siffran utan att ingenting kunde fanga den: en rakning i en rubrik ar ett
    pastaende som vem som helst kan kontrollera, och det fanns ingen kontroll.
    Att lamna den ogrindad pa just den har sidan vore att upprepa kapitel IV,
    "The check that could not fail".

    Talordet far ocksa sta pa bara ETT stalle i sidans beskrivning av sig
    sjalv. En rakning pa tva stallen ar en rakning som bara halvt gar att
    ratta.

    Returnerar antalet kapitel. Faller med besked om de inte stammer."""
    kapitel = len(re.findall(r'<p class="ch-num">[IVXLC]+</p>', html))
    lead = re.search(r'<p class="lead">(.*?)</p>', html, re.S)
    if not lead:
        raise SystemExit("hittar ingen <p class=\"lead\"> att rakna mot")
    ord_ = re.search(r"\b(%s)\b" % "|".join(TALORD), lead.group(1))
    if not ord_:
        raise SystemExit("hjalten innehaller inget talord ur ordboken: "
                         + lead.group(1)[:80])
    sagt = TALORD[ord_.group(1)]
    if sagt != kapitel:
        raise SystemExit(
            "hjalten sager %s (%d) men sidan har %d kapitel — "
            "andra ordet eller kapitlen, bygget stoppas"
            % (ord_.group(1), sagt, kapitel))
    # EN RAKNING, ETT STALLE. Talordet stod bade i hjalten och i underrubriken,
    # och grinden sag bara hjalten: vid sjutton kapitel hade den ena rattats och
    # den andra blivit kvar. Det ar FYND 004:s form - ett varde pa tva stallen -
    # den har gangen i grindens egen text.
    #
    # Bara sidans beskrivning av sig sjalv raknas. Kapiteltexten namner sexton
    # kanslor och sexton hextecken, och innehallsforteckningen bar en
    # kapitelrubrik med samma ord; inget av det ar ett pastaende om sidan.
    omsig = [lead.group(1)] + [m.group(1) for m in (
        re.search(r'<p class="sub">(.*?)</p>', html, re.S),
        re.search(r'<meta name="description" content="(.*?)">', html, re.S)) if m]
    helt = r"(?<![A-Za-z])%s(?![A-Za-z])" % ord_.group(1)
    star = sum(len(re.findall(helt, t, re.I)) for t in omsig)
    if star != 1:
        raise SystemExit(
            "talordet %s star %d ganger i sidans beskrivning av sig sjalv "
            "(hjalten, underrubriken, meta-beskrivningen) — det ska sta pa "
            "ETT stalle, annars rattas bara det ena nar kapitlen blir fler"
            % (ord_.group(1), star))
    return kapitel


# Filerna som provar exakt det tabellraden namner: urval, storytak, regionkvoter.
# Kommer en till fil som provar samma sak hor den hemma har. Glommer nagon bort
# den undercountar talet, och det ar ratt felriktning - ett tal som pastar for
# lite ar inte samma sorts fel som 42.
URVALETS_TESTER = ("tests/test_select_day.py", "tests/test_story_cap.py")


def rakna_tester(filer=URVALETS_TESTER) -> int:
    """Talet i tabellen raknas fram vid bygget, aldrig skrivet for hand.

    Raden sa "42 tests" om urval, storytak och regionkvoter. Uppmatt 2026-11-20:
    de tva filerna som provar just det samlar 16 fall, hela sviten 258. 42 var
    varken det ena eller det andra - ett tal som pastar sig vara en sak och
    raknar en annan, alltsa samma form som hjaltens rakning hade.

    VARFOR RADENS EGNA TESTER OCH INTE HELA SVITEN: sviten ar ett sant tal om
    nagot annat an raden handlar om. Att satta 254 dar vore att upprepa felet
    med en riktigare siffra. Texten sager vad som raknats, sa lasaren kan kora
    samma kommando.

    Pytest raknar, inte vi: en egen rakning av "def test_" missar varje
    parametriserat fall. Saknas en fil stannar bygget."""
    rot = HERE.parent
    saknas = [f for f in filer if not (rot / f).exists()]
    if saknas:
        raise SystemExit("hittar inte %s - testtalet gar inte att rakna" % ", ".join(saknas))
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--collect-only", *filer],
                       cwd=str(rot), capture_output=True, text=True)
    m = re.search(r"(\d+) tests? collected", r.stdout)
    if not m:
        raise SystemExit("pytest gav ingen rakning att skriva in:\n"
                         + (r.stdout or r.stderr)[-400:])
    return int(m.group(1))


def cirkel_ur_verket(src: Path, storlek: int):
    """En cirkel ur verket: diametern ar verkets fulla hojd, centrerad i bredd.

    Faltet ar 30x20 rutor, alltsa bredare an hogt. Cirkeln tar hela hojden och
    skar lika mycket fran bada sidorna, sa att mitten av verket ar mitten av
    market. Masken ritas i fyrdubbel skala och krymps, annars blir kanten
    trappstegsformad vid 16 px.
    """
    from PIL import Image, ImageDraw
    im = Image.open(src).convert("RGB")
    w, h = im.size
    kvadrat = im.crop(((w - h) // 2, 0, (w - h) // 2 + h, h)).resize(
        (storlek, storlek), Image.LANCZOS)
    mask = Image.new("L", (storlek * 4, storlek * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, storlek * 4 - 1, storlek * 4 - 1), fill=255)
    kvadrat.putalpha(mask.resize((storlek, storlek), Image.LANCZOS))
    return kvadrat


def build_favicon(data_root: Path, out: Path):
    """Markena genereras ur verket vid varje bygge, som data.js och
    renderingarna: de ar harledda ur arkivet och hor darfor inte i git."""
    src = render_for(data_root / "08_V3_STATES" / "STATE_001", "001")
    ico = out / "favicon.ico"
    cirkel_ur_verket(src, 48).save(ico, sizes=[(16, 16), (32, 32), (48, 48)])
    # TVA STORA PNG-MARKEN, GENOMSKINLIGA. Utan dem fanns bara tva
    # deklarationer, och den storsta av dem var apple-ikonen. Firefox
    # valjer den storsta till sin startsidesruta och visade alltsa den
    # enda fil som har malade svarta horn - en cirkel i en svart
    # kvadrat i stallet for en fristaende cirkel. Nu finns storre
    # filer som INTE har horn, och valet faller pa dem.
    #
    # Ingen ny bildlogik: samma cirkel_ur_verket som de andra tva.
    # Alfakanalen sparas som den ar - plattas den mot en bakgrund ar
    # vi tillbaka i samma fel.
    stora = []
    for n in (192, 512):
        f = out / ("icon-%d.png" % n)
        cirkel_ur_verket(src, n).save(f)
        stora.append(f)
    # Apple visar ingen genomskinlighet, den blir svart. Lagg cirkeln pa
    # sidans egen bakgrund i stallet for att lata systemet valja.
    from PIL import Image
    platta = Image.new("RGB", (180, 180), (10, 10, 11))
    c = cirkel_ur_verket(src, 180)
    platta.paste(c, (0, 0), c)
    apple = out / "apple-touch-icon.png"
    platta.save(apple)
    for f in [ico] + stora + [apple]:
        print("  %-14s %7d bytes" % (f.name, f.stat().st_size))


def build_stamp() -> str:
    """Kort commit-hash, sa att den utrullade adressen sjalv kan sagas vilken
    version som ligger ute. Ett tillagg i tradet markeras, annars ljuger
    stampeln om vad som faktiskt byggdes."""
    try:
        h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(HERE),
                           capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=str(HERE),
                               capture_output=True, text=True, check=True).stdout.strip()
        return h + ("-dirty" if dirty else "")
    except Exception:
        return "unknown"


def gate_rent_trad(out: Path, stamp: str) -> None:
    """UPPLADDNINGSMAPPEN FAR INTE INNEHALLA ETT SMUTSIGT BYGGE.

    Felet som gav upphov till grinden, 2026-11-06: bygget kordes fore
    commiten, stampeln blev "9a1f3ba-dirty", och filerna lag kvar i dist
    redo att laddas upp. Stampelstrangen star kvar som bygget skrev den;
    commiten heter 831632f efter omskrivningen 2026-11-11. En sida som pastar sig byggd ur ingen kand commit
    hor inte hemma pa en sajt vars hela tes ar sparbarhet - och stampeln
    finns just for att den sidan ska kunna bindas till en version.

    RATT ORDNING AR COMMITTA, BYGG, LADDA UPP. Grinden gor ordningen till en
    regel i stallet for nagot man ska komma ihag.

    Den galler bara standardmappen. Vill du forhandsgranska ett opaverkat
    trad finns malmappsargumentet sedan tidigare:

        python site/build.py ..\forhandsvisning

    Det bygget far behalla sin -dirty-stampel. Det ar inte till servern.
    """
    if not stamp.endswith("-dirty"):
        return
    if out.resolve() != (HERE / "dist").resolve():
        print("  NOTERA smutsigt trad: stampeln blir %s. Bygget gar till en egen"
              " mapp och ska inte laddas upp." % stamp)
        return
    raise SystemExit(
        "smutsigt trad: stampeln skulle bli %s och bygget hamna i dist.\n"
        "  Committa forst, bygg sedan. Vill du bara titta:\n"
        "    python site/build.py <nagon annan mapp>" % stamp)


# /labs AR ADRESSEN SOM REDAN AR PUBLICERAD. Atta publika inlagg bar
# 600states.com/labs, och sidan ligger pa /labs.html - alltsa Apaches 404-sida
# for var och en som foljer dem. En katalog med en index.html gor adressen
# verklig utan .htaccess, som bara finns pa servern och inte i bygget.
#
# OMDIRIGERING OCH INTE EN KOPIA. labs.html pekar pa img/state_001.png med
# relativ sokvag; ur /labs/ skulle den bli /labs/img/ och bilden forsvinna.
# En kopia skulle dessutom vara tva filer att halla lika, och den sortens par
# glider isar. /labs.html ror sig inte - aven den lanken ar publicerad, och
# canonical pekar dit sa att sokmotorn vet vilken av de tva som ar sidan.
LABS_REDIRECT = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="build" content="%s">
<title>600 LABS</title>
<link rel="canonical" href="https://600states.com/labs.html">
<meta http-equiv="refresh" content="0; url=/labs.html">
<p><a href="/labs.html">600 LABS</a>
"""


def main(argv):
    if len(argv) > 2:
        raise SystemExit("anvandning: python site/build.py [malmapp]")
    # dist ligger i repot men utanfor git: det som laddas upp ska inte kunna
    # bytas ut av en filsynk mellan bygge och uppladdning
    out = Path(argv[1]).resolve() if len(argv) == 2 else (HERE / "dist")
    data_root = config.require_data()

    out.mkdir(parents=True, exist_ok=True)
    (out / "img").mkdir(exist_ok=True)

    stamp = build_stamp()
    gate_rent_trad(out, stamp)

    # Fore sidorna, for att index.html bar tva tal ur den har rakningen: rutor
    # utan samstammighet och antalet distinkta farger. En andra rakning for
    # prosan vore samma varde pa tva stallen - FYND 004 - och den forsta av dem
    # raknade med ett reguljart uttryck over hela data.js och gav 603 traffar
    # over 600 rutor. Talen kommer ur payloaden, en gang.
    talen = build_data(data_root, out)
    # Kalibreringsverkets egen datafil, samma funktion och samma kontroller.
    # En andra vag hit vore en andra definition av vad en ruta ar.
    talen_315 = build_data(data_root, out, NYCKEL_315, DYGN_315,
                           "data_2026_315.js", "STATE2026315")
    # SERIENS DYGN, ett varv per post. Saknas ett dygn byggs dess sida inte,
    # och ingenting pekar pa den: states.html raknar sina poster ur arkivet,
    # startsidans fot lanker till det senaste PUBLICERADE verket, och grinden
    # pa verkets sida stannar bygget om ett publicerat verk saknar sin sida.
    # En lank till en sida som inte laddades upp vore en 404 pa en sajt vars
    # hela tes ar sparbarhet.
    #
    # Posterna kopieras hit med sitt sidnamn. Bygget skriver bygg och falt pa
    # kopiorna; SERIEN sjalv ar oforandrad efter ett bygge, sa tva bygg i samma
    # process inte kan se varandras varden.
    serien = [dict(d, sida=verkets_sida(d["nyckel"])) for d in SERIEN]
    for d in serien:
        d["bygg"] = dygnet_finns(data_root, d["dag"], d["nyckel"], d["dygn"])
        d["falt"] = None
        d["rutor"] = None
        if not d["bygg"]:
            print("  %-14s %s finns inte i arkivet an - %s byggs inte"
                  % ("NOTERA:", sp.state_id(d["dag"]), d["sida"]))
            continue
        talen_d = build_data(data_root, out, d["nyckel"], d["dygn"],
                             "data_%s.js" % d["nyckel"],
                             "STATE" + d["nyckel"].replace("_", ""))
        # Talet kommer ur payloaden, dar det redan raknats. En andra rakning
        # over samma manifest vore samma varde pa tva stallen - FYND 004.
        d["falt"] = dygnets_falt(data_root, d["dag"], d["nyckel"], d["dygn"],
                                 talen_d["distinct"])
        # Rutlistan under faltet laser samma payload som nyss blev datafilen.
        d["rutor"] = talen_d
        print("  %-14s %s, %s" % ("dygnet:", d["falt"]["state_id"], d["falt"]["series"]))
    # VILKA VERK SOM FINNS, en gang och pa ett stalle. Hjalten och states.html
    # laser samma lista: tva rakningar av samma serie vore FYND 004 i verksform.
    publicerade = publicerade_dygn(data_root)
    if not publicerade:
        raise SystemExit("inga publicerade verk i arkivet - hjalten och "
                         "states.html har ingenting att visa")
    senaste = publicerade[-1]
    print("  %-14s %d verk, senast %s" % ("publicerade:", len(publicerade),
                                          sp.state_id(dygn_ur_nyckel(senaste))))

    # Varje sida stamplas, och en sida utan stampel faller bygget: en sida som
    # inte gar att binda till en version ar inte sparbar, och det ar hela
    # skalet till att stampeln finns.
    # Menyns enda kalla. Den lases en gang och fors in pa varje sida - ocksa
    # pa index.html sjalv, dar det ar samma text tillbaka: omradet ska provas
    # av samma grindar dar det star som dar det hamnar.
    meny_kalla = io.open(HERE / "index.html", encoding="utf-8").read()

    for sida in (["index.html", "states.html", "labs.html", SIDA_315, SIDA_357]
                 + [d["sida"] for d in serien if d["bygg"]]):
        html = io.open(HERE / sida, encoding="utf-8").read()
        html = satt_meny(html, sida, meny_kalla)
        html, n = re.subn(r'(<meta name="build" content=")[^"]*(">)', r"\g<1>" + stamp + r"\g<2>", html, count=1)
        if n != 1:
            raise SystemExit("hittar ingen byggstampel i " + sida)
        # HALVHOJDSREGELN, pa de tva sidor som visar ett verk i full storlek.
        # Talet star i VERK_TAK och fylls in har; verkssidorna visar faltet i
        # en canvas med sin egen logik och ror inte regeln.
        if sida in ("index.html", "states.html"):
            html = fyll_css(html, sida, "verk-tak", VERK_TAK)
        if sida == "index.html":
            n = rakna_tester()
            html, k = re.subn(r"(<span data-tests>)[^<]*(</span>)",
                              r"\g<1>%d\g<2>" % n, html, count=1)
            if k != 1:
                raise SystemExit("hittar ingen plats for testtalet i " + sida)
            print("  %-14s %d tester over urval och storytak" % ("rakning:", n))
            utan = talen["agreement"].get("1/3", 0)
            html, k = re.subn(r"(<span data-nocons>)[^<]*(</span>)",
                              r"\g<1>%d\g<2>" % utan, html, count=1)
            if k != 1:
                raise SystemExit("hittar ingen plats for talet utan samstammighet i " + sida)
            print("  %-14s %d rutor utan samstammighet (1/3)" % ("enighet:", utan))
            # Talet lag redan i payloaden som data.js skickar till sidan. Att
            # rakna det en gang till har vore samma varde pa tva stallen.
            html, k = re.subn(r"(<span data-distinct>)[^<]*(</span>)",
                              r"\g<1>%d\g<2>" % talen["distinct"], html, count=1)
            if k != 1:
                raise SystemExit("hittar ingen plats for antalet distinkta farger i " + sida)
            print("  %-14s %d distinkta farger av %d rutor"
                  % ("farger:", talen["distinct"], talen["n"]))
            # Rutornas index 11 ar claim_source: P rubrik, S ord ur adressen,
            # U osakrad sidtitel. Samma falt som sidan glossar i lasrutan, sa
            # det talet kan en besokare rakna om sjalv ur data.js. Dygnet star
            # i spannets namn: byts FIELD_DAY utan att prosan foljer med,
            # hittar raden nedan inget span och bygget stannar.
            slug = sum(1 for t in talen["tiles"] if t[11] == "S")
            html, k = re.subn(r"(<span data-slug-%s>)[^<]*(</span>)" % FIELD_DAY,
                              r"\g<1>%d\g<2>" % slug, html, count=1)
            if k != 1:
                raise SystemExit("hittar ingen plats for slugandelen i " + sida)
            print("  %-14s %d av %d rutor lasta ur webbadressen (S), dygn %s"
                  % ("urladress:", slug, talen["n"], FIELD_DAY))
            # EN LANK, INTE EN LISTA, OCH DEN PEKAR PA DET SENASTE VERKET.
            # Forut pekade den pa seriens forsta dygn med adressen skriven i
            # kallfilen: foten sade "the most recent day ... 2026/335" medan
            # hjalten en rad hogre visade 2026/336. Tva pastaenden om samma sak
            # som inte bada kunde vara sanna - FYND 030:s form, publikt i ett
            # dygn. Bada laser nu senaste, och adressen fylls av bygget pa
            # samma satt som hjaltens rutor.
            #
            # Stycket star alltid: publicerade ar tom-kontrollerat ovan, sa det
            # finns alltid ett senaste verk, och grinden pa verkets sida har
            # redan stannat bygget om det verket saknar sin sida.
            fh = verkets_falt(data_root, senaste)
            senaste_sida = verkets_sida(senaste)
            html = valj(html, sida, "latest", ("latest",))
            html = gate_obruten_produktion(data_root, html, sida)
            html = fyll(html, sida, "latest-id", fh["state_id"])
            # Ingen kontroll av adressen har: den skulle jamfora bygget med sig
            # sjalvt nu nar raden ovanfor skriver in den. Skyddet ligger i
            # fyll_mall(), som stannar bygget om platshallaren saknas i kallan,
            # och i gate_inga_platshallare(), som fangar en ofylld.
            html = fyll_mall(html, sida, {"latest-sida": senaste_sida})
            print("  %-14s lank till %s" % ("startsidan:", fh["state_id"]))
            # HJALTEN BAR VERKEN. Stora rutan ar seriens senaste publicerade
            # verk och rullar av sig sjalv nar nasta dygn forankras; den mindre
            # ar det NAST senaste. Finns bara ett verk star ett kalibreringsverk
            # ur pilotserien dar i stallet - tva rutor med samma verk vore ett
            # pastaende om tva verk, och en tom ruta ar ingen hjalte - och
            # raden "first in the series" star kvar bara sa lange den ar sann.
            #
            # ETIKETTEN SAGER PREVIOUS, inte yesterday's: fran januari
            # publiceras verken en manad efter sitt observationsdygn, och da
            # vore gardagens osant. Ordet star i kallfilen, skalet star har.
            # fh ar redan last ovan, till foten - samma verk, samma falt.
            ensam = len(publicerade) < 2
            html = valj(html, sida, "kalibrering" if ensam else "tva-verk",
                        ("tva-verk", "kalibrering"))
            html = valj(html, sida, "forsta" if ensam else None, ("forsta",))
            varden = {"sida": verkets_sida(senaste),
                      "bild": "img/state_%s.png" % senaste,
                      "id": fh["state_id"], "dag": fh["observerat"]}
            if not ensam:
                ff = verkets_falt(data_root, publicerade[-2])
                varden.update({"prev-sida": verkets_sida(publicerade[-2]),
                               "prev-bild": "img/state_%s.png" % publicerade[-2],
                               "prev-id": ff["state_id"], "prev-dag": ff["observerat"]})
            # GRIND: etiketten pa verket bar dess identitet och dygn, och en
            # etikett utan varden ar ett pastaende utan matning. Saknas nagot
            # stannar bygget i stallet for att lagga ut en tom rad - att
            # hjaltens ruta stod tom en dag ar hela skalet till att grinden
            # finns. Bara det som faktiskt fylls provas: en grind pa ett varde
            # sidan inte visar skyddar ingenting.
            for namn, varde in sorted(varden.items()):
                if not str(varde).strip():
                    raise SystemExit("hjalten kan inte fylla %s - arkivets falt "
                                     "ar tomt for %s" % (namn, senaste))
            html = fyll_mall(html, sida, varden)
            gate_obeskuret(html, sida)
            print("  %-14s %s, %s" % ("hjalten:", fh["state_id"],
                                      "ensam i serien - kalibreringsverk i andra rutan" if ensam
                                      else "foregaende verk %s i andra rutan" % ff["state_id"]))
        if sida == "states.html":
            html = bygg_states(data_root, html, sida, publicerade)
        if sida == SIDA_315:
            r = reproducerar(data_root, NYCKEL_315, DYGN_315)
            html, k = re.subn(r"(<span data-repro-2026-%s>)[^<]*(</span>)" % DYGN_315,
                              r"\g<1>%d\g<2>" % r, html, count=1)
            if k != 1:
                raise SystemExit("hittar ingen plats for reproduktionstalet i " + sida)
            print("  %-14s %d av 600 rutor reproducerar ur protokollet, dygn 2026/%s"
                  % ("farg:", r, DYGN_315))
            html = bygg_rutlistan(html, sida, talen_315)
        verk = next((d for d in serien if d["sida"] == sida), None)
        if verk:
            html = fyll_verkssidan(html, sida, verk["falt"])
            html = bygg_rutlistan(html, sida, verk["rutor"])
        if sida == "labs.html":
            d = distinkta_farger(data_root, LABS_DAY, LABS_DIR)
            html, k = re.subn(r"(<span data-distinct-2026-%s>)[^<]*(</span>)" % LABS_DAY,
                              r"\g<1>%d\g<2>" % d, html, count=1)
            if k != 1:
                raise SystemExit("hittar ingen plats for 2026/%s distinkta farger i %s"
                                 % (LABS_DAY, sida))
            print("  %-14s %d distinkta farger av 600 rutor, dygn 2026/%s"
                  % ("farger:", d, LABS_DAY))
            kap = gate_hjaltens_rakning(html)
            print("  %-14s %d kapitel, hjaltens rakning stammer" % ("grind:", kap))
        gate_inga_platshallare(html, sida)
        # newline="\n": utan den oversatter Python \n till CRLF pa Windows, och
        # med core.autocrlf=true i arbetstradet blev den utrullade filens bytes
        # beroende av vilken maskin som byggde. Servern ar Unix och det som
        # ligger ute ar LF.
        io.open(out / sida, "w", encoding="utf-8", newline="\n").write(html)
        print("  %-14s %7d bytes  build=%s" % (sida, (out / sida).stat().st_size, stamp))

    (out / "labs").mkdir(exist_ok=True)
    io.open(out / "labs" / "index.html", "w", encoding="utf-8",
            newline="\n").write(LABS_REDIRECT % stamp)
    print("  %-14s %7d bytes  -> /labs.html" %
          ("labs/index.html", (out / "labs" / "index.html").stat().st_size))

    # BEVISPAKETEN. Hela tradet kopieras som det ar: filerna ar arkivets egna,
    # frysta vid forankringen, och bygget ska varken rora dem eller valja bland
    # dem. Verkssidornas "Check it yourself" lankar hit, och ett bygge som
    # glomde dem vore en sida som pastar en kontroll ingen kan gora.
    shutil.copytree(HERE / "evidence", out / "evidence", dirs_exist_ok=True)
    print("  %-14s %d filer" % ("evidence/",
          len([p for p in (out / "evidence").rglob("*") if p.is_file()])))

    # Faltet och lasrutan: en fil, last av bada sidorna. Se site/field.js.
    shutil.copyfile(HERE / "field.js", out / "field.js")
    print("  %-14s %7d bytes" % ("field.js", (out / "field.js").stat().st_size))

    # BILDER SOM LIGGER I REPOT, inte i arkivet: bokens uppslag. Verken
    # kommer ur arkivet och hor inte i git, men en rendering AV boken ar
    # harledd ur repots egen kod och foljer med den. De kopieras som de ar,
    # och byggets lista sager hur manga det blev.
    for f in sorted((HERE / "img").glob("*.png")):
        shutil.copyfile(f, out / "img" / f.name)
        print("  img/%s  %7d bytes" % (f.name, f.stat().st_size))

    build_favicon(data_root, out)

    for day in DAYS:
        src = render_for(data_root / "08_V3_STATES" / ("STATE_" + day), day)
        dst = out / "img" / ("state_%s.png" % day)
        shutil.copyfile(src, dst)
        print("  img/%s  %7d bytes" % (dst.name, dst.stat().st_size))

    src = render_for(data_root / "08_V3_STATES" / ("STATE_" + NYCKEL_315), DYGN_315)
    dst = out / "img" / ("state_%s.png" % NYCKEL_315)
    shutil.copyfile(src, dst)
    print("  img/%s  %7d bytes" % (dst.name, dst.stat().st_size))

    for d in serien:
        if d["bygg"]:
            src = render_for(data_root / "08_V3_STATES" / ("STATE_" + d["nyckel"]),
                             d["dygn"])
            dst = out / "img" / ("state_%s.png" % d["nyckel"])
            shutil.copyfile(src, dst)
            print("  img/%s  %7d bytes" % (dst.name, dst.stat().st_size))

    # VERKEN I HJALTEN OCH PA states.html. Seriens byggda dygn ligger redan i
    # mappen; ovriga publicerade dygn far sin rendering har, sa ingen post och
    # ingen hjalteruta pekar pa en bild som inte laddades upp.
    gjorda = {d["nyckel"] for d in serien if d["bygg"]}
    for nyckel in publicerade:
        if nyckel in gjorda:
            continue
        dst = out / "img" / ("state_%s.png" % nyckel)
        src = render_for(data_root / "08_V3_STATES" / ("STATE_" + nyckel),
                         "%03d" % sp.ordinal(dygn_ur_nyckel(nyckel)))
        shutil.copyfile(src, dst)
        print("  img/%s  %7d bytes" % (dst.name, dst.stat().st_size))

    print("\nKlart: " + str(out))
    print("Ladda upp innehallet i mappen till /600states.com/public_html/ .")
    print("Mappen innehaller bara det som ska ut. Versaler spelar roll pa servern.")


if __name__ == "__main__":
    main(sys.argv)
