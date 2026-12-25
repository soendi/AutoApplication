# AutoApplication 1.2.75

Stellen von ostjob.ch und JobScout24 suchen, Bewerbungen als Entwurf in Outlook oder Gmail
vorbereiten und Antworten bis zur Zusage verfolgen – als Windows-Programm mit
stillen Updates.

## Was AutoApplication macht

1. **Stellen holen.** Jeden Tag (oder auf Klick) lädt AutoApplication die
   neuesten Anzeigen von ostjob.ch (und auf Wunsch von JobScout24, das
   dieselben Inserate wie jobs.ch zeigt) und filtert sie nach Suchbegriffen,
   Ort und Umkreis, Pensum, Arbeitsweg, Kanton, Alter der Anzeige und
   Ausschluss-Stichworten. Bereits bekannte Stellen bleiben einmalig in der
   Ablage und werden nicht doppelt bearbeitet. Beide Quellen sind
   standardmässig **aus** und werden unter **Einstellungen → Jobbörsen**
   eingeschaltet.
2. **Anzeige auslesen.** Die KI liest Titel, Beschreibung und Bewerbungsadresse
   aus der Anzeige. Zusätze ohne Bezug zur Stelle – Gendermarken wie `(m/w/d)`
   oder `(gn*)`, Inserats-, Referenz- und Job-IDs – fallen weg. In der
   Stellenübersicht bleibt der Titel aus der Anzeige unverändert; für Mail
   und Anschreiben wird die Berufsbezeichnung in die gewählte Anredeform
   gesetzt. Anschliessend werden
   Stichworte bestimmt (per KI oder lokal aus den Portalangaben und dem
   Stichwortverzeichnis der Vorlagen). Interessen und Fähigkeiten aus dem Profil
   fliessen in die Auswertung ein.
3. **Vorlage wählen.** Eine Stelle gilt als passend, wenn ein Stichwort der
   Vorlage im Titel steht oder deutlich mehr Stichworte in der Anzeige
   vorkommen.    Beispiel: „Spedition“ und „Disposition“ ergeben die
   Speditionsvorlage; „Sachbearbeitung“ und „Kundendienst“ die Vorlage
   „Administration und Sachbearbeitung“. Reicht die Passung nicht, greift die
   **Allgemeine Vorlage**; so entsteht für jede Stelle ein Anschreiben. Jede
   Stelle ist danach entweder **passend** oder **nicht passend** – je nach
   Trefferquote. Passende Stellen werden nur vorgemerkt.
4. **Entwurf auf Klick.** Erst wenn du eine Stelle in der Liste auswählst und
   **„E-Mail vorbereiten“** wählst, schreibt die KI eine kurze Mail und ein
   Anschreiben. Die Mail bleibt kurz und knackig: sie nennt, auf welcher
   Plattform du die Ausschreibung gefunden hast und dass dich das Angebot
   angesprochen hat, dass die Anforderungen deine Fähigkeiten treffen (nur wenn
   sie es tun) und was im Anhang liegt – Anschreiben, Lebenslauf und Zeugnisse,
   soweit sie beiliegen. Das Anschreiben steht im PDF-Anhang. Ist der Empfänger
   als **Jobvermittler** eingetragen, schreibt die KI weder Mail noch
   Anschreiben: beide bleiben die Vorlage (die Mail als kurze Fassung mit
   Fundort, Anforderungen und Grussformel), weil dort keine Firmenwebsite
   gelesen wird. Vor dem Entwurf erscheint
   ein breites Fenster mit zwei Hälften: links Empfänger, Betreff und Mailtext,
   rechts die Anschrift im Brief, die Anrede und der ganze Brief nach der
   Briefvorlage. Beide Texte lassen sich ändern; der Knopf
   **„Rechtschreibprüfung“** prüft sie per KI auf Rechtschreibung und
   Zeichensetzung, ohne den Inhalt zu verändern; **„Umformulieren“** schreibt
   nur den markierten Abschnitt neu und setzt ihn an derselben Stelle wieder
   ein, mit demselben Sinn. Das PDF sieht aus wie ein
   normaler Brief: Absenderadresse oben links in Textgrösse und schwarz, die
   Empfängeradresse links auf der Höhe des Fenstercouverts (rund 4,6 cm unter
   dem oberen Rand), Datum rechts, fetter Betreff, Grussformel mit Namen – ohne
   Linien und ohne Fusszeile. Dazu kommen die Unterlagen aus dem
   Unterlagenordner (Lebenslauf, Zeugnisse, Diplome). Die Adresse steht schon im
   Feld „An“ des Entwurfs; die Anrede lautet „Sehr geehrter Herr …“ oder
   „Sehr geehrte Frau …“, wenn die Anzeige eine Ansprechperson mit Herr/Frau
   nennt. Fehlt sie im Kontaktfeld, sucht das Programm sie zuerst im
   Anzeigetext und im Text der verlinkten Anzeigenseite (viele Portale betten
   die Anzeige dort ein); Adressen des Portals selbst und technische Kennungen
   bleiben dabei aussen vor. Steht der Kontakt in der Anzeige nur als Bild,
   liest ihn die Texterkennung – aus allen Bildern der Anzeige, nicht nur den
   ersten; Logos, Icons und SVG-Dateien werden an Adresse und Bildbeschreibung
   erkannt und übersprungen. Fehlt danach immer noch etwas, fragt vor dem
   Entwurf ein Fenster nach E-Mail-Adresse und Ansprechperson. Der Entwurf
   landet in Outlook oder Gmail und wird von Hand gesendet. Gibt es für dieselbe
   Stelle – gleiche Firma und gleicher Titel – schon eine Bewerbung, etwa weil
   die Anzeige zusätzlich auf der Firmenseite steht, fragt das Programm vorher
   nach. Fehlt der Entwurf im Mailkonto, bleibt die Bewerbung unter
   **Bewerbungen** bestehen und lässt sich mit **Entwurf erneut anlegen**
   nachholen, ohne eine zweite Bewerbung zu erzeugen.
5. **Versand erkennen.** Nur eine Mail im Ordner „Gesendet“ (die letzten 100)
   gilt als verschickt; dann stehen Versanddatum und Uhrzeit in der
   Bewerbungstabelle. Ein verschwundener Entwurf allein genügt nicht.
6. **Antworten auswerten.** Jede Bewerbung trägt eine einmalige Kennung
   (z. B. `AA-7K4P-Q9XM-3TRZ`), die im HTML-Teil der Mail unsichtbar mitreist
   (weisser Text in Schriftgrösse 0, dazu HTML-Kommentar und Mailkopf
   `X-AutoApplication-Ref`). Das Postfach wird auf Antworten der Firma geprüft –
   zuerst über diese Kennung, dann über die Unterhaltung, die Absenderdomain,
   den Firmennamen oder den Stellentitel. Die KI liest die ganze Antwort und
   unterscheidet **Zusage (Stelle)** – Vertrag oder feste Einstellung – von
   **Einladung (Gespräch)** – Vorstellungsgespräch, Kennenlernen, Terminwunsch.
   Eine Absage archiviert die Bewerbung, Zusage und Einladung erscheinen als
   Hinweis.

   Im Tab **Bewerbungen** stehen drei Tabellen: **Entwurf/Gesendet/Nachgefragt**,
   **Antworten** (Antwort, Einladung, Zusage) und **Absagen und Archiv**. Jede
   Tabelle hat eigene Häkchen für ihre Status; ohne Häkchen ist die Gruppe
   ausgeblendet. Zeilenfarbe: Entwurf weiss (im dunklen
   Farbschema dunkelgrau), Gesendet grün, Nachgefragt orange,
   Antwort orange, Einladung und Zusage grün, Absage rot, Archiviert grau.
   Doppelklick zeigt je Tabelle die eigene Mail, alle Antworten der Firma in
   einem Fenster oder die Absage. Ein Umschlag in der ersten Spalte markiert
   neue, noch nicht gelesene Antworten: geschlossen und orange pulsierend;
   nach dem Öffnen offen und grau. Bei schmalem Fenster oder grösserer Schrift
   brechen die Häkchenzeilen um, statt rechts abgeschnitten zu werden.
   Der Knopf „E-Mail-Eingang jetzt prüfen“ stösst den Abgleich sofort an, und
   unter „Anschreiben anzeigen“ steht die Kennung der Bewerbung zum Nachschauen;
   im Protokoll steht bei jeder Antwort, wodurch sie zugeordnet wurde.
   Ein Rechtsklick auf eine Zeile bietet **Bewerbung löschen**: Der Eintrag
   verschwindet samt seinen Antworten aus den Bewerbungen, und die Stelle steht
   wieder in der Stellenliste – unter **Passend** oder **Nicht passend**, je
   nach Trefferquote. So lässt sie sich erneut bewerben.
7. **Nachfassen.** Ohne Antwort nach 14 Tagen zeigt die Übersicht die
   Bewerbung als fällig; die Kachel **Nachfragen fällig** nennt die Zahl und
   öffnet die gefilterte Liste in **Bewerbungen**. Auf Klick entsteht die
   Nachfrage nach Vorlage – einmal je Bewerbung. Vor dem Entwurf erscheint dasselbe Prüffenster wie bei der
   Bewerbung: Empfänger, Anrede, Betreff und Text sind änderbar, der Knopf
   „Rechtschreibprüfung“ prüft den Text auf Wunsch, und erst mit „Entwurf
   erstellen“ entsteht die Mail im Mailkonto. Die Kennung der Bewerbung steht auch in der
   Nachfrage: Erst wenn die Nachfrage im Ordner „Gesendet“ liegt, vermerkt die
   Fünf-Minuten-Prüfung sie als verschickt; im Tab **Bewerbungen** stehen dann
   Versanddatum und Uhrzeit in der Spalte „Fällig“.

Unter den Kacheln nennt die Übersicht das Ergebnis des letzten Laufs
(gefunden, neu, passend, nicht passend, Fehler) mit Datum und Uhrzeit. Die
Kachel **Neue Stellen** zählt alle offenen Anzeigen, die am heutigen Tag neu
dazugekommen sind – über mehrere Läufe hinweg. Am ersten Lauf eines neuen
Tages beginnt sie wieder bei 0. Bei schmalem Fenster
stehen die acht Kacheln in zwei Reihen (bei 1024 und 1280 px je vier); erst
bei viel Platz stehen alle in einer Reihe. Keine Kachel wird dabei schmaler
als ihre Beschriftung.

