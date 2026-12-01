# ruff: noqa: RUF001  (typographic dashes and apostrophes are part of the visitor text)
"""Reviewable source content for the first heritage import (drafts only; never published by the import).

Museum sections restate docs/ETHNOGRAPHIC_MUSEUM_REVIEW_DRAFT.md, which summarises *Muzeu Etnografik i Gjakovës
(Katalog)*, Gjakovë, 2024 (146 pages), with PDF page references. Nothing here goes beyond that draft: objects are
listed only where the draft names them, and catalogue pages are attached to a single object only where the draft
gives that page for exactly those objects.

The festival overview paraphrases https://fondacionipergjakoven.org/ditet-e-nentorit/ (read 2026-11-23). That page
publishes the purpose, the first edition (November 2024), activity types and three venue names. It publishes no
dated programme, so no event sessions are imported.
"""

from dataclasses import dataclass, field
from typing import Literal

Locale = Literal["sq", "en"]

MUSEUM_KEY = "ethnographic-museum-gjakova"
# Slugs tried, in order, when the editor does not name the museum place (see app.scripts.import_heritage).
MUSEUM_PLACE_SLUGS = ("muzeu-etnografik-gjakove", "ethnographic-museum-gjakova", "muzeu-etnografik")
MUSEUM_NAME_HINTS = ("etnograf", "ethnograph", "etnolog", "ethnolog")

CATALOGUE_SOURCE = {
    "sq": "Muzeu Etnografik i Gjakovës (Katalog), Gjakovë 2024. Autore: Albina Golaj; eksperti i trashëgimisë: "
    "Besmir Hasi",
    "en": "Muzeu Etnografik i Gjakovës (catalogue), Gjakova 2024. Prepared by Albina Golaj and Besmir Hasi",
}
CATALOGUE_RIGHTS = (
    "Copyright: the authors and the museum (catalogue pp. 4–5). Original summary, no catalogue text or scans "
    "reproduced. Publication permission, image reuse and current exhibition availability still need written "
    "confirmation from the museum."
)


@dataclass(frozen=True)
class Item:
    title: str
    detail: str | None = None
    pages: str | None = None


@dataclass(frozen=True)
class Text:
    title: str
    body: str
    highlights: tuple[Item, ...] = ()


@dataclass(frozen=True)
class Section:
    key: str  # history, architecture, ...
    pages: str
    order: int
    texts: dict[Locale, Text] = field(default_factory=dict)


