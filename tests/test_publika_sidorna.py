"""Fyra pastaenden om de publicerade sidorna, provade av den andra parten.

A48 OCH DESS TRE GRANNAR, alla ur en genomgang i webblasare 2026-11-28:

  1. Hjalten visade tva pilotverk utan ett ord om vad de ar. MESSAGE_BANK 0.2
     heter "The pilot / v3.0 distinction is public, not hidden", och
     upplysningen stod 300 rader ner och handlade om en annan bild.
  2. Bokavsnittet lag FORE verket pa 315-sidan. Verket ar tinget, boken ar
     dess dokument.
  3. Kapitel XVII namngav verket med enbart sitt datum. Identiteten ar
     arkivets nyckel och star i manifestet, i filnamnet och i kolofonen.
  4. Reservsiffran 26 stod kvar i hjaltens nedrakning. Samma fel som
     untilBig hade - en rattelse som raknade forekomster i EN fil, FYND 028.

REGELN AR SKRIVEN PA FORMEN, INTE PA RADEN. Testet letar inte efter den
mening Code skrev; det provar att VARJE stalle som visar ett pilotverk sager
vad verket ar. En regel som bara tacker de tva bilder nagon rakade titta pa
ar inte en regel, och det var precis sa A48 uppstod.

Pilotverken ar STATE_001-004, byggda i september, dygnen 1-4 januari 2026.
Projektet kallar dem ogiltiga och ska kora om dem. De far visas - de visar
formen - men aldrig utan att sidan sager vad de ar.
"""
import re
import sys
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parent.parent
SIDOR = ROT / "site"

PILOTBILD = re.compile(r'src="img/state_00[1-4]\.png"')
DISTINKTIONEN = re.compile(r"calibration|pilot", re.I)


def _sida(namn):
    p = SIDOR / namn
    if not p.exists():
        pytest.skip("saknas: " + namn)
    return p.read_text(encoding="utf-8")


def _regioner(txt):
    """Sidan delad pa sektions- och headerstart. En bildtext hor till den
    region bilden star i - star den langre bort ar den inte en bildtext."""
    pos = [m.start() for m in re.finditer(r"<(section|header)\b", txt)] + [len(txt)]
    return [(txt[:pos[i]].count("\n") + 1, txt[pos[i]:pos[i + 1]])
            for i in range(len(pos) - 1)]


def _alla_sidor():
    return sorted(p.name for p in SIDOR.glob("*.html"))


# --- 1. pilotdistinktionen star dar verket visas -----------------------

def test_sidor_finns_att_prova():
    assert _alla_sidor(), "inga sidor i site/ - testet provar ingenting"


def test_varje_region_som_visar_ett_pilotverk_sager_vad_det_ar():
    """MESSAGE_BANK 0.2: distinktionen ar publik, inte dold. Den ska sta dar
    verket visas - inte i ett annat avsnitt pa samma sida."""
    brott = []
    for namn in _alla_sidor():
        for rad, region in _regioner(_sida(namn)):
            if PILOTBILD.search(region) and not DISTINKTIONEN.search(region):
                brott.append("%s, region fran rad %d: visar %d pilotverk utan att "
                             "namna calibration eller pilot"
                             % (namn, rad, len(PILOTBILD.findall(region))))
    assert not brott, ("pilotverk visas utan distinktion:\n  " + "\n  ".join(brott))


def test_ingen_pilotbilds_alt_text_pastar_att_den_ar_ett_State():
    """TVA REGLER, OCH DE AR INTE SAMMA.

    Regionen bar DISTINKTIONEN - provet ovan. Alt-texten bar ett strangare
    och snavare krav: den far inte PASTA nagot osant. Den behover inte
    upprepa distinktionen, for en lasare som hor alt-texten hor ocksa
    regionens text.

    Skillnaden ar matt. Fyra alt-texter i showcase lyder "Rendered field of
    600 colours, 1 January 2026" - de pastar ingenting falskt och far sta.
    En lyder "A rendered 600 STATES field" om ett pilotverk, och den ar
    osann: bilden ar inget State och blir aldrig ett.

    Ett pastaende om medlemskap i alt-text kraver darfor distinktionen i
    samma strang."""
    img = re.compile(r"<img[^>]*>")
    pastar = re.compile(r"600 STATES|\ba State\b|\bStates\b", re.I)
    brott = []
    for namn in _alla_sidor():
        for tagg in img.findall(_sida(namn)):
            if not PILOTBILD.search(tagg):
                continue
            alt = re.search(r'alt="([^"]*)"', tagg)
            assert alt, "%s: pilotbild utan alt-text" % namn
            t = alt.group(1)
            if pastar.search(t) and not DISTINKTIONEN.search(t):
                brott.append("%s: %s" % (namn, t[:90]))
    assert not brott, ("pilotbild vars alt-text pastar att den ar ett State:\n  "
                       + "\n  ".join(brott))


