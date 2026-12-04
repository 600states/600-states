"""Parsern tar modellens SISTA giltiga array, provad av den andra parten.

Code andrar src/classify.py rad 679. Det har provet ar mitt, och det ar
skrivet FORE andringen: tva av proven ska falla mot dagens kod. Ett prov som
bara gar igenom efterat bevisar ingenting om vad det vaktar.

BAKGRUNDEN, uppmatt pa NAS:en 2026-12-04. Tre begaranden i 2026/337 foll nio
ganger av nio - tre ronder, tre pass, samma observation. Modellen skrev en
array med felaktigt observation_id, sedan en rad dar den rattade sig sjalv,
sedan en array med ratt id och en fullstandig bedomning. json.loads foll pa
"Extra data" och det kompletta svaret kastades.

VAD PROVET VAKTAR:

  1. Det SISTA giltiga vardet vinner - inte det forsta, inte ett som valjs
     pa hur texten emellan ser ut. Regeln far inte kanna till ordet "Wait",
     inte leta efter ett felstavat id, inte rakna rader. Forsta matningen pa
     NAS sade rad 4 och var fel; svaret lag pa rad 5.

  2. Ett svar med EXAKT en array ger samma rader som forut. 1 797 av 1 800
     svar i det dygnet ser ut sa, och inget av dem far bli annorlunda.

  3. Ett svar utan nagon giltig array faller, som forut. Andringen gor
     parsern mer forlatande pa en punkt, inte tyst.
"""
import json
import sys
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROT / "src"))
sys.path.insert(0, str(ROT))
classify = pytest.importorskip("classify", reason="classify kraver kedjans miljo")

SEXTON = list(classify.EMOTION_STATES)


def _rad(oid, primar="Joy", sekundar="Hope"):
    s = {k: 0.1 for k in SEXTON}
    s[primar], s[sekundar] = 0.9, 0.5
    return {"observation_id": oid, "neutral_event_representation": "x", "scores": s,
            "primary_emotion": primar, "secondary_emotion": sekundar,
            "intensity": 0.5, "confidence": 0.7, "classification_note": "n"}


class _Blk:
    type = "text"
    def __init__(self, t): self.text = t


class _Msg:
    """Till skillnad fran test_classify.py:s hjalpare tar den RA TEXT.

    Det ar hela poangen: felet sitter i texten mellan tva arrayer, och en
    hjalpare som json.dumps:ar en lista kan aldrig aterskapa det."""
    def __init__(self, text): self.content = [_Blk(text)]


def _parsa(text, inp=None):
    return classify.parse(_Msg(text), inp)


# ---------------------------------------------------------------- villkor 2

def test_ett_enda_svar_ar_oforandrat():
    """1 797 av 1 800 ser ut sa har. Inget av dem far bli annorlunda."""
    rader = [_rad("OBS-A"), _rad("OBS-B")]
    ut, _ = _parsa(json.dumps(rader))
    assert [r["observation_id"] for r in ut] == ["OBS-A", "OBS-B"]
    assert ut[0]["stated_primary"] == "Joy"


def test_kodfence_fungerar_som_forut():
    """Modellen lagger ibland en ```json-fence runt svaret."""
    ut, _ = _parsa("```json\n" + json.dumps([_rad("OBS-A")]) + "\n```")
    assert [r["observation_id"] for r in ut] == ["OBS-A"]


# ---------------------------------------------------------------- villkor 1

def test_sista_arrayen_vinner():
    """FALLER MOT DAGENS KOD. Det ar avsikten.

    Formen ar den NAS matte: fel array, modellens egen rattelsetext, ratt
    array. Texten emellan ar godtycklig har - regeln far inte kanna igen
    den."""
    text = (json.dumps([_rad("OBS-FEL")]) + "\n\n"
            + "nagonting som inte ar JSON\n\n"
            + json.dumps([_rad("OBS-RATT")]))
    ut, _ = _parsa(text)
    assert [r["observation_id"] for r in ut] == ["OBS-RATT"], (
        "parsern tog den forsta arrayen - det kompletta svaret kastas och "
        "dygnet kan inte klassificeras klart")