MUSEUM_SECTIONS: tuple[Section, ...] = (
    Section(
        "history",
        "pp. 16–17",
        10,
        {
            "sq": Text(
                "Historia e muzeut",
                "Muzeu i Qytetit u themelua më 9 tetor 1951. Koleksionit të tij iu shtuan me kalimin e kohës "
                "objekte etnografike dhe gjetje arkeologjike.",
                (
                    Item("9 tetor 1951", "Themelohet Muzeu i Qytetit.", "pp. 16–17"),
                    Item("Më vonë", "Koleksioni zgjerohet me objekte etnografike dhe gjetje arkeologjike."),
                ),
            ),
            "en": Text(
                "Museum history",
                "The city museum dates to 9 October 1951. Its holdings grew to include objects from everyday life "
                "and archaeological finds.",
                (
                    Item("9 October 1951", "The city museum is founded.", "pp. 16–17"),
                    Item("Later", "The collection grows to include everyday objects and archaeological finds."),
                ),
            ),
        },
    ),
    Section(
        "architecture",
        "pp. 22–23, 61",
        20,
        {
            "sq": Text(
                "Arkitektura tradicionale",
                "Shtëpia ka dy nivele. Kati përdhes shërbente si depo, ndërsa familja banonte lart. Dy çardakët "
                "janë pjesë e hapësirës së banimit.",
                (
                    Item("Kati përdhes", "Shërbente si depo."),
                    Item("Kati i sipërm", "Hapësira ku banonte familja."),
                    Item("Dy çardakë", "Pjesë e hapësirës së banimit."),
                ),
            ),
            "en": Text(
                "Traditional architecture",
                "The house had storage downstairs and living rooms upstairs. Two enclosed balconies formed part of "
                "the family’s living space.",
                (
                    Item("Ground floor", "Used for storage."),
                    Item("Upper floor", "Where the family lived."),
                    Item("Two enclosed balconies (çardak)", "Part of the living space."),
                ),
            ),
        },
    ),
    Section(
        "exhibitions",
        "pp. 33, 55",
        30,
        {
            "sq": Text(
                "Ekspozitat",
                "Katalogu dokumenton një kënd me enë bakri dhe odën e mysafirëve me tavan të zbukuruar.",
                (Item("Këndi i enëve të bakrit"), Item("Oda e mysafirëve", "Me tavan të zbukuruar.")),
            ),
            "en": Text(
                "Exhibitions",
                "The catalogue records a display of copper vessels and a guest room with a decorated ceiling.",
                (Item("Copper vessels display"), Item("Guest room", "With a decorated ceiling.")),
            ),
        },
    ),
    Section(
        "crafts",
        "pp. 43, 79",
        40,
        {
            "sq": Text(
                "Zejet tradicionale",
                "Veglat e marangozit dhe vekët për pëlhura e qilima tregojnë dy mënyra pune me dru dhe fije.",
                (Item("Veglat e marangozit", "Puna me dru."), Item("Vekët", "Për pëlhura dhe qilima.")),
            ),
            "en": Text(
                "Traditional crafts",
                "Carpenters’ tools and looms for fabric and carpets illustrate woodworking and weaving.",
                (Item("Carpenters’ tools", "Woodworking."), Item("Looms", "For fabric and carpets.")),
            ),
        },
    ),
    Section(
        "artifacts",
        "p. 115",
        50,
        {
            "sq": Text(
                "Objekte historike",
                "Ndër instrumentet muzikore të dokumentuara janë çiftelia dhe sharkia të shekullit XX.",
                (
                    Item("Çiftelia", "Instrument me tela, shekulli XX.", "p. 115"),
                    Item("Sharkia", "Instrument me tela, shekulli XX.", "p. 115"),
                ),
            ),
            "en": Text(
                "Historical artifacts",
                "The catalogue identifies two twentieth-century string instruments, a çifteli and a sharki.",
                (
                    Item("Çifteli", "String instrument, twentieth century.", "p. 115"),
                    Item("Sharki", "String instrument, twentieth century.", "p. 115"),
                ),
            ),
        },
    ),
    Section(
        "textiles",
        "pp. 91, 97, 109",
        60,
        {
            "sq": Text(
                "Veshje dhe tekstile",
                "Veshja e gruas nga Zymi, jeleku i nuses nga qyteti dhe mbulesa e djepit nga Hasi dëshmojnë "
                "përdorime të ndryshme të tekstileve.",
                (Item("Veshja e gruas nga Zymi"), Item("Jeleku i nuses nga qyteti"), Item("Mbulesa e djepit nga Hasi")),
            ),
            "en": Text(
                "Clothing and textiles",
                "The examples include women’s clothing from Zym, an urban bridal vest and a cradle cover from Has.",
                (Item("Women’s clothing from Zym"), Item("Urban bridal vest"), Item("Cradle cover from Has")),
            ),
        },
    ),
    Section(
        "household",
        "pp. 73, 121",
        70,
        {
            "sq": Text(
                "Orendi dhe sende shtëpiake",
                "Arkat shërbenin për ruajtjen e sendeve familjare. Katalogu paraqet edhe enë uji dhe havan për "
                "shtypje.",
                (Item("Arkat", "Për ruajtjen e sendeve familjare."), Item("Enët e ujit"), Item("Havani")),
            ),
            "en": Text(
                "Household objects",
                "Storage chests appear alongside domestic implements such as water jugs and a mortar.",
                (Item("Storage chests", "For keeping family belongings."), Item("Water jugs"), Item("Mortar")),
            ),
        },
    ),
)


