# ruff: noqa: RUF001, RUF002  (typographic dashes and quotes are part of the visitor text)
"""The two official tours received on 25 November 2026, imported as DRAFT tours (never published by the import).

* City Tour: "City Tour_ Discover the Heart of Gjakova (90 Minutes).pdf" (title inside: 90–120 minutes). English is the
  Municipality's text; Albanian is a StackNova translation for review. The official schedule is kept exactly, including
  the five-minute transition between stop 4 (ends 0:50) and stop 5 (starts 0:55).
* Cultural Tour: "Cultural Tour of Gjakova.doc" (Turi kulturor): ten destinations in the city and four outside, names
  only. Albanian is the Municipality's text; English names are StackNova translations for review.
Every official stop is kept. A stop whose place is not yet a verified record gets `missing_info` instead of being
dropped; existing places are linked by slug.
"""

from dataclasses import dataclass

MISSING = "No verified place record yet: confirm location (coordinates), description and visit conditions."


@dataclass(frozen=True)
class Stop:
    name_sq: str
    name_en: str
    place_slug: str | None = None
    location_sq: str | None = None
    location_en: str | None = None
    highlights_sq: str | None = None
    highlights_en: str | None = None
    start_minute: int | None = None
    planned_minutes: int | None = None
    outside_city: bool = False
    note: str | None = None  # extra review note for this stop


@dataclass(frozen=True)
class OfficialTour:
    key: str
    slug: str
    document: str
    min_minutes: int | None
    max_minutes: int | None
    title_sq: str
    title_en: str
    summary_sq: str
    summary_en: str
    translated: str  # which language StackNova translated
    stops: tuple[Stop, ...]
    reviews: tuple[str, ...] = ()


CITY_TOUR = OfficialTour(
    key="municipal-2026-11-25:tour:city",
    slug="zbulo-zemren-e-gjakoves",
    document="City Tour_ Discover the Heart of Gjakova (90 Minutes).pdf",
    min_minutes=90,
    max_minutes=120,
    title_sq="Turi i qytetit: Zbulo zemrën e Gjakovës",
    title_en="City Tour: Discover the Heart of Gjakova",
    summary_sq="Një shëtitje 90–120 minutëshe nëpër Çarshinë e Madhe, nga Sahat Kulla deri te Muzeu Etnografik.",
    summary_en="A 90–120 minute walk through the Grand Bazaar, from the Clock Tower to the Ethnographic Museum.",
    translated="sq",
    stops=(
        Stop(
            "Pika e takimit dhe Sahat Kulla",
            "Meeting Point & Clock Tower",
            "kulla-e-sahatit",
            "Hyrja perëndimore e Çarshisë së Madhe, përballë Sahat Kullës",
            "Western entrance of Çarshia e Madhe, in front of the Sahat Kulla – Clock Tower",
            "Hyrje në historinë e tregtisë së çarshisë (dikur 525 ndërtesa në një udhëkryq të rëndësishëm) dhe në "
            "Sahat Kullën, e përdorur për matjen e kohës dhe për vrojtimin e zjarreve e rreziqeve.",
            "Introduction to bazaar trade history (once 525 buildings at a major crossroads) and the "
            "late-16th-century Clock Tower (Sahat Kulla) used for timekeeping and fire/danger lookout.",
            0,
            15,
        ),
        Stop(
            "Kalldrëmi dhe Loma e Drithit",
            "Cobblestones & Loma e Drithit",
            None,
            "Nëpër Çarshinë e Vjetër / Çarshinë e Madhe deri te Loma e Drithit (tregu i drithit)",
            "Walking through the Old Bazaar / Grand Bazaar to Loma e Drithit (the Grain Marketplace)",
            "Rrugë historike me kalldrëm, të ndërtuara për qerre të rënda me kuaj dhe për kullimin natyror të ujit, "
            "që të çojnë te sheshi i dikurshëm i tregtisë së drithit dhe prodhimeve bujqësore.",
            "Historic cobblestone streets built for heavy horse-drawn carts and natural drainage, leading into the "
            "former grain and agricultural trading square.",
            15,
            10,
        ),
        Stop(
            "Xhamia e Hadumit",
            "Hadum Mosque",
            "xhamia-e-hadumit",
            "Xhamia e Hadumit",
            "Hadum Mosque",
            "E ndërtuar ndërmjet viteve 1594 dhe 1596 si bërthamë e çarshisë dhe e qytetit të hershëm; murishtja e "
            "gurit, kubeja e vetme, minarja e hollë, motivet bimore të pikturuara me dorë (edirnekari), qiparisat, "
            "mihrabi dhe minberi i gdhendur.",
            "Built between 1594 and 1596 as the core of the bazaar and early town; view the stone masonry, single "
            "dome, slender minaret, hand-painted edirnekari floral motifs, cypress trees, carved mihrab, and minbar.",
            25,
            15,
        ),
        Stop(
            "Zyra e Turizmit dhe dyqanet e zejtarëve",
            "Tourism Office & Artisan Shops",
            None,
            "Fasadat e rindërtuara të dyqaneve të çarshisë dhe zyra lokale e turizmit",
            "Rebuilt bazaar shopfronts & local tourism office",
            "Rindërtimi i pasluftës në fillim të viteve 2000 dhe vizitë te zejtarët familjarë, përfshirë djepat "
            "tradicionalë prej druri të z. Qarri dhe punimet prej lëkure të z. Vejsa.",
            "See post-war early-2000s reconstruction and visit family artisans, including Mr. Qarri’s traditional "
            "wooden cradles and Mr. Vejsa’s leatherwork.",
            40,
            10,
            note="The highlights name two private artisans (Mr. Qarri, Mr. Vejsa): confirm they agree to be named.",
        ),
        Stop(
            "Oda e Zejtarëve",
            "Oda e Zejtarëve (Craftsmen’s Oda)",
            None,
            "Oda e Zejtarëve",
            "Oda e Zejtarëve (Craftsmen’s Oda)",
            "Sallë historike e tubimeve të zejtarëve, ku ekspozohen vegla tradicionale, filigran argjendi, kostume, "
            "punime lëkure dhe druri.",
            "Historic craftsmen's assembly hall displaying traditional tools, silver filigree, costumes, leather, and "
            "woodwork.",
            55,
            15,
        ),
        Stop(
            "Hani i Haraçisë",
            "Haraçia Inn",
            None,
            "Hani i Haraçisë",
            "Hani i Haraçisë",
            "Një nga ndërtesat osmane më të vjetra të paprekura të Gjakovës, ish-karvansaraj ku pushonin tregtarët "
            "nga Venediku, Stambolli dhe Raguza (Dubrovniku) me karvanët e tyre. Shtyllat masive prej druri, "
            "ballkonet e hapura (shatërvan), dekori i vjetër; rekomandohet Tava e Gjakovës me bukë vendore.",
            "Step into one of Gjakova's oldest intact Ottoman buildings, a former roadside caravansarai where "
            "merchants from Venice, Istanbul, and Ragusa (Dubrovnik) rested with their horse caravans. Point out the "
            "massive wooden pillars, open-air balconies (shatërvan), antique decor, and recommend trying Tava e "
            "Gjakovës (baked meat and vegetables in a clay pan) with fresh local bread.",
            70,
            10,
        ),
        Stop(
            "Muzeu Etnografik i Gjakovës",
            "Ethnographic Museum of Gjakova",
            "muzeu-etnografik-gjakove",
            "Muzeu Etnografik i Gjakovës",
            "Ethnographic museum of Gjakova",
            "Përfundimi i turit në këtë shtëpi tradicionale qytetare dukagjinase me dy kate; dhoma të ruajtura me "
            "qilima të endur me dorë, enë bakri, vegla bujqësore dhe dallama të qëndisura me ar.",
            "Conclude the tour at this traditional two-story Dukagjini citizen's house built in 1830. Explore the "
            "preserved rooms filled with authentic artifacts, including handwoven carpets, copper cookware, "
            "agricultural tools, and gold-stitched dallama dresses.",
            80,
            None,
        ),
    ),
    reviews=(
        "Albanian texts of the City Tour are StackNova translations of the Municipality's English; please review.",
        "The Albanian highlight for the Clock Tower and the museum omits the disputed dates (late 16th century, "
        "1830) until the date discrepancies are resolved.",
    ),
)

