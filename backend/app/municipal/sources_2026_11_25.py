# ruff: noqa: RUF001  (typographic dashes and quotes are part of the visitor text)
"""Official material received from the Municipality of Gjakova (Directorate of Economic Development, Tourism Sector)
on 25 November 2026. Primary source for the pilot destinations below.

* Albanian texts follow "1. Pesë pikat turistike që Drejtoria i sugjeron për pilotin.pdf" (lightly normalised:
  spelling of Gjakovë, typographic quotes). English texts are StackNova translations of that Albanian text and are
  flagged for municipal review.
* Coordinates are the pins of the official Google Maps links in that document, resolved on 29 November 2026.
* Opening conditions are exactly those stated; "E hapur" (open) is stored as open access, never as 24-hour opening.
* Photographs were matched to places by inspecting each image; mapping and visible content are recorded below.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

RECEIVED = date(2026, 11, 25)
PROVIDER = "Komuna e Gjakovës, Drejtoria e Zhvillimit Ekonomik (Sektori i Turizmit)"
PILOT_DOC = "1. Pesë pikat turistike që Drejtoria i sugjeron për pilotin.pdf"
CITY_TOUR_DOC = "City Tour_ Discover the Heart of Gjakova (90 Minutes).pdf"
CULTURAL_TOUR_DOC = "Cultural Tour of Gjakova.doc"
DOCUMENTS = (
    (PILOT_DOC, "Five tourist points suggested by the Directorate for the pilot"),
    (CITY_TOUR_DOC, "City Tour: Discover the Heart of Gjakova (90–120 minutes)"),
    (CULTURAL_TOUR_DOC, "Cultural Tour of Gjakova (Turi kulturor)"),
)
CREDIT = "Komuna e Gjakovës / Municipality of Gjakova"


@dataclass(frozen=True)
class Text:
    name: str
    short_description: str
    description: str
    address: str | None = None
    opening_notes: str | None = None
    accessibility_notes: str | None = None


@dataclass(frozen=True)
class Hours:
    mode: str  # regular | open_access | by_appointment
    daily: tuple[str, str] | None = None  # (opens, closes) every day, when the document gives one time range


@dataclass(frozen=True)
class Photo:
    filename: str
    alt_sq: str
    alt_en: str


@dataclass(frozen=True)
class Destination:
    slug: str
    category: str
    maps_link: str
    latitude: Decimal
    longitude: Decimal
    visit_minutes: int  # editorial planning estimate (not stated by the Municipality)
    hours: Hours
    sq: Text
    en: Text
    photos: tuple[Photo, ...] = ()
    reviews: tuple[tuple[str, str, str], ...] = field(default_factory=tuple)  # (kind, field, message)


DESTINATIONS: tuple[Destination, ...] = (
    Destination(
        slug="shpellat-e-kusarit",
        category="heritage",
        maps_link="https://maps.app.goo.gl/c5C93kXf483c6d6Y6",
        latitude=Decimal("42.319471"),
        longitude=Decimal("20.446833"),
        visit_minutes=60,
        hours=Hours("open_access"),
        sq=Text(
            name="Shpellat e Kusarit",
            short_description="Dy ambiente shpellore në shkëmb, rreth 9 km nga Gjakova, të banuara që nga eneolitiku.",
            description="Shpellat e Kusarit gjenden rreth 9 km larg qytetit të Gjakovës, në anën e djathtë të rrugës "
            "Kusar–Godën. Në këtë hapësirë ndodhen dy ambiente shpellore, të cilat janë të thelluara në shkëmb dhe të "
            "mbushura me shtresa dheu të përziera me gurë e blozë. Në këto shpella janë gjetur fragmente të enëve të "
            "parahistorisë dhe fragmente tullash të antikitetit të hershëm, gjë që dëshmon se shpellat kanë qenë të "
            "banuara që në kohën e eneolitikut.",
            address="Fshati Kusar, ana e djathtë e rrugës Kusar–Godën",
            accessibility_notes="Siguria dhe qasja në shpella (shkallë, shtigje shkëmbore) ende duhet të verifikohen.",
        ),
        en=Text(
            name="Kusar Caves",
            short_description="Two rock caves about 9 km from Gjakova, inhabited since the Eneolithic.",
            description="The Kusar Caves lie about 9 km from Gjakova, on the right-hand side of the Kusar–Godën road. "
            "The site has two cave spaces cut deep into the rock and filled with layers of earth mixed with stones and "
            "soot. Fragments of prehistoric pottery and of early antique bricks found here show that the caves were "
            "inhabited as early as the Eneolithic.",
            address="Kusar village, right-hand side of the Kusar–Godën road",
            accessibility_notes="Safety and access at the caves (steps, rocky paths) still need to be verified.",
        ),
        photos=(
            Photo(
                "WhatsApp Image 2026-11-25 at 14.18.17 (1).jpeg",
                "Shkallë guri mes shkëmbinjve të mbuluar me myshk që të çojnë drejt shpellave",
                "Stone steps between moss-covered rocks leading towards the caves",
            ),
            Photo(
                "WhatsApp Image 2026-11-25 at 14.18.17.jpeg",
                "Shkallë që ngjiten në një çarje shkëmbore mes gjelbërimit",
                "Steps climbing into a rock cleft surrounded by greenery",
            ),
            Photo(
                "WhatsApp Image 2026-11-25 at 14.18.18 (1).jpeg",
                "Hyrja në çarjen shkëmbore me shkallë, parë nga shtegu",
                "The rock cleft with its stairway, seen from the path",
            ),
            Photo(
                "WhatsApp Image 2026-11-25 at 14.18.18.jpeg",
                "Shkallë druri dhe një shkallë metalike te faqja shkëmbore e shpellave",
                "Timber steps and a metal ladder at the rock face of the caves",
            ),
        ),
        reviews=(
            (
                "missing",
                "accessibility",
                "Verify on site: safety of the steps and ladder, lighting, and whether the "
                "caves themselves are open to visitors.",
            ),
        ),
    ),
    Destination(
        slug="parku-i-mbrojtur-shkugza",
        category="nature",
        maps_link="https://maps.app.goo.gl/jriMsWUfFiD83mjKA",
        latitude=Decimal("42.360057"),
        longitude=Decimal("20.421141"),
        visit_minutes=90,
        hours=Hours("open_access"),
        sq=Text(
            name="Parku i Mbrojtur Shkugza",
            short_description="Park pishash 3 km nga qendra, me 4 km shtigje për ecje dhe dy liqene të vogla.",
            description="Ndodhet në largësi prej 3 km nga qendra e qytetit. Shkugëza ka natyrë të bukur, ku "
            "kryesisht dominon pisha, ajër të pastër dhe mund të vizitohet në çdo stinë të vitit. Në brendi të parkut "
            "janë gjithsej 4 km shtigje për ecje, dy liqene artificiale të vogla dhe disa restorante për relaksim që "
            "e bëjnë këtë pjesë edhe më atraktive për t’u vizituar. Shfrytëzohet për vrapim, ecje të lirë, "
            "çiklizëm etj.",
        ),
        en=Text(
            name="Shkugza Protected Park",
            short_description="Pine park 3 km from the centre, with 4 km of walking trails and two small lakes.",
            description="The park lies 3 km from the town centre. Shkugza has beautiful nature, dominated by pine, "
            "clean air, and can be visited in every season. Inside the park there are 4 km of walking trails in "
            "total, two small artificial lakes and several restaurants, which make it even more attractive to "
            "visit. It is used for running, walking, cycling and more.",
        ),
        photos=(
            Photo(
                "WhatsApp Image 2026-11-25 at 14.18.19 (1).jpeg",
                "Pamje nga ajri e kodrës me pyll pishash, me qytetin në sfond",
                "Aerial view of the pine-forested hill with the town in the background",
            ),
            Photo(
                "WhatsApp Image 2026-11-25 at 14.18.19 (2).jpeg",
                "Pamje nga ajri e pyllit të pishave në perëndim të diellit",
                "Aerial view of the pine forest at sunset",
            ),
            Photo(
                "WhatsApp Image 2026-11-25 at 14.18.19.jpeg",
                "Pyll pishash dhe fusha përreth, parë nga ajri në vjeshtë",
                "Pine forest and surrounding fields seen from the air in autumn",
            ),
        ),
        reviews=(
            (
                "duplicate",
                "media",
                "On visual inspection “14.18.19 (2)” and “14.18.19” show the same aerial view from the same position "
                "with different framing and colour; both were kept. Choose one, or publish both.",
            ),
            ("missing", "accessibility", "Confirm trail surfaces, parking and whether the restaurants are open."),
        ),
    ),
    Destination(
        slug="drini-i-bardhe-ura-e-fshajte",
        category="nature",
        maps_link="https://maps.app.goo.gl/PceG7vFYSZqoDszQ8",
        latitude=Decimal("42.352741"),
        longitude=Decimal("20.540964"),
        visit_minutes=60,
        hours=Hours("open_access"),
        sq=Text(
            name="Lumi Drini i Bardhë – Kanioni dhe Ura e Fshajtë",
            short_description="Kanioni i Drinit të Bardhë dhe ura e gurit në rrugën Gjakovë–Prizren, me shteg dhe "
            "ballkone panoramike.",
            description="Ky lum buron në malin Zhleb të Pejës, afër fshatit Radavc, dhe ka gjatësi prej 175 km. Në "
            "rrugën Gjakovë–Prizren mund të vizitohet Ura e Fshajtë, e gjatë 37 m, e gjerë 7 m dhe e lartë 18,5 m. "
            "Afër urës gjendet Kanioni i Drinit të Bardhë, ku përgjatë tij shtrihet shtegu për ecje me 4 ballkone "
            "panoramike që e bëjnë lehtë të vizitueshëm. Në Urën e Fshajtë mbahen garat vjetore të kërcimit nga ura.",
            address="Rruga Gjakovë–Prizren, Fshaj",
        ),
        en=Text(
            name="White Drin River – Canyon and Fshajtë Bridge",
            short_description="The White Drin canyon and stone bridge on the Gjakova–Prizren road, with a trail and "
            "panoramic balconies.",
            description="The river rises on Mount Zhleb near Peja, close to the village of Radavc, and is 175 km long. "
            "On the Gjakova–Prizren road you can visit the Fshajtë Bridge, 37 m long, 7 m wide and 18.5 m high. Near "
            "the bridge is the White Drin Canyon, along which runs a walking trail with four panoramic balconies that "
            "make it easy to visit. The annual bridge-diving competition is held at the Fshajtë Bridge.",
            address="Gjakova–Prizren road, Fshaj",
        ),
        photos=(
            Photo(
                "WhatsApp Image 2026-11-25 at 14.18.20 (1).jpeg",
                "Kanioni i Drinit të Bardhë me shkëmbinj të thepisur, parë nga ajri",
                "The White Drin canyon between steep rock walls, seen from the air",
            ),
            Photo(
                "WhatsApp Image 2026-11-25 at 14.18.20 (2).jpeg",
                "Harku i gurit i Urës së Fshajtë mbi lumin, me kanionin në sfond",
                "The stone arch of Fshajtë Bridge over the river, with the canyon behind",
            ),
            Photo(
                "WhatsApp Image 2026-11-25 at 14.18.20 (3).jpeg",
                "Ura e ndriçuar natën dhe pasqyrimi i saj në lum",
                "The bridge lit up at night, reflected in the river",
            ),
            Photo(
                "WhatsApp Image 2026-11-25 at 14.18.20.jpeg",
                "Ura e Fshajtë dhe rruga mbi të, parë nga ajri, me kanionin pas saj",
                "Fshajtë Bridge and the road across it from the air, with the canyon beyond",
            ),
        ),
        reviews=(
            (
                "discrepancy",
                "name",
                "Bridge name is spelled “Fshajte”, “Fshajtë” and “Fshenjtë” in the pilot document "
                "and “Ura e Fshejtë” in the Cultural Tour; Google Maps uses “Ura e Fshajt”. "
                "Confirm the official spelling.",
            ),
            ("missing", "accessibility", "Verify trail condition, railings at the panoramic balconies and parking."),
        ),
    ),
    Destination(
        slug="xhamia-e-hadumit",
        category="religious-sites",
        maps_link="https://maps.app.goo.gl/uJ7K28U34zfPk2ff8",
        latitude=Decimal("42.379138"),
        longitude=Decimal("20.427312"),
        visit_minutes=20,
        hours=Hours("regular", ("08:00", "15:00")),
        sq=Text(
            name="Xhamia e Hadumit",
            short_description="Xhamia e ndërtuar më 1594/95 nga Sylejman Hadum Aga, simbol i qytetit të Gjakovës.",
            description="Xhamia e Hadumit, e ndërtuar në 1594/95 nga Sylejman Hadum Aga, është qendër kulturore, "
            "arsimore, fetare dhe simbol i qytetit të Gjakovës, me të cilin lidhet edhe fillimi i jetës qytetare në "
            "të. Kjo xhami e ndërtuar nga guri konsiderohet si monument i veçantë i kulturës në të gjitha trojet "
            "shqiptare. Enterierët janë të zbukuruar me arabeska, me pikturë murale, me peizazhe të stilizuara, në "
            "disa raste me motive të arkitekturës popullore, natyra të qeta, ornamente bimore, figura gjeometrike, "
            "citate të Kuranit etj. Pjesë përbërëse e kompleksit të xhamisë së Hadumit është edhe biblioteka e madhe, "
            "ndër më të vjetrat në Kosovë.",
            opening_notes="08:00–15:00 (sipas administratës së BIK-ut). E mbyllur për vizitorë gjatë kohës së lutjeve.",
        ),
        en=Text(
            name="Hadum Mosque",
            short_description="Mosque built in 1594/95 by Sylejman Hadum Aga, a symbol of the town of Gjakova.",
            description="The Hadum Mosque, built in 1594/95 by Sylejman Hadum Aga, is a cultural, educational and "
            "religious centre and a symbol of Gjakova, linked to the beginning of urban life in the town. Built of "
            "stone, it is regarded as a special cultural monument across all Albanian lands. Its interiors are "
            "decorated with arabesques, mural paintings, stylised landscapes (in some cases with motifs of vernacular "
            "architecture), still lifes, plant ornaments, geometric figures and Quranic quotations. The complex also "
            "includes the large library, among the oldest in Kosovo.",
            opening_notes="08:00–15:00 (according to the Islamic Community administration). Closed to visitors "
            "during prayer times.",
        ),
        photos=(
            Photo(
                "WhatsApp Image 2026-11-25 at 14.09.34.jpeg",
                "Xhamia e Hadumit me kube dhe minare, parë nga ajri mbi çatitë e Çarshisë",
                "Hadum Mosque with its dome and minaret, seen from the air above the bazaar roofs",
            ),
            Photo(
                "WhatsApp Image 2026-11-25 at 14.09.35 (1).jpeg",
                "Hajati me harqe dhe hyrja e xhamisë, me minaren e gurit në të djathtë",
                "The arched portico and entrance of the mosque, with the stone minaret on the right",
            ),
        ),
        reviews=(
            (
                "discrepancy",
                "history",
                "Construction date: “1594/95” in the pilot document, “between 1594 and 1596” in "
                "the City Tour. Confirm which date to publish.",
            ),
            (
                "missing",
                "opening_hours",
                "Days of the week for 08:00–15:00 and the prayer times are not stated; "
                "confirm with the Islamic Community (BIK) administration. Stored as every day 08:00–15:00 meanwhile.",
            ),
            ("missing", "media", "The 3D pilot asks for the interior; the two photographs show the exterior only."),
        ),
    ),
    Destination(
        slug="kulla-e-sahatit",
        category="heritage",
        maps_link="https://maps.app.goo.gl/YzYEfxurCH242tKE7",
        latitude=Decimal("42.380550"),
        longitude=Decimal("20.428199"),
        visit_minutes=15,
        hours=Hours("by_appointment"),
        sq=Text(
            name="Sahat Kulla",
            short_description="Kulla e Sahatit në bërthamën e Çarshisë së Madhe, e rindërtuar pranë themeleve të saj.",
            description="Objekti është ndërtuar në shek. XIX dhe gjendet në bërthamën e Çarshisë së Madhe, "
            "saktësisht në vendin e quajtur “Fusha e Sahatit”. Kulla e Sahatit u dogj më 1912 nga ushtria malazeze, "
            "me ç’rast edhe mekanizmi i orës është hequr dhe bartur në Mal të Zi. Sot ekziston Kulla e re e Sahatit, "
            "e rindërtuar në afërsi të themeleve ekzistuese, me një lartësi prej 30 m dhe gjerësi prej 4,10 × 4,10 m.",
            opening_notes="Vizitat vetëm me kërkesë paraprake te Drejtoria për Kulturë, Rini dhe Sport.",
        ),
        en=Text(
            name="Clock Tower (Sahat Kulla)",
            short_description="The clock tower at the heart of the Grand Bazaar, rebuilt near its original "
            "foundations.",
            description="The tower was built in the 19th century and stands at the heart of the Grand Bazaar, at the "
            "place called “Fusha e Sahatit” (Clock Square). It was burned in 1912 by the Montenegrin army, when the "
            "clock mechanism was removed and taken to Montenegro. Today a new Clock Tower stands, rebuilt near the "
            "existing foundations; it is 30 m high and 4.10 × 4.10 m wide.",
            opening_notes="Visits only by prior request to the Directorate for Culture, Youth and Sport.",
        ),
        reviews=(
            (
                "discrepancy",
                "history",
                "Construction date: “19th century” in the pilot document, “late-16th-century” "
                "in the City Tour; OpenStreetMap tags the building “XVI”. Confirm before publishing either date.",
            ),
            ("missing", "media", "No photograph of the Clock Tower was supplied."),
        ),
    ),
)

# Facts about other places that need review but change no record.
OTHER_REVIEWS: tuple[tuple[str, str, str, str], ...] = (
    (
        "muzeu-etnografik-gjakove",
        "discrepancy",
        "history",
        "The City Tour dates the museum house to 1830; OpenStreetMap tags the building 1810. The catalogue summary "
        "does not give a construction year. Confirm before publishing a date.",
    ),
)
