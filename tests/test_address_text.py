"""Anschriften lesen: Schreibweisen, Fallen und Vergleiche."""

from __future__ import annotations

import time

import pytest

from autoapplication.core import addresses
from autoapplication.core.address_text import (
    find_addresses,
    official_street,
    page_addresses,
    place_fits,
    same_street,
)
from autoapplication.core.ostjob import contact_address_from_text
from autoapplication.core.pipeline import Pipeline

CASES = [
    (
        'Muster AG\nBahnhofstrasse 12\n9450 Altstätten',
        ('Bahnhofstrasse 12', '9450', 'Altstätten'),
    ),
    (
        'Muster AG\nBahnhofstr. 12\n9450 Altstätten',
        ('Bahnhofstr. 12', '9450', 'Altstätten'),
    ),
    (
        'Muster AG, Industriestrasse 12-14, 9435 Heerbrugg',
        ('Industriestrasse 12-14', '9435', 'Heerbrugg'),
    ),
    (
        'Muster AG\nIndustriestrasse 12/14\n9435 Heerbrugg',
        ('Industriestrasse 12/14', '9435', 'Heerbrugg'),
    ),
    (
        'Muster AG\nIndustriestrasse 12 + 14\n9435 Heerbrugg',
        ('Industriestrasse 12 + 14', '9435', 'Heerbrugg'),
    ),
    (
        'Muster AG\nDorf 5a\nPostfach 12\n9056 Gais',
        ('Dorf 5a', '9056', 'Gais'),
    ),
    (
        'Muster AG\nMusterweg 3\nPostfach\nCH-9000 St. Gallen',
        ('Musterweg 3', '9000', 'St. Gallen'),
    ),
    (
        'Muster AG\nMusterweg 3\nPostfach 256\nCH - 9000 St. Gallen',
        ('Musterweg 3', '9000', 'St. Gallen'),
    ),
    (
        'Muster AG | Musterweg 3 | 9000 St. Gallen | Tel. 071 222 33 44',
        ('Musterweg 3', '9000', 'St. Gallen'),
    ),
    (
        'Muster AG · Musterweg 3 · 9000 St. Gallen · 071 222 33 44',
        ('Musterweg 3', '9000', 'St. Gallen'),
    ),
    (
        'Muster AG - Musterweg 3 - 9000 St. Gallen',
        ('Musterweg 3', '9000', 'St. Gallen'),
    ),
    (
        'Muster AG Musterweg 3 9000 St. Gallen',
        ('Musterweg 3', '9000', 'St. Gallen'),
    ),
    (
        'Gegründet 1998 Mitarbeitende: 200\nMuster AG\nMusterweg 3\n9000 St. Gallen',
        ('Musterweg 3', '9000', 'St. Gallen'),
    ),
    (
        'Seit 1985 Ihr Partner\nMuster AG\nMusterweg 3\n9000 St. Gallen',
        ('Musterweg 3', '9000', 'St. Gallen'),
    ),
    (
        'Ab Januar 2027 suchen wir dich\nMuster AG\nMusterweg 3\n9000 St. Gallen',
        ('Musterweg 3', '9000', 'St. Gallen'),
    ),
    (
        'Wir sind 2500 Mitarbeitende\nMuster AG\nMusterweg 3\n9000 St. Gallen',
        ('Musterweg 3', '9000', 'St. Gallen'),
    ),
    (
        'CHF 5000 Lohn\nMuster AG\nMusterweg 3\n9000 St. Gallen',
        ('Musterweg 3', '9000', 'St. Gallen'),
    ),
    (
        'Muster SA\nRue de Lausanne 12\n1700 Fribourg',
        ('Rue de Lausanne 12', '1700', 'Fribourg'),
    ),
    (
        'Muster SA\n12, rue de Lausanne\n1700 Fribourg',
        ('rue de Lausanne 12', '1700', 'Fribourg'),
    ),
    (
        'Muster SA\nVia Cantonale 8\n6900 Lugano',
        ('Via Cantonale 8', '6900', 'Lugano'),
    ),
    (
        'Muster AG\nIm Lindengut 7\n9445 Rebstein',
        ('Im Lindengut 7', '9445', 'Rebstein'),
    ),
    (
        'Muster AG\nUnterdorf 7\n9443 Widnau',
        ('Unterdorf 7', '9443', 'Widnau'),
    ),
    (
        'Muster AG\nAuerstrasse 12, 2. Stock\n9442 Berneck',
        ('Auerstrasse 12', '9442', 'Berneck'),
    ),
    (
        'Muster AG\nHeinrich-Wild-Strasse 201\n9435 Heerbrugg',
        ('Heinrich-Wild-Strasse 201', '9435', 'Heerbrugg'),
    ),
    (
        'Muster AG\nZürcher Strasse 204b\n9014 St.Gallen',
        ('Zürcher Strasse 204b', '9014', 'St.Gallen'),
    ),
    (
        'Muster AG\nMusterweg 3\n9404 Rorschacherberg SG',
        ('Musterweg 3', '9404', 'Rorschacherberg SG'),
    ),
    (
        'Muster AG\nMusterweg 3\n9500 Wil SG',
        ('Musterweg 3', '9500', 'Wil SG'),
    ),
    (
        'Muster AG\nMusterweg 3\n9470 Buchs SG 1',
        ('Musterweg 3', '9470', 'Buchs SG'),
    ),
    (
        'Muster AG\nMusterweg 3\n9001 St. Gallen Schweiz',
        ('Musterweg 3', '9001', 'St. Gallen'),
    ),
    (
        'Muster AG\nMusterweg 3\n9495 Triesen',
        ('Musterweg 3', '9495', 'Triesen'),
    ),
    (
        'Muster AG\nMusterweg 3\nFL-9490 Vaduz',
        ('Musterweg 3', '9490', 'Vaduz'),
    ),
    (
        'Muster AG\nMusterweg 3\n8645 Jona Telefon +41 55 222 33 44',
        ('Musterweg 3', '8645', 'Jona'),
    ),
    (
        'Muster AG\nMusterweg 3\n9410 Heiden info@muster.ch',
        ('Musterweg 3', '9410', 'Heiden'),
    ),
    (
        'Muster AG\nMusterweg 3\n9630 Wattwil +41 71 222 33 44',
        ('Musterweg 3', '9630', 'Wattwil'),
    ),
    (
        'Muster AG\nMusterweg 3\n9327 Tübach Wir freuen uns auf dich',
        ('Musterweg 3', '9327', 'Tübach'),
    ),
    (
        'Die Stelle ist in 9450 Altstätten, Bahnhofstrasse 12.',
        ('Bahnhofstrasse 12', '9450', 'Altstätten'),
    ),
    (
        'Arbeitsort: 9450 Altstätten\nBahnhofstrasse 12',
        ('Bahnhofstrasse 12', '9450', 'Altstätten'),
    ),
    (
        'Muster AG\nMusterweg 3\nCH‑9000 St. Gallen',
        ('Musterweg 3', '9000', 'St. Gallen'),
    ),
    (
        'Muster AG\nMusterweg 3\n6010 Kriens bei Luzern',
        ('Musterweg 3', '6010', 'Kriens bei Luzern'),
    ),
    (
        'Muster AG\nMusterweg 3\n3422 Rüdtligen-Alchenflüh',
        ('Musterweg 3', '3422', 'Rüdtligen-Alchenflüh'),
    ),
    (
        'Muster AG\nMusterweg 3\n1204 Genève',
        ('Musterweg 3', '1204', 'Genève'),
    ),
    (
        'Muster AG\nMusterweg 3\n8570 Weinfelden\nMuster GmbH\nAndereweg 9\n8500 Frauenfeld',
        ('Musterweg 3', '8570', 'Weinfelden'),
    ),
    (
        'Wir suchen per 1. Januar 2027 Verstärkung',
        ('', '', ''),
    ),
    (
        'Umsatz 2025 Millionen, Team 45, 3000 Kunden vertrauen uns',
        ('', '', ''),
    ),
    (
        'Jahrgang 1990 Bis 2005 willkommen',
        ('', '', ''),
    ),
    (
        'Pensum 80 - 100 %, Lohn CHF 6500 Brutto',
        ('', '', ''),
    ),
    (
        'ISO 9001 Zertifiziert, ISO 14001',
        ('', '', ''),
    ),
    (
        'Bitte senden Sie Ihre Bewerbung an Frau Petra Meier, Muster AG, Feldstrasse 8, 9434 Au SG. Wir freuen uns.',
        ('Feldstrasse 8', '9434', 'Au SG'),
    ),
    (
        'Kontakt: Muster Personal AG, Vadianstrasse 25a, CH-9001 St. Gallen, T +41 71 111 22 33',
        ('Vadianstrasse 25a', '9001', 'St. Gallen'),
    ),
    (
        '<p>Muster AG<br>Alte Landstrasse 106<br>9445 Rebstein</p>',
        ('Alte Landstrasse 106', '9445', 'Rebstein'),
    ),
    (
        '<div><span>Muster AG</span> <span>Alte Landstrasse 106</span> <span>9445 Rebstein</span></div>',
        ('Alte Landstrasse 106', '9445', 'Rebstein'),
    ),
    (
        'Muster AG St. Galler-Strasse 99 9320 Arbon',
        ('St. Galler-Strasse 99', '9320', 'Arbon'),
    ),
    (
        'Muster AG\nSt. Leonhard-Strasse 20\nPostfach\n9001 St. Gallen',
        ('St. Leonhard-Strasse 20', '9001', 'St. Gallen'),
    ),
    (
        'Muster AG\nRüti 14\n9464 Rüthi SG',
        ('Rüti 14', '9464', 'Rüthi SG'),
    ),
    (
        'Muster AG\nPostfach 145\n9430 St. Margrethen',
        ('', '9430', 'St. Margrethen'),
    ),
    (
        'Muster AG, Werk 2, Rheinstrasse 4, 9430 St. Margrethen',
        ('Rheinstrasse 4', '9430', 'St. Margrethen'),
    ),
    (
        'Kundendienst Muster\nHalle 5\n9430 St. Margrethen',
        ('', '9430', 'St. Margrethen'),
    ),
    (
        'Bad Ragaz: Muster Klinik, Valenserstrasse 6, 7310 Bad Ragaz',
        ('Valenserstrasse 6', '7310', 'Bad Ragaz'),
    ),
    (
        'Muster AG\nObere Bahnhofstrasse 44\n8640 Rapperswil-Jona',
        ('Obere Bahnhofstrasse 44', '8640', 'Rapperswil-Jona'),
    ),
    (
        'Muster SA\nChemin du Vernay 14A\n1196 Gland',
        ('Chemin du Vernay 14A', '1196', 'Gland'),
    ),
    (
        'Muster SA\nAvenue de la Gare 5, 2300 La Chaux-de-Fonds',
        ('Avenue de la Gare 5', '2300', 'La Chaux-de-Fonds'),
    ),
    (
        'Muster AG\nWeiernweg 1\n8260 Stein am Rhein',
        ('Weiernweg 1', '8260', 'Stein am Rhein'),
    ),
    (
        'Muster AG\nWeiernweg 1\n9532 Rickenbach b. Wil',
        ('Weiernweg 1', '9532', 'Rickenbach b. Wil'),
    ),
    (
        'Muster AG\nAu\n9434 Au',
        ('', '9434', 'Au'),
    ),
    (
        'Muster AG\nBüriswilen 5\n9413 Oberegg AI',
        ('Büriswilen 5', '9413', 'Oberegg AI'),
    ),
    (
        'Hauptsitz Muster AG Langgasse 11 9008 St. Gallen Telefon 071 222 22 22 info@muster.ch',
        ('Langgasse 11', '9008', 'St. Gallen'),
    ),
    (
        '© 2026 Muster AG | Impressum | Langgasse 11 | 9008 St. Gallen',
        ('Langgasse 11', '9008', 'St. Gallen'),
    ),
    (
        'Standort Wil\nToggenburgerstrasse 132\n9500 Wil',
        ('Toggenburgerstrasse 132', '9500', 'Wil'),
    ),
    (
        'Muster AG\nPoststr.7\n9443 Widnau',
        ('Poststr.7', '9443', 'Widnau'),
    ),
    (
        'Muster AG\nIndustrie Nord 3\n9430 St. Margrethen',
        ('Industrie Nord 3', '9430', 'St. Margrethen'),
    ),
    (
        'Muster AG\nHauptstrasse 5\n6850 Dornbirn',
        ('Hauptstrasse 5', '6850', 'Dornbirn'),
    ),
    (
        'Muster GmbH\nHauptstrasse 5\n88131 Lindau',
        ('', '', ''),
    ),
    (
        'Arbeitsort 9443 Widnau\n\nDein Profil\nErfahrung 5',
        ('', '9443', 'Widnau'),
    ),
    (
        'Hier arbeitest du: 9443 Widnau. Kontakt: Max Muster',
        ('', '9443', 'Widnau'),
    ),
    (
        'Muster AG\nBahnhofplatz 1a/b\n9000 St. Gallen',
        ('Bahnhofplatz 1a/b', '9000', 'St. Gallen'),
    ),
    (
        'Bürozeiten: 0800 1200 Uhr\nMuster AG\nBogenstrasse 9\n9000 St. Gallen',
        ('Bogenstrasse 9', '9000', 'St. Gallen'),
    ),
    (
        'Muster AG\nBogenstrasse 9\n9000 St. GALLEN',
        ('Bogenstrasse 9', '9000', 'St. GALLEN'),
    ),
    (
        'MUSTER AG\nBOGENSTRASSE 9\n9000 ST. GALLEN',
        ('BOGENSTRASSE 9', '9000', 'ST. GALLEN'),
    ),
    (
        'Muster AG\nBogenstrasse 9\n9000 St.Gallen, Schweiz',
        ('Bogenstrasse 9', '9000', 'St.Gallen'),
    ),
    (
        'Über 1500 Fachleute an der Seestrasse 5',
        ('', '', ''),
    ),
    (
        'Wir haben 2000 Produkte. Muster AG, Seestrasse 5, 8640 Rapperswil',
        ('Seestrasse 5', '8640', 'Rapperswil'),
    ),
    (
        'Du arbeitest von 0700 bis 1600 Uhr. Einsatzort Seestrasse 5 in 8640 Rapperswil.',
        ('Seestrasse 5', '8640', 'Rapperswil'),
    ),
    (
        'Muster AG in 9443 Widnau sucht dich',
        ('', '9443', 'Widnau'),
    ),
]


