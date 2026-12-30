"""A profil opcionális NAV-mezőinek közös mezőjegyzéke."""

OPTIONAL_FIELDS = {
    "site_country_code": ("Telephely országkódja", 2),
    "site_postal_code": ("Telephely irányítószáma", 10),
    "site_city": ("Telephely települése", 255),
    "site_address": ("Telephely többi címadata", 255),
    "address_card_number": ("Lakcímkártyaszám", 8),
    "statistical_number": ("Statisztikai számjel", 50),
    "farmer_registry_number": ("Földműves nyilvántartási szám", 50),
    "personal_number": ("Személyi szám", 50),
    "health_insurance_number": ("TAJ", 50),
    "identity_card_number": ("Személyi igazolvány száma", 50),
    "driving_licence_number": ("Jogosítvány", 50),
    "chamber_id": ("Agrárkamarai azonosító", 50),
    "farmer_decision_number": ("Földműves bejegyző határozatszám", 50),
    "mvh_nebih_client_id": ("MVH/NÉBIH ügyfélazonosító", 50),
    "felir_id": ("Felír azonosító", 50),
    "producer_card_number": ("Őstermelői igazolvány száma", 50),
    "nebih_activity_id": ("NÉBIH tevékenység azonosító", 50),
}
