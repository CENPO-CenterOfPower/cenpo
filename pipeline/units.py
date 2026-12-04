"""Azerbaijan's economic regions and administrative units for the CenPo prototype.

Economic regions and their membership: Decree of the President of the Republic of Azerbaijan
"Azərbaycan Respublikasında iqtisadi rayonların yeni bölgüsü haqqında", 7 July 2021 (text checked against
https://www.taxes.gov.az/az/post/1447). Order and wording follow clause 1 of the decree.

Unit codes are ISO 3166-2:AZ. `ne` lists the Natural Earth 1:10m admin-1 features that make up the unit's
prototype outline (Natural Earth names are outdated or wrong in places; they are matched here, not shown).
`center` is the GeoNames name of the unit's administrative centre (coordinates from GeoNames, CC BY 4.0).
"""

REGIONS = [
    # fips (decree clause), short name, full official name, English name, abbreviation
    ("01", "Bakı", "Bakı iqtisadi rayonu", "Baku", "BAK"),
    ("02", "Naxçıvan", "Naxçıvan iqtisadi rayonu", "Nakhchivan", "NAX"),
    ("03", "Abşeron–Xızı", "Abşeron–Xızı iqtisadi rayonu", "Absheron–Khizi", "ABX"),
    ("04", "Dağlıq Şirvan", "Dağlıq Şirvan iqtisadi rayonu", "Mountainous Shirvan", "DŞR"),
    ("05", "Gəncə–Daşkəsən", "Gəncə–Daşkəsən iqtisadi rayonu", "Ganja–Dashkasan", "GDŞ"),
    ("06", "Qarabağ", "Qarabağ iqtisadi rayonu", "Karabakh", "QRB"),
    ("07", "Qazax–Tovuz", "Qazax–Tovuz iqtisadi rayonu", "Gazakh–Tovuz", "QTZ"),
    ("08", "Quba–Xaçmaz", "Quba–Xaçmaz iqtisadi rayonu", "Guba–Khachmaz", "QXÇ"),
    ("09", "Lənkəran–Astara", "Lənkəran–Astara iqtisadi rayonu", "Lankaran–Astara", "LNA"),
    ("10", "Mərkəzi Aran", "Mərkəzi Aran iqtisadi rayonu", "Central Aran", "MAR"),
    ("11", "Mil–Muğan", "Mil–Muğan iqtisadi rayonu", "Mil–Mughan", "MMG"),
    ("12", "Şəki–Zaqatala", "Şəki–Zaqatala iqtisadi rayonu", "Shaki–Zagatala", "ŞZQ"),
    ("13", "Şərqi Zəngəzur", "Şərqi Zəngəzur iqtisadi rayonu", "East Zangezur", "ŞZN"),
    ("14", "Şirvan–Salyan", "Şirvan–Salyan iqtisadi rayonu", "Shirvan–Salyan", "ŞSL"),
]