@pytest.mark.parametrize(("text", "wanted"), CASES)
def test_contact_and_page_read_the_same_address(text, wanted) -> None:
    assert contact_address_from_text(text) == wanted
    assert Pipeline._address_from_text(text) == wanted


def test_page_picks_the_site_in_the_wanted_town() -> None:
    page = (
        "<p>Muster AG<br>Seeweg 4<br>9435 Heerbrugg</p>"
        "<p>Muster AG<br>Zürcher Strasse 9<br>9014 St. Gallen</p>"
    )
    assert Pipeline._address_from_text(page, "Sankt Gallen") == (
        "Zürcher Strasse 9",
        "9014",
        "St. Gallen",
    )
    assert Pipeline._address_from_text(page, "Au") == ("", "", "")


def test_schema_org_goes_first_and_scripts_are_no_text() -> None:
    page = (
        '<script>var x = "Falschweg 1, 9000 St. Gallen";</script>'
        '<script type="application/ld+json">{"@graph": [{"address": {'
        '"streetAddress": "Seestr. 5", "postalCode": "CH-8640",'
        '"addressLocality": "Rapperswil"}}]}</script><p>Willkommen</p>'
    )
    assert page_addresses(page) == [("Seestr. 5", "8640", "Rapperswil")]


@pytest.mark.parametrize(
    ("left", "right", "same"),
    [
        ("Bahnhofstr. 12", "Bahnhofstrasse 12", True),
        ("Zürcherstr. 5", "Zürcher Strasse 5", True),
        ("Neugasse 12 a", "Neugasse 12a", True),
        ("Bahnhofstraße 1", "Bahnhofstrasse 1", True),
        ("Bahnhofstrasse 1", "Bahnhofstrasse 11", False),
        ("Bahnhofstrasse 1", "Bahnhofstrasse 1a", False),
        ("Seeweg 1", "Rheinweg 1", False),
    ],
)
def test_street_comparison(left, right, same) -> None:
    assert same_street(left, right) is same


