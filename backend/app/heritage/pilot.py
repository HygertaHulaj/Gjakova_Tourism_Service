# ruff: noqa: RUF001  (typographic dashes and quotes are part of the visitor text)
"""Pilot places for central Gjakova, imported as DRAFTS for municipal verification (never published here).

Every value has a source; nothing is filled in to make a record look complete:
* Coordinates and street names come from the OpenStreetMap extract in tmp/stacknova-city-osm.xml (OSM data as of
  2026-11-22, © OpenStreetMap contributors, ODbL). For buildings the point is the centroid of the mapped outline.
* Hadum Mosque text: English Wikipedia "Hadum Mosque" (CC BY-SA 4.0), read 2026-11-24, paraphrased.
* Ethnographic Museum text: the reviewed catalogue summary (docs/ETHNOGRAPHIC_MUSEUM_REVIEW_DRAFT.md).
* Grand Bazaar and Clock Tower text: original summaries of institutional sources awaiting municipal review.
* Opening hours are unknown for all places (opening_hours_mode = unknown), which also blocks publication until the
  Municipality provides them. Visit durations are editorial planning estimates and say so in the source note.

Slugs match the guided tour registry (frontend/src/map/heritageTours.ts) and the museum heritage import.
"""

from dataclasses import dataclass
from decimal import Decimal

RETRIEVED = "2026-11-24"
OSM = "OpenStreetMap {ref} (© OpenStreetMap contributors, ODbL; data as of 2026-11-22)"


@dataclass(frozen=True)
class PilotText:
    name: str
    short_description: str
    description: str | None = None
    history: str | None = None
    address: str | None = None


@dataclass(frozen=True)
class PilotPlace:
    slug: str
    category: str
    osm_ref: str
    latitude: Decimal
    longitude: Decimal
    visit_minutes: int
    sources: str
    sq: PilotText
    en: PilotText

    @property
    def verification_source(self) -> str:
        return (
            f"DRAFT, needs on-site municipal verification. Location: {OSM.format(ref=self.osm_ref)}. "
            f"Text: {self.sources}. Opening hours: not yet provided. "
            f"Visit duration {self.visit_minutes} min is an editorial estimate."
        )[:500]