# code, official name, kind ("şəhər" | "rayon"), region fips, Natural Earth selectors, GeoNames centre name
# NE selector = (NE "name", NE "type_en") — type_en is "District" or "Municipality".
UNITS = [
    # 1 Bakı
    ("AZ-BA", "Bakı", "şəhər", "01", [("Bakı", "Municipality")], "Baku"),
    # 2 Naxçıvan
    ("AZ-NV", "Naxçıvan", "şəhər", "02", [("Naxçıvan", "Municipality")], "Naxçıvan"),
    ("AZ-BAB", "Babək", "rayon", "02", [("Babək", "District")], "Babak"),
    ("AZ-CUL", "Culfa", "rayon", "02", [("Culfa", "District")], "Julfa"),
    ("AZ-KAN", "Kəngərli", "rayon", "02", [("Kangarli", "District")], "Givrag"),
    ("AZ-ORD", "Ordubad", "rayon", "02", [("Ordubad", "District")], "Ordubad"),
    ("AZ-SAD", "Sədərək", "rayon", "02", [("Sədərək", "District")], "Heydarabad"),
    ("AZ-SAH", "Şahbuz", "rayon", "02", [("Şahbuz", "District")], "Shahbuz"),
    ("AZ-SAR", "Şərur", "rayon", "02", [("Şərur", "District")], "Sharur City"),
    # 3 Abşeron–Xızı
    ("AZ-SM", "Sumqayıt", "şəhər", "03", [("Sumqayıt", "Municipality")], "Sumgayit"),
    ("AZ-ABS", "Abşeron", "rayon", "03", [("Abşeron", "District")], "Khirdalan"),
    ("AZ-XIZ", "Xızı", "rayon", "03", [("Xizı", "District")], "Khizi"),
    # 4 Dağlıq Şirvan
    ("AZ-AGU", "Ağsu", "rayon", "04", [("Ağsu", "District")], "Aghsu"),
    ("AZ-ISM", "İsmayıllı", "rayon", "04", [("İsmayıllı", "District")], "Ismayilli"),
    ("AZ-QOB", "Qobustan", "rayon", "04", [("Qobustan", "District")], "Gobustan"),
    ("AZ-SMI", "Şamaxı", "rayon", "04", [("Şamaxı", "District")], "Shamakhi"),
    # 5 Gəncə–Daşkəsən
    ("AZ-GA", "Gəncə", "şəhər", "05", [("Gəncə", "Municipality")], "Ganja"),
    ("AZ-NA", "Naftalan", "şəhər", "05", [("Naftalan", "Municipality")], "Naftalan"),
    ("AZ-DAS", "Daşkəsən", "rayon", "05", [("Daşkəsən", "District")], "Dashkasan"),
    ("AZ-GOR", "Goranboy", "rayon", "05", [("Goranboy", "District")], "Goranboy"),
    ("AZ-GYG", "Göygöl", "rayon", "05", [("Xanlar", "District")], "Goygol"),
    ("AZ-SMX", "Samux", "rayon", "05", [("Samux", "District")], "Samukh"),
    # 6 Qarabağ
    ("AZ-XA", "Xankəndi", "şəhər", "06", [("@xankendi", None)], "Khankendi"),
    ("AZ-AGC", "Ağcabədi", "rayon", "06", [("Ağcabədi", "District")], "Aghjabadi"),
    ("AZ-AGM", "Ağdam", "rayon", "06", [("Ağdam", "District")], "Aghdam"),
    ("AZ-BAR", "Bərdə", "rayon", "06", [("Bərdə", "District")], "Barda"),
    ("AZ-FUZ", "Füzuli", "rayon", "06", [("Füzuli", "District")], "Fuzuli"),
    ("AZ-XCI", "Xocalı", "rayon", "06", [("@xocali", None)], "Khojaly"),
    ("AZ-XVD", "Xocavənd", "rayon", "06", [("Xocavənd", "District")], "Khojavend"),
    ("AZ-SUS", "Şuşa", "rayon", "06", [("Şuşa", "District"), ("Şuşa", "Municipality")], "Shusha"),
    ("AZ-TAR", "Tərtər", "rayon", "06", [("Tərtər", "District")], "Tartar"),
    # 7 Qazax–Tovuz
    ("AZ-AGA", "Ağstafa", "rayon", "07", [("Ağstafa", "District")], "Aghstafa"),
    ("AZ-GAD", "Gədəbəy", "rayon", "07", [("Gədəbəy", "District")], "Gadabay"),
    ("AZ-QAZ", "Qazax", "rayon", "07", [("Qazax", "District")], "Gazakh"),
    ("AZ-SKR", "Şəmkir", "rayon", "07", [("Şəmkir", "District")], "Shamkhir"),
    ("AZ-TOV", "Tovuz", "rayon", "07", [("Tovuz", "District")], "Tovuz"),
    # 8 Quba–Xaçmaz
    ("AZ-XAC", "Xaçmaz", "rayon", "08", [("Xaçmaz", "District")], "Xaçmaz"),
    ("AZ-QBA", "Quba", "rayon", "08", [("Quba", "District")], "Quba"),
    ("AZ-QUS", "Qusar", "rayon", "08", [("Qusar", "District")], "Qusar"),
    ("AZ-SIY", "Siyəzən", "rayon", "08", [("Siyəzən", "District")], "Siyazan"),
    ("AZ-SBN", "Şabran", "rayon", "08", [("Dəvəçi", "District")], "Divichibazar"),
    # 9 Lənkəran–Astara
    ("AZ-AST", "Astara", "rayon", "09", [("Astara", "District")], "Astara"),
    ("AZ-CAL", "Cəlilabad", "rayon", "09", [("Cəlilabad", "District")], "Jalilabad"),
    ("AZ-LER", "Lerik", "rayon", "09", [("Lerik", "District")], "Lerik"),
    ("AZ-LAN", "Lənkəran", "rayon", "09", [("@lankaran_rayon", None), ("@lankaran_city", None)], "Lankaran"),
    ("AZ-MAS", "Masallı", "rayon", "09", [("Masallı", "District")], "Masally"),
    ("AZ-YAR", "Yardımlı", "rayon", "09", [("Yardımlı", "District")], "Yardımlı"),
    # 10 Mərkəzi Aran
    ("AZ-MI", "Mingəçevir", "şəhər", "10", [("Mingəçevir", "Municipality")], "Mingachevir"),
    ("AZ-AGS", "Ağdaş", "rayon", "10", [("Ağdaş", "District")], "Ağdaş"),
    ("AZ-GOY", "Göyçay", "rayon", "10", [("Göyçay", "District")], "Göyçay"),
    ("AZ-KUR", "Kürdəmir", "rayon", "10", [("Kürdəmir", "District")], "Kyurdarmir"),
    ("AZ-UCA", "Ucar", "rayon", "10", [("Ucar", "District")], "Ujar"),
    ("AZ-YEV", "Yevlax", "rayon", "10", [("Yevlakh Rayon", "District"), ("Yevlakh", "Municipality")], "Yevlakh"),
    ("AZ-ZAR", "Zərdab", "rayon", "10", [("Zərdab", "District")], "Zardob"),
    # 11 Mil–Muğan
    ("AZ-BEY", "Beyləqan", "rayon", "11", [("Beyləqan", "District")], "Beylagan"),
    ("AZ-IMI", "İmişli", "rayon", "11", [("İmişli", "District")], "Imishli"),
    ("AZ-SAT", "Saatlı", "rayon", "11", [("Saatlı", "District")], "Saatlı"),
    ("AZ-SAB", "Sabirabad", "rayon", "11", [("Sabirabad", "District")], "Sabirabad"),
    # 12 Şəki–Zaqatala
    ("AZ-BAL", "Balakən", "rayon", "12", [("Balakən", "District")], "Belokany"),
    ("AZ-QAX", "Qax", "rayon", "12", [("Qax", "District")], "Qax"),
    ("AZ-QAB", "Qəbələ", "rayon", "12", [("Qəbələ", "District")], "Qabala"),
    ("AZ-OGU", "Oğuz", "rayon", "12", [("Oğuz", "District")], "Oğuz"),
    ("AZ-SAK", "Şəki", "rayon", "12", [("Şəki", "District"), ("Şəki", "Municipality")], "Sheki"),
    ("AZ-ZAQ", "Zaqatala", "rayon", "12", [("Zaqatala", "District")], "Zaqatala"),
    # 13 Şərqi Zəngəzur
    ("AZ-CAB", "Cəbrayıl", "rayon", "13", [("Cəbrayıl", "District")], "Jabrayil"),
    ("AZ-KAL", "Kəlbəcər", "rayon", "13", [("Kəlbəcər", "District")], "Kalbajar"),
    ("AZ-QBI", "Qubadlı", "rayon", "13", [("Qubadli", "District")], "Qubadlı"),
    ("AZ-LAC", "Laçın", "rayon", "13", [("@lacin", None)], "Laçın"),
    ("AZ-ZAN", "Zəngilan", "rayon", "13", [("Zəngilan", "District")], "Zangilan"),
    # 14 Şirvan–Salyan
    ("AZ-SR", "Şirvan", "şəhər", "14", [("Shirvan", "Municipality")], "Şirvan"),
    ("AZ-BIL", "Biləsuvar", "rayon", "14", [("Biləsuvar", "District")], "Pushkino"),
    ("AZ-HAC", "Hacıqabul", "rayon", "14", [("Hajigabul", "District")], "Hacıqabul"),
    ("AZ-NEF", "Neftçala", "rayon", "14", [("Neftçala", "District")], "Neftçala"),
    ("AZ-SAL", "Salyan", "rayon", "14", [("Salyan", "District")], "Salyan"),
]

# GeoNames names that are ambiguous in the AZ extract: pin the right record by its coordinates.
CENTER_PIN = {
    "Gobustan": (40.5336, 48.92819),  # Qobustan rayon centre, not the Qaradağ settlement of the same name
}

# Official Azerbaijani names of the administrative centres (GeoNames spells many in English).
CENTER_NAME = {
    "AZ-ABS": "Xırdalan", "AZ-XIZ": "Xızı", "AZ-KAN": "Qıvraq", "AZ-SAD": "Heydərabad", "AZ-SBN": "Şabran",
    "AZ-BIL": "Biləsuvar", "AZ-SMX": "Nəbiağalı",
}

# Rivers: Natural Earth names → official Azerbaijani names, for rivers that flow in Azerbaijan.
RIVER_NAMES = {
    "Kura": "Kür", "Aras": "Araz", "Samur": "Samur", "Alazani": "Qanıx", "Iori": "Qabırrı", "Terter": "Tərtər",
    "Vorotan": "Bərgüşad",
}