_CITY = (
    ("Muzeu Historik (Kulla e Avdullah Pashë Drenit)", "Historical Museum (Kulla e Avdullah Pashë Drenit)", None),
    ("Shëtitorja e Lumit Krena", "Krena River Promenade", None),
    ("Teqja e Sheh Eminit", "Sheh Emin Tekke", None),
    ("Dyqanet e Çarshisë së Madhe – Zanatet e Vjetra", "Grand Bazaar Shops – Old Crafts", "carshia-e-madhe"),
    ("Kompleksi i Xhamisë së Hadumit", "Hadum Mosque Complex", "xhamia-e-hadumit"),
    ("Hani i Haraçisë", "Haraçia Inn", None),
    ("Teqja e Bektashinjëve", "Bektashi Tekke", None),
    ("Kisha e Shën Ndout", "Church of St Anthony (Shën Ndou)", None),
    ("Kisha e Shën Palit dhe Shën Pjetrit", "Church of Saints Paul and Peter", None),
    ("Muzeu Etnografik", "Ethnographic Museum", "muzeu-etnografik-gjakove"),
)
_OUTSIDE = (
    ("Shpellat e Kusarit", "Kusar Caves", "shpellat-e-kusarit"),
    ("Ura e Terezive", "Tailors' Bridge (Ura e Terezive)", None),
    ("Ura e Fshejtë", "Fshajtë Bridge", "drini-i-bardhe-ura-e-fshajte"),
    ("Liqeni i Radoniqit", "Radoniq Lake", None),
)

CULTURAL_TOUR = OfficialTour(
    key="municipal-2026-11-25:tour:cultural",
    slug="turi-kulturor",
    document="Cultural Tour of Gjakova.doc",
    min_minutes=None,
    max_minutes=None,
    title_sq="Turi kulturor",
    title_en="Cultural Tour of Gjakova",
    summary_sq="Dhjetë destinacione kulturore në qytet dhe katër jashtë tij, të përzgjedhura nga Drejtoria e "
    "Zhvillimit Ekonomik (Sektori i Turizmit).",
    summary_en="Ten cultural destinations in town and four outside it, selected by the Directorate of Economic "
    "Development (Tourism Sector).",
    translated="en",
    stops=tuple(Stop(sq, en, slug) for sq, en, slug in _CITY)
    + tuple(Stop(sq, en, slug, outside_city=True) for sq, en, slug in _OUTSIDE),
    reviews=(
        "English names of the Cultural Tour stops are StackNova translations; please review.",
        "The document gives no order, timing or route between stops; the listed order is the document's.",
    ),
)

OFFICIAL_TOURS = (CITY_TOUR, CULTURAL_TOUR)