## Stellenliste

Der Tab **Stellen** zeigt je Anzeige: ein **F** für ein Bewerbungsformular,
**G** für eine Gehaltsfrage, Datum, Titel, Pensum, Firma, Adresse, PLZ, Ort,
Kanton, Weg, Lohn, Ansprechperson, E-Mail, Adresse Kontakt, PLZ Kontakt,
Ort Kontakt, Interessen, Fähigkeiten, Treffer, Reife, Register, Briefvorlage
und Quelle. Die Spalten der Arbeitsstelle sind fein hellgelb hinterlegt, die
Kontaktspalten fein hellblau. Die Spalten
**Interessen** und **Fähigkeiten** zeigen, wie viele Stichworte aus der
jeweiligen Profil-Liste in der Anzeige vorkommen; der Mauszeiger über der
Zahl nennt die passenden Wörter. Die Spalte **Treffer** zeigt eine einzige Quote in Prozent.
Pflichtanforderungen der Anzeige – Ausbildung, Erfahrung, Sprachen, Ausweise –
zählen 50 %, Ihre Fähigkeiten 30 %, Ihre Interessen 20 %. Eine erfüllte
Anforderung zählt voll, eine unklare halb, eine fehlende nicht; fehlt eine der
drei Grundlagen, verteilt sich ihr Anteil auf die übrigen. So ergibt alles
zusammen eine Zahl: je höher, desto eher passt die Stelle. Der Mauszeiger
darüber nennt zusätzlich «Pflichtanforderungen: x von y erfüllt» samt den
unklaren, «Interessen: x von y (Stichworte)» und «Fähigkeiten: x von y
(Stichworte)». 100 % heisst, dass alle erkannten Anforderungen erfüllt sind und
jedes hinterlegte Stichwort vorkommt; 0 %, dass keine Anforderung erfüllt und
kein Stichwort gefunden wird. Nennt die Anzeige keine erkennbare Anforderung,
bleibt es bei der Quote aus Stichworten und geforderten Sprachen; ohne jede
Grundlage steht dort «–». Jedes passende Stichwort zählt einzeln, auch wenn
mehrere zur selben Wortgruppe gehören; bei Sprachen entscheidet das
eingetragene Niveau über das Gewicht.
Dabei zählen auch verwandte Begriffe und Wortstämme – «Verkäufer» trifft
«Verkauf», «Lieferung» trifft «Lieferant», «Lager» trifft
«Kommissionierung», «IT» trifft «Helpdesk», «Büro» trifft «Sachbearbeitung». So genügen wenige Stichworte, statt jede Schreibweise
einzeln aufzuzählen. Der höchste Prozentwert der Liste steht grün, der
tiefste rot, dazwischen verläuft die Farbe über Gelb. Die Spalte
**Briefvorlage** nennt die Vorlage, mit der das Anschreiben entstehen wird –
zum Beispiel «Spedition und Logistik» oder «Allgemeine Bewerbung»; der
Mauszeiger darüber nennt die Stichworte, die für diese Vorlage sprachen. **Passend** heisst: Pflichtanforderungen, Fähigkeiten und Interessen
ergeben zusammen eine Trefferquote ab dem Wert aus **Einstellungen →
Bewerbungen → Mindestens Trefferquote** (Standard 50 %). Die Briefvorlage ist
davon unabhängig; sie bestimmt nur den Text des Anschreibens. Erreicht eine
Stelle die Quote nicht, steht dort **Nicht passend**; eine eigene Einteilung
«Allgemein» gibt es nicht mehr. Ändern Sie Profil, Häkchen oder Schwelle,
werden die gespeicherten Zeilen beim nächsten Start einmal neu bewertet. Ohne
Stichworte im Profil entscheidet die Quote allein aus den Pflichtanforderungen;
nennt die Anzeige auch keine, gilt die Vorlagenpassung. Der Punkt **Neu** zeigt nur die offenen Anzeigen,
die heute dazugekommen sind – also alles, was die Läufe des heutigen Tages
neu gefunden haben, egal ob passend oder nicht passend eingeteilt; die Kachel
**Neue Stellen** zählt dieselbe Zahl. Wird eine dieser Stellen beworben,
ignoriert oder archiviert, verlässt sie auch diese Zahl. Ältere Zeilen
bleiben unter **Alle** sichtbar. Die Punkte **Passend** und **Nicht passend**
teilen die Liste nach der Trefferquote und nennen die Schwelle aus den
Einstellungen: bei 15 % heisst der eine **Passend (15%+)**, der andere
**Nicht passend (-14%)**. **Passend** zeigt alle Anzeigen ab der Schwelle –
auch solche, deren gespeicherter Status «Nicht passend» ist –,
**Nicht passend** alles darunter, von 0 % bis 14 %. Zusammen mit den
beworbenen und zugesagten Stellen ergeben die beiden Punkte die Zahl unter
**Alle**; nur Anzeigen ganz ohne Trefferquote stehen allein dort. Eine Stelle,
für die eine Bewerbung vorbereitet wurde, steht nur
noch unter **Beworben** (später **Zusage**) und **Alle** – unter **Neu**,
**Passend** und **Nicht passend** erscheint sie nicht mehr, damit sie sich
nicht ein zweites Mal bearbeiten lässt. Das **F** steht
auch dann, wenn das
Formular nicht auf der Anzeige selbst liegt, sondern auf einer eingebetteten
Seite des Arbeitgebers oder hinter «Jetzt bewerben». Ein Knopf, der ins Web
führt, zählt selbst schon als Bewerbungsformular: die Felder des
Bewerbungssystems stehen oft erst im Browser und nicht im HTML. Geprüft werden
die Anzeige und bis zu zwei Folgeseiten (höchstens vier Seiten je Stelle); auf
den Folgeseiten gilt auch ein «Apply»-Knopf ohne Link als Bewerbungsweg. Nur
eine Bewerbung per E-Mail gilt nicht als Formular – verlangt die Seite hinter
dem Knopf ausdrücklich eine Bewerbung per E-Mail, bleibt das **F** deshalb weg. Die Suchzeile darüber
findet auch Adresse und Postleitzahl. Die Spalte **F** lässt sich im
Tabellenkopf filtern, wenn nur Stellen ohne Formular bleiben sollen. Steht in
der Spalte **G** ein «G», fragt die Anzeige nach dem Gehalt oder der
Gehaltsvorstellung. Die KI prüft das beim Abruf des Inserats; ohne KI oder
bei einem Fehler entscheidet die Wortprüfung im Anzeigentext. Der Mauszeiger
über dem G nennt den Satz aus der Anzeige. Die Checkbox
**ohne Jobvermittler** blendet alle Firmen aus der Liste **Einstellungen →
Jobbörsen → Jobvermittler** aus; der Knopf **Als Jobvermittler eintragen** nimmt
die Firmen der markierten Zeilen in diese Liste auf. Mit Ctrl-Klick markieren
Sie mehrere Zeilen; alle gelten dann für «Ignorieren» und «Als Jobvermittler
eintragen». Für
Einträge dieser Liste wird keine Firmenwebsite gelesen – der Brief bleibt die
Vorlage (siehe unten).
Ein **Rechtsklick** auf eine Zeile bietet **Daten neu aus dem Internet holen**:
AutoApplication ruft die Anzeige noch einmal bei ihrer Quelle ab und ersetzt Titel,
Firma, Ort, Adresse, Pensum, Datum, Beschreibung und Kontakt durch die neuen
Angaben. Name und E-Mail sucht es dafür auch auf der Stellenseite, in der
eingebetteten Seite und in der PDF-Beilage. Stehen dort mehrere verschiedene
Angaben, bleibt der gespeicherte Kontakt stehen und ein Fenster lässt dich
eine davon auswählen. Einen Namen ohne «Herr» oder «Frau» erkennt es an einem
bekannten Vornamen mit dem Nachnamen direkt daneben («Daniel Grob» wird zu
«Herr Grob»); der Kontaktblock des Portals selbst zählt nicht. Was die Antwort nicht enthält, bleibt stehen; der
Arbeitsweg wird nur neu berechnet, wenn die Koordinaten mitkommen. «Beworben», «Zusage» und
«Ignoriert» bleiben erhalten, sonst wird die Passung neu bestimmt; das
Bewerbungsformular wird beim nächsten Lauf erneut geprüft.
**Jetzt Stellen neu suchen** holt die Anzeigen von ostjob.ch und JobScout24; ein
**Doppelklick** auf diesen Knopf prüft zusätzlich **alle** gespeicherten
Stellen ohne Begrenzung – Kontaktdaten, Bewerbungsformular und abgelaufene
Anzeigen, auch bereits geprüfte. Das Bewerbungsformular prüft schon der
einfache Lauf bei jeder Stelle, die noch kein Ergebnis hat, und zwar ohne
Grenze: nach einem Lauf steht das **F** bei allen. Kontaktdaten und
abgelaufene Anzeigen nimmt er je Lauf 15 Stück. Doppelte Einträge werden übersprungen, und der
Zustand der Checkbox bleibt für den nächsten Start erhalten.
Ein **Rechtsklick** auf **Jetzt Stellen neu suchen** bietet **Alle Stellen suchen
und Adressen prüfen** (wie ein Doppelklick) und **Alle Adressen prüfen**:
AutoApplication prüft für alle gespeicherten Stellen die
Ansprechperson (Anrede oder Vorname ist Pflicht) und die Adresse, gleicht PLZ
und Ort ab, ergänzt fehlende PLZ und Strassen (Telefonbuch), berechnet den
Arbeitsweg für Stellen ohne Weg und setzt Stellen jenseits des eingestellten
Arbeitswegs auf «Ignoriert». Der Lauf startet sofort und läuft im Hintergrund;
in der Statusleiste steht danach, wie viele Stellen geprüft und ergänzt wurden.

Abgelaufene Anzeigen räumen sich auch ohne Suchlauf aus: Kurz nach dem Start
und danach stündlich prüft AutoApplication im Hintergrund die gespeicherten
Anzeigen (jede mindestens einmal pro Tag). Meldet die Inseratseite «Das
gesuchte Inserat ist abgelaufen oder wurde deaktiviert» oder antwortet sie mit
HTTP 404/410, verschwindet die Zeile aus **Stellen**; die Liste wird sofort
nachgeführt. Zu einer Stelle mit vorhandener Bewerbung bleibt der Datensatz
stehen, weil dort Entwurf, Versand und Antworten hängen; in der Stellenliste
erscheint sie trotzdem nicht mehr.