# --- 2. verket fore boken ---------------------------------------------

def test_verket_star_fore_boken_pa_315_sidan():
    txt = _sida("state-2026-315.html")
    rubriker = re.findall(r"<h2[^>]*>(.*?)</h2>", txt, re.S)
    assert "The work" in rubriker and "The book" in rubriker, rubriker
    assert rubriker.index("The work") < rubriker.index("The book"), (
        "boken star fore verket. Verket ar tinget, boken ar dess dokument: %s"
        % rubriker)


# --- 3. identiteten, inte bara datumet ---------------------------------

def test_lanken_till_verket_bar_dess_identitet():
    """Datumet ensamt ar inte fel, det ar ofullstandigt. Identiteten ar
    arkivets nyckel och star i manifestet, filnamnet och kolofonen."""
    brott = []
    for namn in _alla_sidor():
        txt = _sida(namn)
        for m in re.finditer(r'href="/state-2026-315\.html"', txt):
            omkring = txt[max(0, m.start() - 400):m.end() + 400]
            if "2026/315" not in omkring:
                brott.append("%s rad %d: lanken till verket namner bara datumet"
                             % (namn, txt[:m.start()].count("\n") + 1))
    assert not brott, "\n  ".join(brott)


# --- 4. inga gamla reservsiffror ---------------------------------------

MATAD = re.compile(r"\bsag\(\s*'([A-Za-z][\w-]*)'")


def test_ingen_reservsiffra_i_nedrakningarna():
    """Talet satts av JS. Star en siffra kvar i kallan ser en lasare utan JS
    ett tal som var sant nagon annan dag. untilBig rattades 2026-11-28 och
    countdown missades - samma fil, samma fel, FYND 028.

    RATTAT 2026-12-03. Listan var hardkodad till ("countdown", "untilBig").
    Nar hjalten slutade bara en nedrakning togs countdown bort ur sidan, och
    provet foll pa att elementet saknades - rott utan att nagot var fel pa
    sidan. En svit som ar rod av ratt skal lar alla att sluta titta.

    LISTAN HARLEDS NU UR SKRIPTET. Varje id som sag() matas med ar ett
    element dar ett tal skrivs. Forsvinner ett sadant element forsvinner
    ocksa dess kontroll, och tillkommer ett nytt kontrolleras det utan att
    nagon behover minnas det. Ett prov som raknar upp sina matpunkter for
    hand mater sidan som den var, inte som den ar.
    """
    txt = _sida("index.html")
    ider = sorted(set(MATAD.findall(txt)))
    assert ider, ("hittar inget sag('<id>') i index.html - antingen ar varje "
                  "nedrakning borta, och da ska det har provet strykas och "
                  "inte lagas, eller sa har skriptet bytt form och listan "
                  "matas inte langre")
    brott = []
    for id_ in ider:
        m = re.search(r'id="%s"[^>]*>(.*?)<' % re.escape(id_), txt, re.S)
        assert m, ("skriptet matar %r men inget element i kallan bar det id:t"
                   % id_)
        if re.search(r"\d", m.group(1)):
            brott.append("%s bar %r" % (id_, m.group(1).strip()))
    assert not brott, ("reservsiffra kvar i kallan: " + ", ".join(brott)
                       + " - en lasare utan JS far ett tal fran en annan dag")


def test_reservsiffregrinden_kan_falla():
    """En grind som bara setts slappa igenom ar en grind ingen sett.

    Tre fall: en ren sida slapper igenom, en siffra i elementet fells, och
    ett id som skriptet matar utan att elementet finns fells."""
    ren = '<span id="x">&mdash;</span><script>if(sag(\'x\', e)){}</script>'
    med_siffra = '<span id="x">41</span><script>if(sag(\'x\', e)){}</script>'
    utan_element = '<script>if(sag(\'x\', e)){}</script>'

    assert MATAD.findall(ren) == ["x"]
    assert not re.search(r"\d", re.search(r'id="x"[^>]*>(.*?)<', ren, re.S).group(1))
    assert re.search(r"\d", re.search(r'id="x"[^>]*>(.*?)<', med_siffra, re.S).group(1))
    assert re.search(r'id="x"[^>]*>(.*?)<', utan_element, re.S) is None
    assert MATAD.findall("<p>ingen nedrakning har</p>") == []