FESTIVAL_SERIES = "ditet-e-nentorit"
FESTIVAL_SOURCE_URL = "https://fondacionipergjakoven.org/ditet-e-nentorit/"
FESTIVAL_SOURCE = {
    "sq": "Fondacioni për Gjakovën, faqja “Ditët e Nëntorit” (lexuar më 23.11.2026)",
    "en": "Fondacioni për Gjakovën, “Ditët e Nëntorit” web page (read 23 November 2026)",
}
FESTIVAL_RIGHTS = (
    "Original summary of the organiser's public page; no text or images copied. The page itself does not name an "
    "organiser (it is published by Fondacioni për Gjakovën) and states no content licence. The Albanian summary "
    "was drafted from the page's English text and needs native-language review. No dated programme is published: "
    "add sessions only from an organiser-confirmed schedule."
)
FESTIVAL_TEXTS: dict[Locale, Text] = {
    "sq": Text(
        "Ditët e Nëntorit",
        "Ditët e Nëntorit është një festival kulturor që përkujton dhe nderon simbolet, historinë dhe trashëgiminë "
        "shpirtërore të flamurit kombëtar. Edicioni i parë u mbajt në nëntor 2024. Gjatë muajit nëntor, festivali "
        "sjell në Gjakovë artistë nga Kosova, Shqipëria dhe diaspora shqiptare.\n\n"
        "Synimet e shpallura: promovimi i pasurisë kulturore shqiptare, mbështetja e artistëve, nxitja e turizmit "
        "kulturor dhe e vetëdijes për trashëgiminë kombëtare, si dhe forcimi i bizneseve vendore dhe i zhvillimit "
        "ekonomik përmes kulturës dhe komunitetit.\n\n"
        "Llojet e aktiviteteve të përshkruara: shfaqje opere dhe baleti; koncerte gala dhe muzikë tradicionale; "
        "koncerte të ansambleve folklorike; koloni piktorësh dhe ekspozita; panele diskutimi dhe fjalime "
        "motivuese; panaire me ushqime, pije dhe punime artizanale shqiptare.",
        (
            Item("Edicioni i parë", "Nëntor 2024"),
            Item("Pallati i Kulturës “Asim Vokshi”", "Vend i aktiviteteve sipas organizatorit."),
            Item("Shkolla e Muzikës “Prenk Jakova”", "Vend i aktiviteteve sipas organizatorit."),
            Item("Çarshia e Madhe", "Vend i aktiviteteve sipas organizatorit (në faqe: “Qarshia e Madhe”)."),
        ),
    ),
    "en": Text(
        "Ditët e Nëntorit (November Days)",
        "Ditët e Nëntorit is a cultural festival that commemorates and honours the symbols, history and spiritual "
        "heritage of the Albanian national flag. Its first edition was held in November 2024. Throughout November "
        "it brings artists from Kosovo, Albania and the Albanian diaspora to Gjakova.\n\n"
        "Its stated aims are to promote Albanian cultural heritage, support artists, encourage cultural tourism and "
        "awareness of national heritage, and strengthen local businesses and economic development through culture "
        "and community.\n\n"
        "Activity types described by the organiser: opera and ballet performances; gala concerts and traditional "
        "music; folklore ensemble concerts; painters' colonies and exhibitions; discussion panels and motivational "
        "talks; markets with Albanian food, drinks and handicrafts.",
        (
            Item("First edition", "November 2024"),
            Item("“Asim Vokshi” Palace of Culture", "Venue named by the organiser."),
            Item("“Prenk Jakova” Music School", "Venue named by the organiser."),
            Item("Çarshia e Madhe", "Venue named by the organiser (spelled “Qarshia e Madhe” on the page)."),
        ),
    ),
}