- **Ansprechperson mit Anrede.** Nennt die Anzeige „Herr …“ oder „Frau …“, wird
das übernommen. Steht dort nur ein Name, leitet AutoApplication die Anrede aus
dem Vornamen ab: Die mitgelieferten Namenslisten des Bundesamts für Statistik
(BFS) ordnen Vornamen und Nachnamen und kennen die Verteilung nach Geschlecht.
Eindeutige Vornamen ergeben „Sehr geehrter Herr Müller“ oder „Sehr geehrte
Frau Meier“ – auch ohne eingerichtete KI. Bei gemischt gebrauchten Namen wie
Andrea oder Simone bleibt die Anrede allgemein, statt zu raten. Die Daten
stammen aus «Vornamen der Bevölkerung nach Geschlecht» und «Nachnamen der
ständigen Wohnbevölkerung» (Schweiz 2025, OPEN-BY, Quellenangabe Pflicht);
neu erzeugen mit `python packaging/make_names.py`.
Steht der Name nur neben der Bewerbungsadresse (etwa «Steven Müller …
HR@firma.ch») oder in der Adresse selbst (`steven.mueller@…`), findet ihn die
KI-Auslese ebenfalls; das Programm prüft ihn an denselben Listen und setzt
Herr/Frau nur bei eindeutigem Vornamen davor. In der Anrede steht nur der
Nachname: Aus «Herr Boris Pilchowski» wird «Sehr geehrter Herr Pilchowski».

- **Lohnvorstellung aus BFS-Medianen.** Fragt die Anzeige nach dem Gehalt, der
  Gehaltsvorstellung oder dem Lohn, nennt das Anschreiben einen Betrag vor der
  Grussformel: «Meine Lohnvorstellung liegt bei CHF 80'000 (Jahreslohn
  inklusive 13. Monatslohn).» Grundlage sind die Medianlöhne der
  Lohnstrukturerhebung 2024 des Bundesamts für Statistik nach Ausbildungsniveau
  und Geschlecht (Universität, Fachhochschule, eidg. Fachausweis, Maturität,
  Berufsausbildung, ohne Abschluss), nach Berufsgruppe der Stelle sowie nach
  Altersband (unter 20, 20–29, 30–39, 40–49, 50–64, über 64). Nennt das Profil
  kein Geschlecht, gilt der Median aller Beschäftigten (die Spalte «Total» aus
  PX und T17), nicht das Mittel der Frauen- und Männer-Mediane. Beispiel
  Assistenzberufe im Gesundheitswesen: Total 6'203, Mittel 6'470.
  Für dreizehn Berufe zählt die genauere Untergruppe aus Tabelle T17:
  Führungskräfte im kaufmännischen Bereich (Verkaufs-, Marketing-, Personal-
  und Administrationsleiter),
  Führungskräfte in Produktion und spezialisierten Dienstleistungen
  (Produktions-, Fertigungs- und Betriebsleiter, auch Kita-, Hort-, Heim-,
  Wohnheim- und Schulleitung sowie Rektorat),
  technische Fachkräfte (Team-, Schicht-, Gruppen-, Werkstatt-, Montage- und
  Instandhaltungsleiter), Kader im Handel und Gastgewerbe (Filial- und
  Teamleiter im Handel, Hotel- und Gastronomieleitung),
  Gesundheitsberufe (Pflegefachfrau, Pflegefachmann, Pflegedienstleitung),
  Betriebswirte (Gastronomieberater),
  Assistenzberufe im
  Gesundheitswesen (Fachfrau und Fachmann Gesundheit, FaGe),   kaufmännische
  Fachkräfte (Sachbearbeiter, Buchhalter, Kundendienstleiter), soziale und
  juristische Fachkräfte
  (Sozialpädagoge), personenbezogene Dienstleistungen (Kantinenangestellte,
  Barkeeper), Verkaufskräfte (Kioskleiter, Kioskverkäufer),
  Betreuungsberufe (Fachfrau und Fachmann Betreuung, FaBe)
  und Reinigung (Reinigungskraft, Hauswart). Die
  Hauptgruppe allein läge dort zu hoch oder zu tief.
  **Die Berufsliste des SGB als Nachschlagewerk:** Passt kein Stichwort, sucht
  die App den Beruf im Stellentitel in der Berufsliste des SGB. In der
  Beschreibung entscheidet die Liste nicht: Dort steht fast immer irgendein
  Berufsname. Die Liste ordnet rund 7 600
  Berufen eine Berufsgruppe der CH-ISCO-19 zu, jeder mit einem Stammcode
  (`src/autoapplication/data/berufe.csv`, Quelle SGB «Alle Berufe Lohnrechner»,
  Stand 22.05.2023, Grundlage CH-ISCO-19 des BFS, OPEN-BY; neu erzeugen mit
  `python packaging/make_berufe.py --source <xlsx>`). Der längste gefundene
  Name gilt und muss als ganzes Wort dastehen: «ICT Supporter» bekommt die
  Gruppe 3 über «ICT Supporter» (SGB 51101007), den vorher kein Stichwort
  traf. **Ein genauer Titeltreffer verfeinert ein grobes Stichwort:** Nennt
  die Liste eine Untergruppe aus T17 und das Stichwort nur eine Hauptgruppe,
  gilt die Untergruppe («Verkäufer» → 52, «Techniker» → 31). Eine
  Untergruppe, die schon dasteht, bleibt stehen: «Hauswart» bleibt Reinigung
  (91), «Sachbearbeiter» bleibt kaufmännisch (33). **Englische Titelwörter übersetzt vorher eine feste Tabelle:**
  «Mechanical Engineer» wird zu «… Ingenieur», «Network Administrator» zu
  «Netzwerkadministrator». Die Tabelle nennt nur Wörter; einen Beruf rät sie
  nicht, und ein unbekanntes Wort bleibt stehen. **Jede Zuordnung nennt ihren
  Beleg:** «Beleg «ICT Supporter» (SGB
  51101007)» bei einem Namen der Liste, «Beleg Stichwort «reinigung»» bei
  einem Stichwort. Der Beleg steht in der Spalte «Lohn» des Lohnfensters, in
  der Zeile «Grundlage» der Lohnkarten und in der Zeile «Berufsgruppe der
  Stelle». Passt der Titel zu
  keiner Gruppe, zeigt die App keinen Betrag: Ein Median ohne belegte Gruppe
  wäre geschätzt. Die Spalte «Lohn» zeigt dann «–», die Lohnvorstellung nennt
  den Grund statt einer Zahl. Der Median der
  Gesundheitsberufe beträgt CHF 8'000 im Monat; das BFS nennt für das
  Pflegefachpersonal CHF 7'719 (LSE 2024). Die Assistenzberufe im
  Gesundheitswesen stehen bei CHF 6'203; das BFS nennt für das Pflege- und
  Betreuungspersonal Sek. II CHF 5'900. Die Betreuungsberufe stehen bei
  CHF 5'629.
  **Das Alter gibt nur einen Abschlag:** Junge (bis 29) und ältere Bewerbungen
  (über 64) liegen tiefer. Für mittlere Jahrgänge gibt es keinen Zuschlag –
  sonst zählte das Alter doppelt, weil die Mediane schon alle Altersgruppen
  enthalten.
  **Das Lohnfenster sagt, wie breit die Grundlage ist.** Der Median gilt für
  eine ganze Berufsgruppe. Das Fenster nennt sie und die Zahl der Berufe, die
  die Berufsliste in ihr führt («Die Berufsliste führt 404 Berufe in dieser
  Gruppe; einzelne davon liegen tiefer oder höher»). Die Vorschau des
  Entwurfs endet mit demselben Hinweis: «Der Betrag ist der Median der
  Berufsgruppe «…», nicht der Lohn Ihres Berufs.» So liest niemand die Zahl
  als Lohn seines Berufs. Eine eigene Zeile sagt, ob der Lohnsatz im Brief
  steht. Sie prüft den fertigen Brief, nicht nur die Anzeige: «Die Anzeige
  fragt nach dem Lohn. Die Lohnvorstellung steht im Brief.» oder «Die Anzeige
  fragt nicht nach dem Lohn. Darum steht keine Lohnvorstellung im Brief.»
  Steht schon ein Lohn im Brief, sagt die Zeile das ebenfalls. Ohne Frage
  steht der Satz nie im Brief. Ein Haken «Lohnvorstellung im Anschreiben
  erwähnen» schaltet den Satz je Fall ein und aus. Er ist immer bedienbar
  und angehakt, wenn der Satz im Brief steht. Daneben steht der berechnete
  Lohnwert; fehlt ein belegter Median, bleibt das Feld leer. Ist der Haken
  gesetzt und der Lohnwert leer, entsteht kein Entwurf: Die App nennt den
  Grund und bietet an, den Haken zu entfernen. Haken und Zeile folgen dem
  Brieftext: Löschen oder Einfügen von Hand ändert sie mit.
  **Der tiefere von zwei Medianen gilt: Berufsgruppe und Ausbildung.** Eine
  höhere Ausbildung hebt den Betrag nicht über den Median der Berufsgruppe:
  Eine Reinigungskraft kann nicht den Lohn einer Universität fordern, auch
  wenn sie einen Abschluss hat. Eine tiefere Ausbildung senkt ihn: Die
  Berufsgruppe fasst Berufe mit sehr verschiedenen Abschlüssen zusammen, darum
  liegt ihr Median über dem Median der Ausbildung. Ein «Speditionskaufmann»
  mit EFZ bekommt so 90'000 statt 120'000 Franken. Bei Führungskräften zählt
  die Stelle, nicht der Abschluss: Ein Geschäftsführer ohne Abschluss verliert
  nichts. Darum gibt es einen Betrag, nicht
  zwei. Das
  Niveau kommt aus dem Feld **Ausbildung** unter **Persönliches**, das Alter aus
  **Geburtsdatum**. Der Kanton kommt aus der **Adresse der Stelle**: aus dem
  Kantonsfeld des Inserats, sonst aus dessen PLZ. Dann gilt der Median der
  BFS-Grossregion (Zürich, Ostschweiz, Ticino …) statt der ganzen Schweiz. Die
  private Adresse zählt dafür nicht. Ohne Angabe zur Ausbildung zählt die
  Berufsgruppe aus dem Stellentitel, mit dem regionalen Faktor. Der Median mal
  13 ergibt den Jahreslohn; er wird auf die Stufe aus **Gehalt (aufrunden
  auf)** aufgerundet und durch 13 geteilt. Bleibt das Feld leer, wird nicht
  aufgerundet. Mit Aufrundung liegt der Monatslohn leicht über dem Median.
  Macht die Aufrundung mehr als die halbe Stufe aus, nennt das Lohnfenster
  einen Hinweis und eine kleinere Stufe. Die Mediane gelten für
  100 % Pensum: Schreibt die Anzeige ein kleineres Pensum aus, nennt der Satz
  zusätzlich den Monatslohn für dieses Pensum. Beim Speichern prüft das
  Programm das Geburtsdatum: Ein unlesbares Datum, ein Datum in der Zukunft
  oder ein Alter ausserhalb von 14 bis 80 Jahren gibt einen Hinweis und wird
  nicht gespeichert.