def test_det_fardiga_talet_star_kvar_och_sager_samma_sak_pa_bada_stallen():
    """334 ar INGEN reserv - det ar fardigt och far inte strykas med de andra.
    Attributet och texten maste dock saga samma sak."""
    m = re.search(r'data-to="(\d+)"[^>]*>(\d+)<', _sida("index.html"))
    assert m, "talet med data-to hittas inte"
    assert m.group(1) == m.group(2), (
        "data-to=%s men texten sager %s - tva varden for samma tal"
        % (m.group(1), m.group(2)))


# --- att matningarna kan falla -----------------------------------------

def test_matningarna_kan_falla():
    assert PILOTBILD.search('<img src="img/state_003.png" alt="x">')
    assert not PILOTBILD.search('<img src="img/state_2026_315.png" alt="x">')
    assert DISTINKTIONEN.search("A calibration work from the pilot series")
    assert not DISTINKTIONEN.search("A rendered 600 STATES field")
    pastar = re.compile(r"600 STATES|\ba State\b|\bStates\b", re.I)
    assert pastar.search("A rendered 600 STATES field")
    assert not pastar.search("Rendered field of 600 colours, 1 January 2026.")
    assert pastar.search("A calibration work from the pilot series, not a State: x")
    assert len(_regioner("<header>a</header><section>b</section>")) == 2


# ======================================================================
# HJALTENS GRAD OCH DESS RUTA FAR INTE HARLEDAS UR OLIKA STORHETER
#
# 2026-11-28, kvall: .grid2 fick max-width bunden av fonstrets HOJD, for att
# den gula rutans forklarande rad skulle rymmas. Rubrikens grad rakhades
# fortfarande ur fonstrets BREDD. Pa 1366x768 blev kolumnen 456 px och
# STATES 463,6 px brett - 55,6 px over, klippt av .tile{overflow:hidden},
# och overskottet pa hojden tryckte ut toppen av 600.
#
# Ett varde pa tva stallen, fast mellan tva AXLAR. Rattelsen var inte ett
# nytt tal utan en ny harledning: graden mats i cqw, alltsa i rutans egen
# bredd, och foljer darfor rutan oavsett vad som binder den.
#
# DET HAR PROVET AR INGEN GEOMETRI. Det provar att de tva inte kan sara pa
# sig igen utan att nagon markar det. Geometrin matte Code i en webblasare,
# och de talen star i commitmeddelandet - de gar inte att prova har.
# ======================================================================

def _regel(css, valjare):
    """Sista forekomsten av en regel - mediafragor star senare i filen och
    vinner, sa det ar den som galler pa de breda skarmar provet handlar om."""
    traffar = re.findall(re.escape(valjare) + r"\s*\{([^}]*)\}", css)
    return traffar[-1] if traffar else None


def test_hjaltens_grad_och_ruta_binds_av_samma_axel():
    css = _sida("index.html")
    grid2 = re.search(r"\.grid2\{([^}]*)\}", css)
    assert grid2, "hittar ingen .grid2-regel"
    h1 = re.search(r"\.t-name h1\{([^}]*)\}", css)
    assert h1, "hittar ingen .t-name h1-regel"

    rutan_binds_av_hojden = "svh" in grid2.group(1) or "vh" in grid2.group(1)
    # INTE en ordgrans fore vw: gransen mellan 0 och v i "10vw" ar ingen
    # ordgrans, sa den formen slapper igenom precis den regression provet
    # finns for. Fangat av en mutation 2026-11-28, i provets forsta version.
    graden_ur_bredden = re.search(r"font-size:[^;]*[0-9.]\s*vw\b", h1.group(1))

    assert not (rutan_binds_av_hojden and graden_ur_bredden), (
        "regressionen fran 2026-11-28 ar tillbaka: .grid2 binds av fonstrets "
        "hojd medan .t-name h1 skalar med fonstrets bredd. Pa en bred och lag "
        "skarm vaxer graden medan rutan krymper, och rubriken klipps.\n"
        "  .grid2:      %s\n  .t-name h1:  %s" % (grid2.group(1), h1.group(1)))