def test_regeln_kanner_inte_igen_texten_emellan():
    """FALLER MOT DAGENS KOD.

    Tre olika mellantexter, varav en tom rad och en som inte liknar en
    rattelse alls. Gar bara nagon av dem igenom ar regeln skriven pa
    innehallet i stallet for pa formen."""
    for emellan in ("Wait - I must echo the observation_id exactly as supplied.",
                    "...",
                    "1234"):
        text = (json.dumps([_rad("OBS-FEL")]) + "\n" + emellan + "\n"
                + json.dumps([_rad("OBS-RATT")]))
        ut, _ = _parsa(text)
        assert [r["observation_id"] for r in ut] == ["OBS-RATT"], (
            "mellantexten %r avgjorde utfallet - regeln ska sta pa formen, "
            "inte pa vad som rakar sta mellan arrayerna" % emellan)


def test_tre_arrayer_ger_den_tredje():
    """Tva rattelser i rad ar inte omojligt. Den sista ar modellens sista ord."""
    text = "\n".join(json.dumps([_rad(o)]) for o in ("OBS-1", "OBS-2", "OBS-3"))
    ut, _ = _parsa(text)
    assert [r["observation_id"] for r in ut] == ["OBS-3"]


# ---------------------------------------------------------------- villkor 3

def test_inget_giltigt_alls_faller_som_forut():
    """Andringen gor parsern forlatande pa EN punkt, inte tyst."""
    with pytest.raises(json.JSONDecodeError):
        _parsa("Wait - I cannot answer this one.")


def test_ett_ensamt_objekt_ger_samma_utfall_som_forut():
    """Kantfall for villkor 2, matt mot BADA versionerna 2026-12-04.

    Ett JSON-objekt utan omslutande array gav samma sak fore och efter: parse
    returnerar objektet oforandrat, utan undantag. Slingan i parse letar efter
    dictar i det den fick, och en dict itereras som sina nycklar - inga dictar,
    inget andras, allt returneras.

    Jag skrev det har provet tva ganger med fel forvantan - forst som
    pytest.raises, sedan som tom lista. Bada gangerna provade jag vad jag
    trodde galler i stallet for att mata vad som galler. Nu ar det matt.
    """
    ut, artefakter = _parsa(json.dumps(_rad("OBS-A")))
    assert isinstance(ut, dict) and ut["observation_id"] == "OBS-A", (
        "ett ensamt objekt ger ett annat utfall an fore andringen")
    assert artefakter == 0


# --------------------------------------------- formen som orsakade alltihop

def test_ensam_array_med_prosa_efter_lases():
    """FALLER MOT DAGENS KOD - och den har formen hade ingen tackning kvar.

    Det ar formen fran 2026-11-11: en giltig array och sedan prosa, inget
    mer. Den bars av _extra_data i test_atervunna_forsok.py, som haveri i en
    annan sorts prov. Nar den formen slutade vara ett haveri skrev jag om
    fixturen - och da forsvann sviten enda stalle dar formen fanns alls.

    Tackningen var implicit: slutade parsern falla pa den foll sju prov. Det
    var precis vad som hande. Men den omvanda regressionen - att parsern
    borjar falla pa den igen - hade ingenting fangat.
    """
    text = json.dumps([_rad("OBS-A")]) + "\n\nNote: the above reflects my reading.\n"
    ut, _ = _parsa(text)
    assert [r["observation_id"] for r in ut] == ["OBS-A"], (
        "en giltig array med prosa efter lases inte - det var formen som "
        "faktiskt intraffade 2026-11-11 och den ska ga igenom")


def test_ett_misslyckat_avkodningsforsok_lamnar_det_lasta_orort():
    """Vaktar en kodkommentar som annars star utan prov bakom sig.

    classify.py: "Ett misslyckat forsok lamnar rows orord, sa en lost [ i
    prosan efter svaret kastar inte det som redan lasts."

    Provas bada hallen. Utan det har provet ar kommentaren ett pastaende,
    och ett pastaende utan grind ar ett onskemal."""
    bra = json.dumps([_rad("OBS-BRA")])
    avhuggen = json.dumps([_rad("OBS-TRASIG")])[:-12]

    ut, _ = _parsa(bra + "\n" + avhuggen)
    assert [r["observation_id"] for r in ut] == ["OBS-BRA"], (
        "en avhuggen array efter en lasbar kastade det som redan lasts")

    ut, _ = _parsa(avhuggen + "\n" + bra)
    assert [r["observation_id"] for r in ut] == ["OBS-BRA"], (
        "en avhuggen array fore en lasbar hindrade lasningen")