- **Lohnfenster mit Datengrundlage.** Ein Rechtsklick auf eine Stelle bietet
  **Gehalt …**: oben der Betrag mit dem eigenen Profil, darunter jeder Schritt
  der Rechnung, das Erhebungsjahr der BFS-Tabellen,
  die Quelle jeder Tabelle (Berufsgruppe, Ausbildung und Region, Altersband,
  Untergruppe),
  das Pensum der Stelle und der Kanton. Eine eigene Zeile nennt den Lohn der
  Stelle ohne Profil (Median der Berufsgruppe, auf die nächste Stufe gerundet)
  und sagt, warum er von den Beträgen oben abweicht: Die Beträge oben und die
  Spalte **Lohn** rechnen mit Ihrem Profil und runden auf. Nennt die Anzeige selbst einen Lohn
  (etwa «CHF 6'500 – 7'500»), zeigt das Fenster ihn zum Vergleich und sagt, ob
  die eigene Vorstellung darunter, darin oder darüber liegt. Der Betrag kommt
  weiter aus dem Median; Zahlen aus dem Inserat zählen nicht mit, weil sie oft
  eine PLZ sind.
- **Spalte «Lohn» und Mindestlohn.** Die Spalte **Lohn** nennt Ihren möglichen
  Jahreslohn jeder Stelle – mit Ihrem Profil (Ausbildung, Alter, Geschlecht)
  und der Stelle (Median ihrer Berufsgruppe aus dem Titel, bei Kadern,
  Leitungspersonen, kaufmännischen Fachkräften und Reinigung die genauere
  Untergruppe; dazu der Faktor der Grossregion) sowie der Aufrundung aus den
  Einstellungen. Es gilt der tiefere von zwei Medianen: Berufsgruppe und
  Ausbildungsniveau. Eine höhere Ausbildung hebt den Betrag nie über die
  Stelle. Ist unter **Gehalt (aufrunden auf)** kein Wert eingetragen, bleibt der
  Betrag ungerundet. Der Titel entscheidet allein; die Beschreibung zählt
  nur, wenn er keinen Beruf nennt, und dann ohne die Sätze mit einer
  Kontaktperson. «Kontakt: Herr Muster, Produktionsleiter» macht so aus einem
  Maschinenführer keinen Produktionsleiter.
  **Lehrstellen, Praktika und Aushilfen bleiben ohne Betrag.** Für solche
  Stellen erhebt das BFS keinen Medianlohn; die Entschädigung von Lernenden
  folgt den Branchenempfehlungen und liegt weit unter jeder Berufsgruppe. Die
  Spalte zeigt darum «–». Auch im Lohnfenster und im Anschreiben steht kein
  Betrag, sondern der Grund. Der Titel entscheidet: Wörter wie «Lernende»,
  «Lehrstelle», «Praktikant», «Schnupperlehre» oder «Aushilfe» genügen.
  Die Auswahl **Lohn: alle** über der Liste blendet
  alle Stellen unter einer Grenze aus (CHF 60'000 bis 120'000); die Wahl bleibt
  für den nächsten Start erhalten. So bleiben nur Stellen, die für dich in
  Frage kommen.