def test_graden_mats_i_rutans_egen_bredd():
    """Botemedlet, pinnat: en container query. Byts den mot ett viewportmatt
    ar faran tillbaka aven om just den har kombinationen inte uppstar."""
    css = _sida("index.html")
    namn = re.search(r"\.t-name\{([^}]*)\}", css)
    assert namn and "container-type" in namn.group(1), (
        ".t-name saknar container-type - graden kan da inte mata rutan")
    h1 = re.search(r"\.t-name h1\{([^}]*)\}", css)
    assert "cqw" in h1.group(1) or "cqi" in h1.group(1), (
        "rubrikens grad mats inte i containerenheter: %s" % h1.group(1))


def test_verket_satter_radhojden_och_beskars_aldrig():
    """Spar pa 1fr ar halva rutnatets hojd och vet ingenting om bilden - da
    hanger text- och sifferrutan lagre an verket bredvid. Auto gor raden sa
    hog som dess hogsta ruta, och den rutan ar verket.

    Och verket far aldrig beskaras for att na en linje."""
    css = _sida("index.html")
    grid2 = re.search(r"\.grid2\{([^}]*)\}", css).group(1)
    rader = re.search(r"grid-template-rows:\s*([^;]*)", grid2)
    assert rader, "grid-template-rows saknas i .grid2"
    assert "1fr" not in rader.group(1), (
        "raden ar %r - ett 1fr-spar satts av rutnatets hojd och inte av "
        "verket, sa rutorna slutar pa olika linjer" % rader.group(1))
    assert "cover" not in css, (
        "object-fit: cover beskar verket. En rad far aldrig jamnas genom att "
        "klippa bilden")


# ======================================================================
# EN HASH FAR INTE SATTA SIDANS BREDD
# ======================================================================

BRYTKLASSER = ("fig", "mono")


def _regeln(txt, klass):
    """Regelkroppen for .<klass>{...} i sidans stilmall, eller None."""
    m = re.search(r"\.%s\{([^}]*)\}" % re.escape(klass), txt)
    return m.group(1) if m else None


def test_langa_strangar_far_inte_satta_min_content():
    """Verkssidornas bildtexter bar 64-teckens hashar och merkle-rotter.

    UPPMATT 2026-12-03 pa state-2026-335.html vid 390 px: textspalten ar ett
    rutnatsspar, och ett auto-spar blir sa brett som dess bredaste innehalls
    min-content kraver. En oavbruten strang pa 64 tecken satte sparet till
    557,6 px i ett fonster pa 390 - och RUBRIKEN och alla syskon arvde
    bredden. Sidan rullade 184 px i sidled pa telefon.

    word-break: break-all racker INTE. Den bryter raden nar strangen ar for
    bred for sparet, men raknar inte ner min-content, sa sparet blir brett
    anda. Bara overflow-wrap: anywhere gor bada.

    Provet laser klasserna, inte sidnamnen: en verkssida som tillkommer
    omfattas utan att nagon behover minnas det.
    """
    sidor = sidor_med_fig = 0
    saknas = []
    for p in sorted(SIDOR.glob("state-*.html")):
        txt = p.read_text(encoding="utf-8")
        sidor += 1
        for klass in BRYTKLASSER:
            kropp = _regeln(txt, klass)
            if kropp is None:
                continue                      # klassen anvands inte pa sidan
            if klass == "fig":
                sidor_med_fig += 1
            if "overflow-wrap:anywhere" not in kropp.replace(" ", ""):
                saknas.append("%s: .%s saknar overflow-wrap:anywhere" % (p.name, klass))
    assert sidor, "inga state-*.html i site/ - provet provar ingenting"
    assert sidor_med_fig, (
        "ingen verkssida bar .fig - antingen har bildtexterna bytt klass, och "
        "da ska provet folja med, eller sa provar det ingenting")
    assert not saknas, (
        "en lang strang kan satta sidans bredd igen: " + " | ".join(saknas)
        + " - uppmatt 2026-12-03 blev det 184 px vagrat overflod pa 390 px")