def test_place_comparison_uses_whole_words() -> None:
    assert place_fits("Jona", "Rapperswil-Jona")
    assert place_fits("Wil", "Wil SG")
    assert not place_fits("Wil", "Wilen")
    assert not place_fits("Au", "Auenstein")


def test_official_spelling_and_confirmation() -> None:
    assert official_street("Bahnhofstr. 12-14") == "Bahnhofstrasse 12"
    label = "Bahnhofstrasse 12 9000 St. Gallen"
    assert addresses._label_confirms(label, "Bahnhofstr. 12", "9000", "St. Gallen")
    assert not addresses._label_confirms(label, "Bahnhofstrasse 1", "9000", "St. Gallen")


def test_portal_and_website_are_never_mixed() -> None:
    found = ("Zürcher Strasse 9", "9014", "St. Gallen")
    assert Pipeline._with_found_address("", "9014", found) == found
    # Andere PLZ oder andere Strasse: Die Portalangabe bleibt allein stehen.
    assert Pipeline._with_found_address("", "9000", found) == ("", "9000", "")
    assert Pipeline._with_found_address("Seeweg 1", "", found) == ("Seeweg 1", "", "")


def test_large_pages_stay_fast() -> None:
    page = "<p>Seit 1985 ein Text Mit Vielen Wörtern und 2000 Zahlen im Weg</p>" * 6000
    start = time.perf_counter()
    page_addresses(page + "a" * 100_000 + " " + "Wort " * 20_000)
    assert time.perf_counter() - start < 10