Steht im Datensatz nur ein Nachname ohne «Herr», «Frau» oder Vornamen, gilt
die Ansprechperson als unvollständig: Der nächste Lauf (und **Alle Adressen
vervollständigen** im Rechtsklick-Menü) sucht Anzeige, eingebettete Seite und
PDF-Beilage noch einmal nach Anrede oder Vornamen ab und übernimmt den
gefunden Namen. Erfunden wird nichts – bleibt die Anzeige stumm, bleibt der
Name stehen, wie er ist.
- **E-Mail** ist die Bewerbungsadresse aus der Anzeige.
- **Adresse, PLZ und Ort** kommen zuerst aus den Portalangaben (Strasse,
Hausnummer, Postleitzahl der Firma). Fehlen sie dort, liest AutoApplication
Homepage, Impressum und Kontaktseite der Firma und sucht Strasse, PLZ und Ort
im geholten Text; ist keine Website angegeben, gilt die Domain der
Bewerbungsadresse (ausser bei Portalen und privaten Mailanbietern).
Maschinenlesbare Adressangaben der Website (schema.org) gehen vor. Strasse,
PLZ und Ort stammen immer aus derselben Anschrift; widerspricht sie dem
Portal, gilt nur die Angabe des Portals. «Bahnhofstr. 12» und
«Bahnhofstrasse 12» gelten als dieselbe Adresse. Danach
prüft der Suchlauf die Angaben gegeneinander: Ein Schreibfehler im Ort wird
nach der amtlichen Schreibweise korrigiert («8645 Rapperswi-Jona» wird zu
«8645 Rapperswil-Jona»), eine fehlende PLZ wird zum Ort ergänzt (bei mehreren
PLZ entscheidet das Telefonbuch), und «Haag, St. Gallen, CH» wird zu
«9469 Haag». Fehlt die Strasse, fragt AutoApplication das Telefonbuch
(search.ch); Sonderzeichen fallen beim Suchtext weg («Müller & Söhne AG» wird
zu «Müller Söhne AG»). Erst zuletzt prüft AutoApplication das
Handelsregister (LINDAS). Eine Adresse von dort wird nur übernommen, wenn
Firma und PLZ zum Inserat passen; sonst steht sie nur als Hinweis im
Mauszeiger der Spalte **Register**. Findet sich nichts, bleibt die Zeile leer
(„–“): Die KI ist an der Firmenadresse bewusst nicht beteiligt, damit im
Brief nie eine erfundene Adresse steht. Je Firma wird nur einmal gesucht, und
vorhandene Adressen werden bei späteren Läufen nachgetragen.
- **Arbeitsweg.** Sind Strasse, PLZ und Ort beisammen, berechnet
AutoApplication die **Fahrstrecke mit dem Auto** ab der eigenen Adresse bis zum
Haus. Grundlage ist OpenStreetMap (Routendienst der FOSSGIS); gesendet werden
nur die beiden Koordinaten, höchstens eine Anfrage je Sekunde. Ziel ist
immer der **Arbeitsort**, nie die Kontaktadresse: Nennt das Inserat keinen
Arbeitsort, bleibt der Weg leer (oder folgt der Karte des Portals); bei
Jobvermittlern zählt die Ortsmitte statt ihres Büros. Sind mehrere
Strecken fast gleich schnell (bis 3 Minuten), zählt die kürzeste. «~5 km»
heisst: noch Luftlinie, die Fahrstrecke folgt im Leerlauf oder über «Alle
Adressen prüfen». Kartendaten: ©
[OpenStreetMap-Mitwirkende](https://www.openstreetmap.org/copyright); Fehler in
der Karte lassen sich [dort melden](https://www.openstreetmap.org/fixthemap). Kennt das
Geoportal die Hausnummer nicht, gilt die Mitte der Strasse, und der Mauszeiger
der roten Adresse nennt die nächsten erfassten Nummern. Fehlt die Strasse, gilt der Mittelpunkt der Ortschaft (der
PLZ-Mittelpunkt aus dem Geoportal) – so bekommen auch Stellen ohne Adresse
einen Weg, ohne dass eine Strasse erfunden wird. Liegt er über dem Arbeitsweg aus den Einstellungen, wird die
Stelle auf «Ignoriert» gesetzt; «Beworben», «Zusage» und «Archiviert» bleiben
unberührt.

## Installation

`AutoApplication-1.2.75-Setup.exe` von der
[Release-Seite](https://github.com/soendi/AutoApplication/releases/latest)
herunterladen und ausführen. Windows 10 und 11, kein Administrator- und kein
Python-Zubehör nötig.

Beim Start prüft AutoApplication im Hintergrund die GitHub-Releases. Steht eine
neue Fassung bereit, wird der Installer geladen und **still** eingespielt: das
Programm schliesst sich, das Setup ersetzt die Dateien und öffnet
AutoApplication wieder. Abschalten mit `--no-update` oder
`AUTOAPPLICATION_NO_UPDATE=1`.

## Einrichtung

### Suche

Unter **Einstellungen → Jobbörsen → Suche auf den Jobbörsen** eintragen.
Oben stehen die beiden Quellen: **Ostjob** und **JobScout24**, beide bei der
Installation **aus**.

| Feld | Bedeutung |
| --- | --- |
| Ostjob | Häkchen setzen, sonst wird ostjob.ch nicht abgefragt (Standard: aus) |
| Suchbegriffe | Ein Begriff pro Zeile, z. B. `Spedition`, `Logistik` |
| Ort / placeCode / placeValue | Ortsangabe aus ostjob.ch, z. B. `Balgach 9436 (SG)` / `balgach-sg-9436` |
| Breiten-/Längengrad | Für Umkreis und Arbeitsweg; wird aus der privaten Adresse geholt, z. B. `47.4055` / `9.6087` |
| Umkreis der Suche | Umkreis, den das Portal durchsucht |
| Arbeitsweg höchstens | Fahrstrecke mit dem Auto, die eine Stelle höchstens entfernt sein darf; bis sie berechnet ist, zählt die Luftlinie |
| Pensum von/bis | 60–100 lässt 80-%-Stellen zu, 100-%-Stellen fallen bei „bis 90“ heraus |
| Kantone | Leer = alle; sonst z. B. `St. Gallen, Thurgau`. Kürzel und andere Schreibweisen werden beim Verlassen ergänzt, z. B. `SG` → `St. Gallen`, `Tessin` → `Ticino` |
| Nicht anzeigen | Ausschluss-Stichworte, mit Komma getrennt |

Sobald das Feld **Ort** verlassen wird, fragt AutoApplication die Ortsvorschläge
von ostjob.ch ab und trägt Ort, Ortskennung, Ortswert und Koordinaten ein. Gibt
es mehrere Treffer, erscheint ein Fenster, in dem sich für jedes Feld der
passende Wert wählen lässt; **OK** übernimmt die Auswahl.

Die Koordinaten stammen aus der privaten Adresse: Sobald Strasse und PLZ oder
Ort eingetragen sind, sucht AutoApplication sie unter
**Einstellungen → Persönliches** über das
amtliche Schweizer Geoportal und trägt sie ein, wenn sie beim Öffnen der
Einstellungen oder beim Speichern noch fehlen oder wenn die Adresse geändert
wurde. Das Speichern wartet nicht auf die Antwort; die neuen Koordinaten werden
nachgetragen, sobald sie da sind. PLZ und Ortschaft ergänzen sich beim
Verlassen des jeweiligen Feldes: Zu einer PLZ wird der Ort eingetragen, und zu
Strasse und Ort sucht das Programm die PLZ. Passen mehrere PLZ, erscheint ein
Auswahlfenster; **OK** übernimmt die gewählte. Ähnliche Treffer, etwa eine
andere Strasse, werden nicht übernommen; der Hinweis unter der Adresse nennt
die gefundene Adresse oder dass nichts gefunden wurde.

### Zweite Quelle: JobScout24

Unter **Einstellungen → Jobbörsen** lässt sich **JobScout24** mit dem Häkchen
neben **Ostjob** einschalten (Standard: aus).
JobScout24 gehört zu JobCloud und zeigt dieselben Inserate wie jobs.ch – oft
unter derselben Kennung. Gelesen werden die Suchseite und die Detailseite;
beide sind laut `robots.txt` erlaubt. Gesperrt sind dort Konten, Bewerbungs-
und Profilseiten sowie gefilterte Suchadressen (`employment_grade_*`,
`page_size`, `publication_date`). Deshalb wird nur mit Suchbegriff, Ort und
Seitenzahl gesucht; alles Weitere filtert das Programm. Abgefragt wird ohne
Anmeldung und höchstens eine Seite pro Sekunde.

Die zweite Quelle sucht mit denselben Begriffen und demselben Ort und
filtert mit denselben Regeln wie ostjob.ch (Pensum, Arbeitsweg, Kantone,
Ausschluss-Stichworte, Alter). Pensum und Umkreis wertet das Programm nach
dem Laden aus; der Arbeitsweg stammt aus den Koordinaten der Detailseite.
Von dort kommen auch der volle Inseratstext, Strasse und PLZ,
Publikationsdatum und Frist sowie der Kontakt, soweit das Inserat ihn nennt.
Den Kanton nennt JobScout24 nur bei mehrdeutigen Orten (etwa `Wangen SZ`);
fehlt er, greift der Kantonsfilter für diese Anzeige nicht. Pro Lauf werden
höchstens 40 Anzeigen vollständig nachgeladen; die übrigen stehen mit dem
Auszug der Suchseite in der Liste und lassen sich über das Kontextmenü neu
abrufen.

Dieselbe Stelle aus zwei Quellen wird einmal eingetragen: erkannt wird sie an
Firma, Titel und Ort, auch wenn die Inseratsnummer anders lautet. Doppelte
Anzeigen stehen im Protokoll und im Laufbericht.

### Profil, Interessen, Fähigkeiten und Sprachen

Unter **Einstellungen → Persönliches** stehen neben den Kontaktdaten zwei Felder für
Stichworte: **Interessen** (wofür Sie sich eher interessieren) und
**Fähigkeiten** (was Sie können). Beide Listen sind unabhängig voneinander –
sie müssen sich nicht decken. Die KI bekommt beides als Zusatz zur
Stellenbeschreibung; in Vorlagen stehen sie als `{interessen}` und
`{faehigkeiten}` bereit.

Rechts neben jedem der beiden Felder steht der Knopf **KI-Synonyme**
(Mauszeiger: «Mit KI Synonyme einfügen»). Er lässt die eingerichtete KI
verwandte Begriffe ergänzen, die in Anzeigen dasselbe meinen – etwa `Lager` →
`Kommissionierung`, `Warenannahme`. So zählen Stellen mit anderer Wortwahl
ebenfalls als Treffer. Vorhandene Stichworte bleiben unverändert, Doppelte
werden übersprungen; ein Fenster bestätigt die Anzahl, übernommen wird die
Liste erst mit **Speichern**. Ohne KI-Schlüssel oder bei einem Fehler erscheint
ein Hinweis mit dem Grund.

Unter den Fähigkeiten steht die Tabelle **Sprachen** mit den Spalten **Sprache**
und **Niveau**, zum Beispiel `Deutsch / Muttersprache`, `Englisch / gute
mündliche und schriftliche Kommunikation`, `Französisch / Grundkenntnisse`.
Das Niveau ist Freitext; für die Trefferquote zählt Muttersprache 100 %, sehr
gut 90 %, gut 70 % und Grundkenntnisse 40 %. Nennt eine Anzeige an einer
Anforderungsstelle eine Sprache, ist sie eine Pflichtanforderung und erfüllt,
sobald das eingetragene Niveau reicht. Erkennt die Prüfung keine Anforderung,
kommt das Gewicht zu den Treffern und die Sprache in den Nenner; eine
geforderte Sprache mit schwachem Niveau hebt die Quote deshalb weniger als
Deutsch oder Englisch. Sprachen, die die Anzeige nicht nennt, verändern die
Quote nicht. Es zählen nur echte Anforderungsstellen – Titel, Stichworte,
Abschnitte wie «Ihr Profil» und Sätze mit Sprachsignalen wie «gute
Deutschkenntnisse». «Deutschschweiz», «Deutschland» und Namen wie
«Deutschmann» lösen keinen Treffer aus. Mit
**Sprache hinzufügen** und **Zeile löschen** wird die Tabelle bearbeitet,
gespeichert wird mit **Speichern**.

Der **Werdegang** ist eine Tabelle mit einer Zeile je Station: **Von**, **Bis**,
**Firma**, **Jobbezeichnung** und **Kernaufgaben**. Die Daten stehen als `MM/YYYY`
oder `JJJJ`; bleibt **Bis** leer oder steht dort «heute», gilt die
Station als aktuelle Stelle. Die KI erhält den Werdegang für das
Anschreiben und den Mailtext und darf Firmen, Jahre und Aufgaben nur von dort
übernehmen; im Anschreiben nennt sie nur die drei jüngsten Stationen. Die
Vorlagen nennen keine Firmen mehr: sie setzen die aktuelle Stelle
(`{letzte_stelle}`) und die zwei jüngsten Stationen davor (`{stationen}`) aus
diesem Feld ein, zusammen also die drei jüngsten Stationen; `{werdegang}` gibt
alle Stationen aus.
Wer den Werdegang ändert, ändert damit auch jeden Brief. Die **Jahre Erfahrung
gesamt** (`{erfahrung}`) werden aus den Zeiträumen im Werdegang berechnet: Eine
laufende Stelle zählt bis heute, Lücken zwischen Stationen zählen nicht. Ist im
Werdegang kein Zeitraum lesbar, gilt der früher gespeicherte Wert weiter.

### E-Mail-Anbindung

Unter **Einstellungen → E-Mail und Anhänge** wird gewählt, wohin der Entwurf
geht: Outlook, Gmail (IMAP/SMTP) oder „Keine – nur im Programm“. Ohne Anbindung
bleibt der Text in der Bewerbungstabelle und lässt sich von dort kopieren.

### Outlook (Microsoft Graph)

AutoApplication meldet sich ohne Passwort im Programm an (Gerätecode):

1. Im [Microsoft Entra Admin Center](https://entra.microsoft.com) eine
   **App-Registrierung** anlegen; Kontotypen „Konten in einem beliebigen
   Organisationsverzeichnis und persönliche Microsoft-Konten“.
2. Unter **Authentifizierung** die Plattform „Mobile and desktop applications“
   wählen und **„Öffentliche Clientflows zulassen“ auf Ja** stellen. Ein
   Redirect-URI wird für den Gerätecode nicht gebraucht.
3. Unter **API-Berechtigungen** delegierte Berechtigungen `Mail.ReadWrite`,
   `Mail.Send`, `User.Read` hinzufügen und die Zustimmung erteilen.
4. Die **Client-ID** unter **Einstellungen → E-Mail und Anhänge → Outlook** eintragen, Mandant
   `common` lassen, „Anmelden“ wählen und den angezeigten Code auf der
   Microsoft-Seite bestätigen.

Die Anmeldung wird in `outlook_token.json` im Benutzerordner gespeichert (nur
für den eigenen Benutzer lesbar) und automatisch erneuert. „Trennen“ löscht sie.

### Gmail (IMAP/SMTP mit App-Passwort)

Ohne Google-Cloud-Projekt und ohne Microsoft-Konto: AutoApplication meldet sich
mit der Gmail-Adresse und einem App-Passwort an.

1. Im Google-Konto die **2-Faktor-Authentifizierung** aktivieren
   (`myaccount.google.com/security`).
2. Unter **Sicherheit → App-Passwörter** (`myaccount.google.com/apppasswords`)
   ein Passwort für „AutoApplication“ erzeugen und die 16 Zeichen notieren.
3. Unter **Einstellungen → E-Mail und Anhänge → Gmail** Adresse und App-Passwort eintragen und
   **„Verbindung testen“** wählen.
4. Unter **E-Mail-Anbindung** „Gmail (IMAP/SMTP, App-Passwort)“ auswählen.

Entwürfe landen per IMAP in Gmail unter **Entwürfe** (und damit auch in jedem
Mailprogramm, das das Konto abruft); gesendet wird über `smtp.gmail.com:587`.
Der Versand wird im Ordner „Gesendet“ erkannt, Antworten im Posteingang.
Das App-Passwort steht nur in `einstellungen.json` im Benutzerordner.

App-Passwörter gibt es nicht bei Google Advanced Protection oder wenn ein
Workspace-Administrator sie sperrt; dann bleibt nur die Google-OAuth-Anbindung.

### KI (optional) – OpenAI-kompatibel, Groq oder Claude

Unter **Einstellungen → KI & Automatisierung** den Anbieter wählen:

| Anbieter | Adresse | Modell (Vorschlag) |
| --- | --- | --- |
| OpenAI oder kompatibel | `https://api.openai.com/v1` | `gpt-4o-mini` |
| Groq | `https://api.groq.com/openai/v1` | `openai/gpt-oss-120b` |
| Anthropic (Claude) | `https://api.anthropic.com/v1` | `claude-sonnet-5-5` |

Adresse und Modell füllt die Auswahl automatisch. **«Verbindung prüfen»**
macht zwei Dinge: Es schickt eine winzige Anfrage an das eingestellte Modell
(das sicherste Zeichen, dass die KI antwortet) und trägt die Modelle in die
Auswahlliste ein, die dieser Schlüssel wirklich nutzen kann; das gewünschte
Modell wird dort ausgewählt. Steht das bisherige Modell nicht in der Liste oder
antwortet es nicht, sagt das Programm es im Klartext und lässt die Wahl offen.
Ein eigener Modellname lässt sich weiterhin eintippen.
Schlüssel von Groq unter [console.groq.com](https://console.groq.com/keys)
erstellen, Schlüssel von Anthropic unter
[console.anthropic.com](https://console.anthropic.com/settings/keys). Der
Schlüssel lässt sich auch über die Umgebungsvariablen
`AUTOAPPLICATION_AI_KEY`, `OPENAI_API_KEY`, `GROQ_API_KEY` oder
`ANTHROPIC_API_KEY` bereitstellen.

Mit Schlüssel übernimmt die KI vier Aufgaben:

| Aufgabe | Ergebnis |
| --- | --- |
| Anzeige auslesen | Originaltitel für die Liste, Anredeform für Mail und Anschreiben (ohne `(m/w/d)`, `(gn*)`, IDs), bereinigte Beschreibung, Bewerbungsadresse |
| Stichworte | Grundlage für die Wahl der Vorlage |
| Mailtext | kurze Mail mit Betreff: Fundort und Anlass, passende Anforderungen, Verweis auf Anschreiben und Unterlagen |
| Anschreiben | der ganze Brief für das PDF im Ordner `anschreiben`, wird als erster Anhang mitgeschickt |

Ohne KI bleibt alles nutzbar: Titel und Beschreibung werden lokal bereinigt,
und der Mailtext kommt aus der Vorlage. Das Anschreiben entsteht dann aus dem
Text der Vorlage und schreibt wie die Mail «ss» statt «ß». Abschalten
lässt sich der PDF-Anhang unter
**Einstellungen → E-Mail und Anhänge → Unterlagen**.

Ohne KI bleibt alles nutzbar: die Stichworte kommen dann aus den
Portalangaben und dem Stichwortverzeichnis der Vorlagen, die Antwortauswertung
arbeitet mit typischen Formulierungen.

### Unterlagen

Unter **Einstellungen → E-Mail und Anhänge → Unterlagen** den Ordner mit Lebenslauf, Zeugnissen und
Diplomen wählen. Alle PDF-, Word- und Bilddateien darin werden angehängt –
Dateien mit „Lebenslauf“, „Zeugnis“ oder „Diplom“ im Pfad zuerst. Die
Gesamtgrösse ist begrenzt (Standard 20 MB); einzelne Anhänge über 3 MB lässt
Microsoft Graph nicht als einfachen Anhang zu und werden ausgelassen.

Die Einstellungen haben vier Reiter: **Persönliches**, **Jobbörsen**,
**E-Mail und Anhänge (Unterlagen)** sowie **KI & Automatisierung**.

### Anschreiben-Vorlage

Das PDF-Anschreiben entsteht aus einer Textvorlage im Ordner `briefvorlagen`
im Benutzerordner. Unter **Einstellungen → E-Mail und Anhänge → Anschreiben-Vorlage**
steht jede `.txt`-Datei dieses Ordners zur Auswahl; „Ordner öffnen“ zeigt den
Ordner, „Beispielvorlage anlegen“ schreibt die mitgelieferte `standard.txt`.

Die Vorlage ist der ganze Brief – Absenderblock, Empfänger, Ort und Datum,
Betreff, Text, Grussformel und Name. Leerzeilen bestimmen die Abstände,
Zeilen mit `#` am Anfang sind nur Notizen. Platzhalter werden beim Erzeugen
ersetzt: `{vorname}`, `{nachname}`, `{name}`, `{strasse}`, `{plz}`,
`{wohnort}`, `{telefon}`, `{email}`, `{firma}`, `{firma_strasse}`,
`{firma_plz_ort}` (z. B. „9436 Balgach“), `{ort}`, `{titel}`, `{betreff}`,
`{datum}`, `{ort_datum}`, `{verfuegbar}`, `{erfahrung}`, `{stationen}`,
`{werdegang}`, `{letzte_stelle}` und `{text}` (der ganze Brieftext ab der
Anrede, ohne Schlussformel). Mit `{fett}` am Zeilenanfang wird die Zeile fett, mit
`{rechts}` am Zeilenanfang rechtsbündig gesetzt – so steht das Datum rechts.
Steht `{rechts}` **mitten** in der Zeile, bleibt der vordere Teil links und der
Rest steht rechts, etwa `{firma_plz_ort} {rechts} {ort_datum}`: PLZ und Ort
links, Ort und Datum rechts auf derselben Zeile.

Das Fenster vor dem Entwurf ist zweigeteilt. Rechts steht unter
**„Anschrift im Anschreiben“** der Empfängerblock so, wie er im PDF steht:
Firma, Strasse, PLZ und Ort; darunter Anrede und der ganze Brief, links die
kurze Mail mit Empfänger und Betreff. Beide Texte sind änderbar, unten prüft
**„Rechtschreibprüfung“** sie per KI, und **„Umformulieren“** formuliert nur
den markierten Abschnitt neu – an derselben Stelle im Text. Unter dem Mailtext
stehen die Häkchen
**„Lebenslauf anhängen“** und **„Zeugnisse anhängen“** – angehakt, wenn die
passende Datei im Unterlagenordner liegt – und darunter die Liste der
Anhänge: **„Zusätzliche Datei anhängen“** nimmt Dateien von aussen auf (auch
ausserhalb des Ordners), markierte Einträge lassen sich mit **„Entfernen“** aus
der Liste nehmen. Das Anschreiben geht als PDF mit. Fehlt die Adresse, wird sie vorher noch
gesucht (Portal, dann Firmenwebsite).
Enthält die gewählte Vorlage `{firma_strasse}` oder `{firma_plz_ort}` nicht,
warnt die Vorschau, dass diese Angaben im PDF fehlen. Steht der Ort schon in
`{firma_plz_ort}`, fällt eine zusätzliche `{ort}`-Zeile weg – die Stadt steht
nie doppelt im Brief.

**„Vorschau als PDF“** erzeugt ein PDF, in dem jeder Platzhalter selbst an
seinem Platz steht. Damit lässt sich die Vorlage gestalten, ohne ein
Anschreiben abzuwarten; die Änderung an der `.txt`-Datei gilt ab dem nächsten
Brief.

## Vorlagen

Unter **Vorlagen** lassen sich Name, Stichworte, Betreff und Text bearbeiten,
neue Vorlagen anlegen und die Standardvorlagen wiederherstellen. Eine Vorlage
gilt für Nachfragen, wenn das Häkchen gesetzt ist. Das Häkchen **Allgemeine
Vorlage** bestimmt die Auffangvorlage: Sie wird gewählt, wenn keine oder zu
wenige Stichworte einer anderen Vorlage passen. Es gilt immer nur eine.

Mitgeliefert sind 29 Bewerbungsvorlagen, eine allgemeine Auffangvorlage und
eine Nachfrage-Vorlage:

| Vorlage | Stichworte (Auszug) |
| --- | --- |
| Spedition und Logistik | Spedition, Disposition, Transport, Fracht, Luftfracht, Export, Zoll, ERP |
| Export, Zoll und Aussenhandel | Exportabwicklung, Zolldeklaration, Exportkontrolle, Aussenhandel, Transit, Akkreditiv |
| Lager und Kommissionierung | Kommissionierung, Warenannahme, Warenausgang, Stapler, Inventur, Verpackung |
| Technischer Kundendienst und Kassensysteme | Kassensystem, POS, Zahlungsterminal, Servicetechniker, Inbetriebnahme, Fernwartung |
| IT-Support und Anwenderbetreuung | Helpdesk, First Level, Ticketsystem, Anwenderbetreuung, Microsoft 365, Netzwerk |
| Kundenberatung und Verkaufsinnendienst | Kundenberatung, Verkaufsinnendienst, Auftragsbearbeitung, Offerte, CRM |
| Administration und Sachbearbeitung | Sachbearbeitung, Administration, Verwaltung, Büro, Backoffice, Kundendienst |
| Produktion und Fertigung | Produktion, Fertigung, Serienfertigung, Fliessband, Schicht, Werkstatt |
| Montage und Anlagenbau | Montage, Monteur, Anlagenbau, Baugruppen, Montageanleitung, Demontage |
| Maschinen- und Anlagenbedienung | Maschinenbediener, Anlagenbediener, Maschinenführer, Einrichten, Rüsten |
| Qualitätssicherung und Prüfung | Qualitätssicherung, Endkontrolle, Messmittel, Audit, Prüfprotokoll |
| Einkauf und Beschaffung | Einkauf, Beschaffung, Lieferant, Bestellwesen, Offertvergleich |
| Buchhaltung und Finanzen | Buchhaltung, Debitoren, Kreditoren, Rechnungswesen, Jahresabschluss |
| Personal und HR-Administration | Personalwesen, Rekrutierung, Personaldossier, Lohnadministration |
| Empfang, Sekretariat und Telefon | Empfang, Rezeption, Sekretariat, Telefondienst, Terminplanung |
| Kundenservice und Beratung am Telefon | Kundenservice, Callcenter, Kundenanfragen, Reklamation, Beratung |
| Fahrdienst und Kurier | Chauffeur, Fahrer, Kurier, Lieferfahrer, Zustellung, Touren |
| Handwerk und Gebäudetechnik | Handwerk, Gebäudetechnik, Instandhaltung, Reparatur, Hauswart |
| Bau und Baunebengewerbe | Baustelle, Bauarbeiter, Tiefbau, Hochbau, Ausbau, Schalung |
| Reinigung und Hausdienst | Reinigung, Unterhaltsreinigung, Hausdienst, Hygiene, Grundreinigung |
| Sicherheit und Pfortendienst | Sicherheitsdienst, Pforte, Wachdienst, Zutrittskontrolle, Überwachung |
| Gastronomie und Service | Gastronomie, Restaurant, Servicemitarbeiter, Küche, Bankett |
| Hotel und Rezeption | Hotel, Hotellerie, Rezeption, Housekeeping, Reservation |
| Landwirtschaft und Gartenbau | Landwirtschaft, Gartenbau, Gärtner, Pflanzen, Grünpflege |
| Gesundheit und Pflege | Pflege, Pflegehelfer, Senioren, Spital, Arztpraxis, Patienten |
| Soziales und Betreuung | Sozialbegleitung, Betreuung, Integration, Kinder, Wohnheim |
| Bildung und Lernbegleitung | Bildung, Schule, Lernbegleitung, Unterricht, Kursleitung |
| Ausbildung und Lehrstelle | Lehrstelle, Lehrling, Berufslehre, Ausbildungsplatz, Umschulung |
| Marketing und Kommunikation | Marketing, Kommunikation, Social Media, Kampagne, Newsletter |
| Allgemeine Bewerbung | keine – greift, wenn keine andere Vorlage passt |

Die Texte nennen keine Firmen und keine Jahre aus dem Lebenslauf mehr: an
dieser Stelle setzen sie `{stationen}` ein, also die Stationen aus dem Feld
**Werdegang**. So bleibt jeder Brief richtig, wenn sich der Werdegang ändert.
Auch Fähigkeiten behaupten die Vorlagen nicht mehr von sich aus: Was jemand
gemacht hat, steht nur mit `{aufgaben}` im Brief, also aus den **Kernaufgaben**
des eigenen Werdegangs. Ist die jüngste Station beendet, schreibt der Brief
«Zuletzt arbeitete ich als …». Die Reihenfolge in der Tabelle spielt keine
Rolle, solange jede Station einen Zeitraum hat.
Alle Vorlagen folgen demselben Aufbau: Einleitung mit Plattform des Inserats,
bisherige Stationen, Fähigkeiten aus früheren Stellen mit dem
Anforderungs-Auszug der Anzeige, zum Schluss Verfügbarkeit, Team und Einladung
zum Gespräch. Was die Firma macht, steht nur dort, wo die KI die Firmenwebsite
gelesen hat – im Absatz nach der Einleitung, nie am Briefanfang. Ist der
Empfänger als Jobvermittler eingetragen, wird seine Website nicht gelesen und
der Brief bleibt die Vorlage in ihrer Rückfall-Fassung: eine Vermittlungsfirma
beschreibt dort nur, dass sie Stellen vermittelt, und das gehört nicht in die
Bewerbung.
Wo eine Branche neu ist, sagt die Vorlage offen, was vorhanden ist, und bietet
an, eine geforderte Ausbildung zu machen. Beim ersten Start nach einem Update
werden mitgelieferte Vorlagen nachgezogen und neue ergänzt; eigene und
selbst bearbeitete Vorlagen bleiben unverändert.

Platzhalter in Betreff und Text:

| Platzhalter | Inhalt |
| --- | --- |
| `{anrede}` | „Sehr geehrter Herr Müller“, „Sehr geehrte Frau Meier“ oder „Sehr geehrte Damen und Herren“ |
| `{ansprechperson}` | Ansprechperson aus der Anzeige (z. B. `Frau Meier`) oder leer |
| `{titel}` | Stellentitel |
| `{firma}` | Firmenname |
| `{ort}` | Arbeitsort |
| `{quelle}` | Plattform des Inserats (z. B. `ostjob.ch`) |
| `{pensum}` | Pensum aus der Anzeige |
| `{stellen_id}` | Inseratsnummer |
| `{datum}` | heutiges Datum |
| `{vorname}`, `{nachname}`, `{strasse}`, `{plz}`, `{wohnort}`, `{telefon}`, `{email}` | Angaben aus dem Profil |
| `{erfahrung}` | Jahre Erfahrung, aus den Zeiträumen im Werdegang berechnet |
| `{stationen}` | die zwei jüngsten Stationen davor, in einem Satz; mit `{letzte_stelle}` sind es die drei jüngsten |
| `{werdegang}` | alle Werdegang-Stationen untereinander, eine pro Zeile |
| `{letzte_stelle}` | aktuelle Stelle aus dem Werdegang (Funktion und Firma, ohne Zeitraum) |
| `{aufgaben}` | Sätze aus den **Kernaufgaben** von höchstens zwei der drei jüngsten Stationen, passend zur Anzeige; leer ohne Angaben |
| `{berufserfahrung}` | ganzer Satz mit den Jahren Berufserfahrung; leer unter zwei Jahren |
| `{verfuegbar}` | Verfügbarkeit aus dem Profil |
| `{interessen}`, `{faehigkeiten}` | Stichworte aus dem Profil |
| `{sprachen}` | Sprachen mit Niveau als Liste, aber nur die von der Stelle geforderten |
| `{sprachkenntnisse}` | ganzer Satz mit den geforderten Sprachen; leer, wenn die Stelle keine nennt |
| `{bewerbungsdatum}`, `{tage}` | nur in der Nachfrage-Vorlage |

## Automatik

- **Alle fünf Minuten** still im Hintergrund: verschickte Entwürfe erkennen und
  Antworten auswerten. Neue Antworten erscheinen so ohne Zutun, solange
  AutoApplication läuft.
- **Täglicher Lauf** zur eingestellten Uhrzeit: Stellen suchen, Versand
  prüfen, Antworten auswerten. Entwürfe und Nachfragen entstehen auf Klick –
  ausser die Automatik unten ist eingeschaltet.
- **Lauf zur vollen Stunde** (optional): Statt der festen Uhrzeit sucht
  AutoApplication jede Stunde zur vollen Stunde. Aktiv ist immer nur eine der
  beiden Varianten; mit dem Häkchen ist die Uhrzeit für den täglichen Lauf
  ausgeschaltet.
- **Bewerbungen automatisch vorbereiten** (optional): Der Lauf geht dann in
  drei Stufen. Zuerst die Stellensuche, dann der Adressabgleich (PLZ, Ort,
  Strasse, Arbeitsweg), danach die AutoBewerbung. So stimmen die Angaben,
  bevor geprüft wird. Für jede passende Stelle legt AutoApplication eine
  Bewerbung samt E-Mail-Entwurf in den Entwürfen ab. Beim Einschalten
  erscheint ein Hinweis, der ausdrücklich bestätigt werden muss; die Entwürfe
  sind vor dem Senden zu prüfen. Jobvermittler, Stellen mit erkanntem
  Online-Bewerbungsformular und Stellen mit offener Pflichtanforderung
  (siehe **Bewerbungsreife**) werden übersprungen.
- **Adressabgleich nach jedem Lauf.** Jede Stelle, die im Lauf gefunden
  wurde, wird danach ohne Grenze nachgezogen: PLZ, Ort, Strasse, Kontakt und
  Arbeitsweg. So hat jede neue Stelle eine vollständige Adresse – auch wenn
  der Lauf viele Funde hatte.
- **Knopf «AutoBewerbung»** (in der Stellenliste, neben «E-Mail vorbereiten»):
  Er prüft alle gespeicherten Stellen gegen genau diese Bedingungen. Das
  Fenster ist zweiteilig: links stehen die Bedingungen mit ihrem Stand
  (etwa «E-Mail-Konto für Entwürfe bereit – verbunden»), rechts die Stellen,
  die alle Bedingungen erfüllen. Jede hat ein Häkchen; «Entwürfe anlegen»
  legt für die angehakten Stellen Bewerbung und Mail-Entwurf an. Das Häkchen
  «Bewerbungen automatisch vorbereiten» muss dafür nicht an sein.
- **Beim Start** läuft der Tageslauf einmal, wenn er heute noch nicht lief.
- **Postfach prüfen** und **Nachfragen vorbereiten** gehen auch von Hand. Die
  Statusleiste nennt dabei die Schritte: «Prüfe gesendete E-Mails …», «Prüfe
  Entwürfe …» und «Prüfe Posteingang …». Wurde ein Entwurf gelöscht und liegt
  die Mail auch nicht in «Gesendet», verschwindet beim nächsten Abruf die
  zugehörige Bewerbung; die Stelle steht dann wieder zum manuellen Bewerben
  bereit. Liegt die Mail in «Gesendet», gilt die Bewerbung als verschickt und
  wird danach nie mehr automatisch gelöscht – auch wenn sie wegen des
  begrenzten Abrufs nicht mehr unter den neuesten Mails steht.
- **Countdown in der Statusleiste.** In der Mitte steht, wann der nächste
  Postfach-Abruf ansteht («Postfach-Abruf in 3 Min.»); der Mauszeiger nennt
  den Takt. Ist die E-Mail-Anbindung nicht eingerichtet, bleibt die Anzeige
  weg.

Der Tageslauf lässt sich ohne Fenster starten – etwa aus der
Windows-Aufgabenplanung:

```
AutoApplication.exe --run-daily
```

## Bewerbungsreife

Die Spalte **Reife** in der Stellenliste prüft die zwingenden Bedingungen
einer Anzeige gegen Profil, Werdegang, Ausweise und Sprachtabelle. Erkannt
werden abgeschlossene Ausbildung, Führerausweis (z. B. Kat. B),
Arbeitsbewilligung, Schichtbereitschaft, «x Jahre Erfahrung mit …»,
geforderte Sprachen und «Wohnsitz in der Region». Jede Anforderung bekommt
eine von drei Stufen: **erfüllt** (mit Beleg aus dem Profil), **unklar**
(z. B. eine Ausbildung ist vorhanden, aber nicht wörtlich genannt) oder
**nicht erfüllt** (etwa ein geforderter Ausweis fehlt). Der Mauszeiger über
der Spalte nennt den Grund.

Die Spalte **Reife** zeigt, ob eine Stelle offene Anforderungen hat. Die
frühere Auswahl **Prüfliste** gibt es nicht mehr; **Alle** zeigt sämtliche
gespeicherten Stellen. Die Automatik legt nur dann einen Entwurf an, wenn
keine Pflichtanforderung offen ist. Von Hand bewerben bleibt möglich. Die
Angaben stehen unter **Einstellungen →
Persönliches → Ausbildung** und die Häkchen für Ausweise und Bewilligungen;
abschalten lässt
sich die Prüfung mit **Automatik nur bei erfüllten Pflichtanforderungen**
unter **Einstellungen → Jobbörsen → Bewerbungen**.

Unter **Einstellungen → Persönliches → Ausstattung, Ausweise und Bereitschaft**
stehen Häkchen für eigenes Auto, Staplerschein, Arbeitsbewilligung CH,
Bereitschaft zur Schichtarbeit und Wochenendarbeit – dazu jeder Führerausweis
von Kat. A bis M mit Erklärung in Klammern (z. B. «Kat. C (Lastwagen über
3,5 t)», «Kat. D1 (Kleinbus 9–16 Plätze)»). Fordert eine Anzeige eines davon,
gilt nur ein gesetztes Häkchen als Beleg; sonst steht die Stelle als Lücke in
der Prüfliste; ein leeres Häkchen bleibt «unklar» und macht die Stelle nicht
zur Lücke. Eine höhere Kategorie schliesst die tiefere ein: Kat. CE belegt
auch Kat. C, Kat. BE auch Kat. B, Kat. A auch Kat. A 35 kW. Die Beschränkung
wird eigens gelesen – «Führerausweis Kat. A 35 kW» oder «Kat. A beschränkt»
verlangt das Häkchen «Kat. A 35 kW», nicht die unbeschränkte Kat. A.

Das frühere Feld **Ausweise, Bewilligungen** ist durch die Häkchen ersetzt.
Seine bereits gespeicherten Freitexte – etwa `ADR-Schein` – bleiben in den
Einstellungen erhalten und zählen weiter als Beleg im Bewerbungsreife-Check;
sie werden nur nicht mehr angezeigt und beim Speichern auch nicht überschrieben.

## Firmenidentität aus dem Handelsregister

Unter **Einstellungen → Jobbörsen → Firmenregister → Firmenname, UID, Sitz,
Adresse und Kanton im Handelsregister prüfen** lässt sich der Abgleich
einschalten. Er ergänzt den
rechtlichen Firmennamen, die UID und – soweit eingetragen – Strasse, PLZ,
Sitz und Kanton; vorhandene Angaben bleiben stehen. Jede Firma wird je Lauf
nur einmal gefragt.

Die Stellenliste zeigt den Abgleich in der Spalte **Register**: Dort steht die
Quelle (*LINDAS* oder *Zefix*); der Tooltip nennt UID, Sitz, Kanton, die
Felder, die der Abgleich ergänzt hat (zum Beispiel «Ergänzt: Adresse,
Kanton»), und die Adresse aus LINDAS. Übernommen wird die LINDAS-Adresse nur,
wenn Firma und PLZ zum Inserat passen; sonst steht sie nur als Hinweis im
Tooltip. Ohne Abgleich bleibt die Spalte leer.

Ohne Zugangsdaten läuft der Abgleich über die **offenen Daten des Bundes**
(LINDAS, `lindas.admin.ch`). Der Datensatz wird täglich aus Zefix
nachgeführt; Anmeldung oder Schlüssel braucht es keine. Abgefragt wird per
SPARQL, zuerst der Firmenname, dann die Adresse der Rechtseinheit; die
Quelle («lindas») und die UID stehen im Protokoll. Die Daten stehen unter
«Open use» mit Quellenangabe.

Ein **Zefix-Zugang bleibt optional**: Unter *Quelle* lässt sich *Zefix-Zugang*
wählen (oder *Automatisch*, das bei hinterlegten Zugangsdaten Zefix nimmt).
Die Zugangsdaten vergibt das Bundesamt für Justiz auf Anfrage an
zefix@bj.admin.ch. Fehlt der Zugang, wird nicht abgefragt.

Fällt die Abfrage aus (kein Netz, Fehler 503), steht das einmal je Meldung
im Protokoll; die Stellen bleiben sonst unverändert. Ist für eine Firma kein
deckender Eintrag zu finden, wird nichts geraten und nichts geändert.

## Termine aus Einladungen

Wird eine Antwort als Einladung erkannt, liest AutoApplication Termin,
Uhrzeit, Ort oder Videolink, Ansprechperson, mitzubringende Unterlagen und
eine Frist. Der Knopf **Nächste Schritte** im Tab **Bewerbungen** zeigt die
Angaben zur Prüfung; erst mit **Übernehmen** entsteht der Termin, und das
Häkchen **Kalenderdatei** schreibt eine `.ics`-Datei mit Erinnerung zwei Tage
vorher in den Ordner `termine` und öffnet sie im Kalender. Ungeprüft wird
nichts eingetragen. Der nächste bestätigte Termin steht auf der Übersicht.

## Statistik

Der Tab **Statistik** zählt verschickte Bewerbungen, Antworten, Einladungen
und Bewerbungen ohne Rückmeldung – je Briefvorlage, je Trefferquotengruppe,
je Firma und je Quelle. Bei weniger als fünf Fällen steht dort ausdrücklich,
dass die Zahl noch keine Aussage ist.

## Wo die Daten liegen

Alles im Benutzerordner `%USERPROFILE%\AutoApplication` (Linux/macOS:
`~/AutoApplication`):

| Datei | Inhalt |
| --- | --- |
| `einstellungen.json` | Profil, Suche, KI, E-Mail, Automatik |
| `daten.db` | Stellen, Bewerbungen, Antworten (mit vollem Text und Gelesen-Kennzeichen), Protokoll (SQLite) |
| `vorlagen.json` | Vorlagen |
| `anschreiben/` | erzeugte Anschreiben als PDF |
| `termine/` | Kalenderdateien zu bestätigten Gesprächsterminen |
| `outlook_token.json` | Anmeldung bei Microsoft (nur eigener Benutzer) |
| `autoapplication.log` | Protokoll für die Fehlersuche |

Für Tests lässt sich der Ordner über `AUTOAPPLICATION_HOME` umlenken.

## Entwicklung

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt pytest
PYTHONPATH=src .venv/bin/python -m pytest tests -q
PYTHONPATH=src .venv/bin/python -m autoapplication --self-test
PYTHONPATH=src .venv/bin/python -m autoapplication
```

Der Selbsttest meldet auch die Texterkennung, z. B.
`OCR: Windows-Texterkennung (winrt) liest das Testbild, Adresse anna.muster@example.ch erkannt.`
Fehlt sie ganz, steht dort `keine Windows-Texterkennung: Kontakte aus Bildern werden
übersprungen.` – dann fragt das Programm die Angaben wie bisher von Hand ab. Ist eine
Texterkennung vorhanden, das Testbild aber nicht lesbar, endet der Selbsttest mit Code 4.
Derselbe Satz steht beim Start und im Tageslauf im Protokoll (Art `ocr`, nur bei Änderung).

Aufbau:

```
src/autoapplication/
  app.py              Start, Selbsttest, Tageslauf ohne Fenster
  core/               Konfiguration, Ablage, ostjob.ch, JobScout24, Handelsregister (LINDAS/Zefix), KI, Vorlagen, Outlook, Gmail (IMAP), Ablauf, Updater
  data/templates.json Standardvorlagen
  data/berufe.csv     Berufsliste des SGB: Beruf und Berufsgruppe (CH-ISCO-19)
  data/ocr-test.png  Testbild für die Diagnose der Texterkennung
  ui/                 Oberfläche (PySide6)
packaging/            PyInstaller-Spec, Inno-Setup, Build-Skript, Symbol
.github/workflows/    Installer bauen, Tag und Release anlegen
```

## Bauen und Veröffentlichen

Reihenfolge wie bei den bisherigen Programmen:

1. Version an drei Stellen anheben: `src/autoapplication/__init__.py`,
   `pyproject.toml` und `packaging/installer.iss` (Standardwert).
2. Commit und Push.
3. **Installer bauen:** im GitHub-Actions-Workflow „Installer bauen und ans
   Release hängen“ *Run workflow* mit der Version (z. B. `1.0.0`). Der
   Windows-Lauf installiert die Abhängigkeiten, führt die Tests aus, baut mit
   PyInstaller, prüft die gebaute Anwendung per Selbsttest und erstellt
   `AutoApplication-<Version>-Setup.exe` mit Inno Setup.
4. **Release und Tag:** Derselbe Workflow legt danach Tag `v<Version>` und
   Release an und hängt den Installer an.

Lokal auf Windows:

```
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
```

Das Skript braucht Python und Inno Setup 6 (`ISCC.exe`).

## Grenzen

- Die Stellensuche nutzt die JSON-Schnittstelle von ostjob.ch und, wenn
  eingeschaltet, die Such- und Detailseiten von JobScout24. Ändert ein Portal
  Adresse, Format oder Seitenaufbau, steht das im Protokoll – es wird nicht
  still nichts getan. Solange eine Quelle ausgeschaltet ist, wird sie gar
  nicht erst abgefragt. JobScout24 liefert seine Angaben als HTML; ändert
  sich der Aufbau, fehlen die betroffenen Felder, bis der Parser nachgezogen
  ist. Den Kanton nennt JobScout24 nur bei mehrdeutigen Orten.
- Nicht jede Anzeige nennt eine E-Mail-Adresse. Dann bleibt der Entwurf ohne
  Empfänger stehen und die Adresse wird von Hand ergänzt (oder die
  Online-Bewerbung im Feld „Stelle öffnen“ benutzt).
- Die Antwortauswertung ist eine Einordnung, keine Rechtsauskunft: Absagen,
  Einladungen und Zusagen werden erkannt, Sonderfälle bleiben als „Antwort“
  stehen. Ein Gesprächstermin gilt auch dann als Einladung, wenn die Mail das
  Wort «Zusage» enthält («Zusage zum Vorstellungsgespräch»).
- Die Kennung reist im zitierten Mailtext mit. Antwortet jemand in reinem Text
  und ohne Zitat der ursprünglichen Mail, fehlt sie – dann greifen wieder
  Unterhaltung, Absenderdomain, Firmenname und Stellentitel.