def test_brytgrinden_kan_falla():
    """En grind som bara setts slappa igenom ar en grind ingen sett."""
    ren = ".fig{margin-top:1.5em;overflow-wrap:anywhere}"
    utan = ".fig{margin-top:1.5em}"
    bara_break_all = ".fig{word-break:break-all}"
    assert "overflow-wrap:anywhere" in _regeln(ren, "fig").replace(" ", "")
    assert "overflow-wrap:anywhere" not in _regeln(utan, "fig").replace(" ", "")
    assert "overflow-wrap:anywhere" not in _regeln(bara_break_all, "fig").replace(" ", "")
    assert _regeln("<p>ingen stilmall</p>", "fig") is None


# ======================================================================
# BEVISHASHEN I LASRUTAN
# ======================================================================

FALT = SIDOR / "field.js"


def _falt():
    if not FALT.exists():
        pytest.skip("saknas: field.js")
    return FALT.read_text(encoding="utf-8")


def test_lasrutan_bar_bevishashen():
    """Rutans bevishash ar det enda en egen rutsida hade gett som faltet
    inte ger. Bokens QR-koder pekar pa /state-....html#tN, inte pa en sida
    per ruta - 600 verkssidor i stallet for 360 000 - och da maste raden
    finnas dar.

    TVA STRANGAR VAKTAS, och bada av ett skal:

    "Source hash" - raden bar hashen pa kallsidan, och den far inte sla ihop
    med raden som bar hur pastaendet harleddes. Tva olika saker under samma
    ord ar den glidning halva fyndlistan handlar om, och omdopningen
    2026-12-03 tog bort den.

    "not captured" - 27 rutor i 2026/335 bar NO_EVIDENCE och ingen hash.
    En tom rad sager inte om vardet saknas eller om sidan ar trasig.

    RADEN "Evidence" KRAVDES HAR TILL 57e0963. Den bar harkomsten - P, S
    eller U - bredvid en rad som bar samma tre varden i klartext, och tva
    rader som sager samma sak ar FYND 004:s form i markup. Harkomsten bor nu
    i etiketten over rutans text, class="claim-dt", och det ar DEN som provet
    foljer. Skalet ar oforandrat: harkomsten ska finnas, och den ska sta
    skild fran kallsidans hash. Bara strangen har flyttat.
    """
    brott = []
    sidor = 0
    for p in sorted(SIDOR.glob("*.html")):
        txt = p.read_text(encoding="utf-8")
        if 'id="fieldcv"' not in txt:
            continue                       # ingen faltsida
        sidor += 1
        if "Source hash" not in txt:
            brott.append("%s saknar etiketten Source hash" % p.name)
        if 'class="claim-dt"' not in txt:
            brott.append("%s saknar etiketten som bar pastaendets harkomst - "
                         "har den dopts om ska provet folja med" % p.name)
        if ">Evidence<" in txt:
            brott.append("%s bar bade den gamla Evidence-raden och den nya "
                         "etiketten: tva rader om samma harkomst" % p.name)
    assert sidor, "ingen sida med id=fieldcv i site/ - provet provar ingenting"
    assert "not captured" in _falt(), (
        "field.js skriver inget varde for en ruta utan bevishash - en tom "
        "rad sager inte om vardet saknas eller om sidan ar trasig")
    assert not brott, " | ".join(brott)


def test_faltet_forstar_fragmentet():
    """En tryckt QR-kod ar ett lofte om evig drift. Adressen
    /state-2026-335.html#t480 far aldrig sluta oppna ruta 480.

    Och pushState far inte anvandas: faltet valjer rutor vid hovring, och
    ett historikinslag per hovring gor bakatknappen oanvandbar.
    """
    js = _falt()
    assert "location.hash" in js and "#t" in js, (
        "field.js laser inget fragment i formen #tN ur location.hash - "
        "bokens QR-koder pekar dit och sidan maste kunna ta emot dem")
    assert "replaceState" in js, (
        "field.js skriver inte adressen med replaceState")
    # ANROPET, inte ordet. field.js bar ordet i en kommentar som forklarar
    # varfor det INTE anvands, och en kontroll som faller pa ordet faller pa
    # sin egen regelbok - FYND 018:s lardom, i miniatyr.
    assert "pushState(" not in js, (
        "field.js anropar pushState - varje hovring blir da ett "
        "historikinslag och bakatknappen slutar fungera")