PILOT_PLACES: tuple[PilotPlace, ...] = (
    PilotPlace(
        slug="xhamia-e-hadumit",
        category="religious-sites",
        osm_ref="way 490743943",
        latitude=Decimal("42.379204"),
        longitude=Decimal("20.427291"),
        visit_minutes=20,
        sources=f"Wikipedia “Hadum Mosque” (CC BY-SA 4.0), read {RETRIEVED}",
        sq=PilotText(
            name="Xhamia e Hadumit",
            short_description="Xhami osmane në Çarshinë e Vjetër, e përfunduar më 1594/95 dhe e quajtur sipas "
            "themeluesit, Hadum Agës.",
            description="Xhamia u ndërtua në dekadën e fundit të shekullit XVI (1594/95), me financimin e Hadum "
            "Sylejman Efendisë (Hadum Agës), në Çarshinë e Vjetër. Ka sallë lutjeje, hajat dhe një minare.",
            history="Në vitin 1999 kompleksi përreth u dogj; xhamia dhe minarja mbijetuan. Restaurimi përfundoi "
            "në vitin 2005. Xhamia është trashëgimi kulturore nën mbrojtje të përhershme.",
        ),
        en=PilotText(
            name="Hadum Mosque",
            short_description="Ottoman-era mosque in the Old Bazaar, completed in 1594/95 and named after its "
            "founder, Hadum Aga.",
            description="The mosque was built in the last decade of the 16th century (1594/95), financed by Hadum "
            "Sylejman Efendi (Hadum Aga), in the Old Bazaar. It has a prayer hall, a covered porch (hajat) and one "
            "minaret.",
            history="In 1999 the surrounding complex burned; the mosque and its minaret survived. Restoration was "
            "completed in 2005. The mosque is cultural heritage under permanent protection.",
        ),
    ),
    PilotPlace(
        slug="carshia-e-madhe",
        category="heritage",
        osm_ref="node 11773457481",
        latitude=Decimal("42.379217"),
        longitude=Decimal("20.427975"),
        visit_minutes=45,
        sources="Kosovo Council for Cultural Heritage, https://kktk.rks-gov.net/en/location/hadum-aga-mosque/ "
        f"(read {RETRIEVED}; original summary, media rights unconfirmed)",
        sq=PilotText(
            name="Çarshia e Madhe",
            short_description="Çarshia historike e Gjakovës.",
            description="Çarshia është një tërësi urbane historike e Gjakovës.",
            history="Xhamia e Hadum Agës ndodhet në zemër të kësaj tërësie.",
        ),
        en=PilotText(
            name="Grand Bazaar (Çarshia e Madhe)",
            short_description="The historic bazaar of Gjakova.",
            description="The Old Bazaar is a historic urban ensemble in Gjakova.",
            history="Hadum Aga Mosque stands at the heart of the ensemble.",
        ),
    ),
    PilotPlace(
        slug="kulla-e-sahatit",
        category="heritage",
        osm_ref="way 491084607",
        latitude=Decimal("42.380511"),
        longitude=Decimal("20.428147"),
        visit_minutes=15,
        sources="Kosovo Ministry of Culture, inventory entry 2708 (2022–2023), "
        "https://www.mkrs-ks.org/repository/docs/CULTURAL_HERITAGE_LIST_UNDER_TEMPORARY_PROTECTION__2022-2023.pdf "
        f"(read {RETRIEVED}; original summary, media rights unconfirmed)",
        sq=PilotText(
            name="Kulla e Sahatit",
            short_description="Kulla historike e sahatit në Gjakovë.",
            description="Inventari i trashëgimisë kulturore të Kosovës e rendit Kullën e Sahatit me numrin 2708.",
            address="Rruga Mazllum Lakuci, Gjakovë",
        ),
        en=PilotText(
            name="Clock Tower",
            short_description="The historic clock tower of Gjakova.",
            description="Kosovo’s cultural heritage inventory records the Gjakova Clock Tower under entry 2708.",
            address="Mazllum Lakuci Street, Gjakova",
        ),
    ),
    PilotPlace(
        slug="muzeu-etnografik-gjakove",
        category="museums",
        osm_ref="way 275466162",
        latitude=Decimal("42.379464"),
        longitude=Decimal("20.430605"),
        visit_minutes=45,
        sources="Muzeu Etnografik i Gjakovës (catalogue), Gjakovë 2024, pp. 16–17 and 22–23 "
        "(summary in docs/ETHNOGRAPHIC_MUSEUM_REVIEW_DRAFT.md); publication permission pending",
        sq=PilotText(
            name="Muzeu Etnografik i Gjakovës",
            short_description="Muze i jetës së përditshme dhe i zejeve, në një shtëpi tradicionale me dy nivele.",
            description="Shtëpia ka dy nivele. Kati përdhes shërbente si depo, ndërsa familja banonte lart. Dy "
            "çardakët janë pjesë e hapësirës së banimit.",
            history="Muzeu i Qytetit u themelua më 9 tetor 1951. Koleksionit të tij iu shtuan me kalimin e kohës "
            "objekte etnografike dhe gjetje arkeologjike.",
            address="Rruga Nënë Tereza, Gjakovë",
        ),
        en=PilotText(
            name="Ethnographic Museum of Gjakova",
            short_description="A museum of everyday life and crafts in a traditional two-level house.",
            description="The house had storage downstairs and living rooms upstairs. Two enclosed balconies formed "
            "part of the family’s living space.",
            history="The city museum dates to 9 October 1951. Its holdings grew to include objects from everyday "
            "life and archaeological finds.",
            address="Nënë Tereza Street, Gjakova",
        ),
    ),
)