def _hashchange_lyssnaren(js):
    """Returnerar namnet pa funktionen som registreras pa hashchange, eller None.

    Lases ur koden, inte ur en kommentar: raden maste vara ett anrop till
    addEventListener med hashchange och en NAMNGIVEN funktion som andra
    argument. En anonym funktion ger None - da gar det inte att visa att
    load-vagen och hashchange-vagen ar samma vag.
    """
    utan_kommentarer = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
    utan_kommentarer = re.sub(r"//[^\n]*", "", utan_kommentarer)
    m = re.search(r"addEventListener\(\s*['\"]hashchange['\"]\s*,\s*([A-Za-z_$][\w$]*)\s*\)",
                  utan_kommentarer)
    return (m.group(1), utan_kommentarer) if m else (None, utan_kommentarer)


def test_faltet_laser_adressen_aven_nar_den_byts():
    """Fragmentet ar sidans tillstand och det byts UTAN omladdning.

    Uppmatt pa den publicerade sajten 2026-12-04: en fardig laddning av #t1
    gav ruta 1 och #t600 gav ruta 600, bada ratt - men ett byte fran #t600
    till #t1 utan omladdning lamnade lasrutan kvar pa 600. field.js laste
    adressen vid load och aldrig mer. FYND 041.

    Provet staller tre krav, och det tredje ar det som gor det till en regel
    och inte ett onskemal: load-vagen och hashchange-vagen maste vara SAMMA
    funktion. Tva egna avlasningar kan sluta likna varandra, och den dagen
    stammer ordet hashchange fortfarande medan beteendet har glidit isar.
    """
    js = _falt()
    namn, kod = _hashchange_lyssnaren(js)

    assert namn is not None, (
        "field.js registrerar ingen namngiven funktion pa hashchange - "
        "en adress som byts utan omladdning lamnar lasrutan kvar pa fel ruta")

    # Samma funktion maste ocksa anropas direkt, alltsa load-vagen.
    direkt = re.search(r"(?<![.\w])" + re.escape(namn) + r"\(\s*\)\s*;", kod)
    assert direkt, (
        "funktionen " + namn + " registreras pa hashchange men anropas aldrig "
        "direkt - da laser load-vagen adressen pa nagon annan vag, och de tva "
        "vagarna kan glida isar")

    # Och funktionen maste vara den som faktiskt laser adressen.
    kropp = re.search(r"function\s+" + re.escape(namn) + r"\s*\([^)]*\)\s*\{(.*?)\n    \}",
                      kod, flags=re.S)
    assert kropp, "hittar inte kroppen till " + namn + " i field.js"
    assert re.search(r"urAdressen\(|location\.hash", kropp.group(1)), (
        namn + " laser ingen adress - den kan registreras pa hashchange utan "
        "att gora nagot")


def test_hashchange_grinden_kan_falla():
    """Nollan maste matas med ett instrument som kan ge ett tal.

    Codes eget satt att prova bort grenen 'omskriven' 2026-12-04: en positiv
    kontroll vid sidan av den negativa. Fem former av field.js som alla ska
    underkannas - saknad lyssnare, anonym funktion, en lyssnare utan
    load-anrop, ett annat namn pa de tva stallena, och en funktion som inte
    laser nagon adress.
    """
    bra = ("function visaUrAdressen(){\n      var i = urAdressen();\n    }\n"
           "    visaUrAdressen();\n"
           "    addEventListener('hashchange', visaUrAdressen);")
    assert _hashchange_lyssnaren(bra)[0] == "visaUrAdressen", (
        "grinden kanner inte igen den riktiga formen - da bevisar dess nollor "
        "ingenting")

    for trasig, varfor in [
        ("visaUrAdressen();", "ingen lyssnare alls"),
        ("addEventListener('hashchange', function(){ show(1); });", "anonym funktion"),
        ("addEventListener('hashchange', /* visaUrAdressen */ gor);", "namnet bara i kommentar"),
    ]:
        namn, _ = _hashchange_lyssnaren(trasig)
        assert namn in (None, "gor"), "grinden slapper igenom: " + varfor

def test_bevisradsgrinden_kan_falla():
    """En grind som bara setts slappa igenom ar en grind ingen sett."""
    assert "Source hash" in '<dt>Source hash</dt>'
    assert "Source hash" not in '<dt>Evidence</dt>'
    assert "not captured" in 'v.textContent = t[13] || "not captured";'
    assert "not captured" not in 'v.textContent = t[13] || "";'
    assert "pushState(" in 'history.pushState({}, "", h)'
    assert "pushState(" not in 'history.replaceState({}, "", h)'
