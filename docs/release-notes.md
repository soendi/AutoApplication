## AutoApplication 1.2.75

### Geändert

- **Fahrstrecke statt Luftlinie.** Die Spalte **Weg** zeigt die Strecke mit dem
  Auto aus OpenStreetMap, bis zur Hausadresse statt bis zur Ortsmitte. Sind
  mehrere Strecken fast gleich schnell, zählt die kürzeste. Der Mauszeiger
  nennt Kilometer, Fahrzeit und Ziel. «~5 km» heisst: noch Luftlinie, die
  Fahrstrecke folgt.
- **Immer zum Arbeitsort.** Die Kontaktadresse zählt nie. Nennt das Inserat
  keinen Arbeitsort, gilt der Kartenpunkt des Portals, sonst bleibt der Weg
  leer. Bei Jobvermittlern zählt die Ortsmitte statt ihres Büros. «Route
  anzeigen» folgt derselben Regel.
- **«Arbeitsweg höchstens» meint Fahrkilometer.** Bitte den Wert in den
  Einstellungen prüfen: Fahrstrecken sind länger als die Luftlinie.
- **Amtliche Schreibweise.** «Heinrich-Wild Strasse» wird zu
  «Heinrich-Wild-Strasse».

### Behoben

- **Unbekannte Hausnummer.** Kennt das Geoportal die Nummer nicht, nennt der
  Mauszeiger der roten Adresse die nächsten erfassten Nummern.
- **Weg bleibt genau.** Ein neuer Suchlauf überschreibt die berechnete Strecke
  nicht mehr mit der Ortsmitte des Portals.

Bestehende Stellen werden im Leerlauf umgerechnet; sofort über Rechtsklick auf
den Suchknopf, dann **Alle Adressen prüfen**. Für die Strecke gehen nur die
Koordinaten der eigenen Adresse und der Stelle an den Routendienst der FOSSGIS
(routing.openstreetmap.de). Kartendaten: © OpenStreetMap-Mitwirkende.

## AutoApplication 1.2.74

### Geändert

- **Adressen werden besser erkannt.** Inserat, Kontaktblock und Firmenwebsite
  nutzen jetzt denselben Leser. Neu erkannt werden zum Beispiel «Zürcher
  Strasse 204b», «Heinrich-Wild-Strasse 201», «Unterdorf 7» und «Rue de
  Lausanne 12» auf Websites, Hausnummern wie «12-14» und «1a/b», Zeilen mit
  «|» oder «·» sowie die PLZ vor der Strasse.
- **Maschinenlesbare Adressen.** Nennt die Firmenwebsite ihre Adresse im
  Seitencode (schema.org), gilt diese zuerst.

### Behoben

- **Keine Zahlen mehr als PLZ.** «Seit 1985 Ihr Partner» oder «CHF 5000 Lohn»
  gelten nicht mehr als PLZ mit Ort.
- **Postfach ist keine Strasse,** und Telefon oder E-Mail landen nicht mehr im
  Ort.
- **Gleiche Strasse, andere Schreibweise.** «Bahnhofstr. 12» und
  «Bahnhofstrasse 12» gelten als dieselbe Adresse, auch bei der Adressampel.
- **Keine gemischten Adressen.** Widersprechen sich Portal und Website bei PLZ
  oder Strasse, bleibt nur die Angabe des Portals stehen.

Für gespeicherte Stellen: Rechtsklick auf den Suchknopf, dann **Alle Adressen
prüfen**. Von Hand gepflegte Adressen bleiben unverändert.

## AutoApplication 1.2.73

### Behoben

- **«heute» im Werdegang.** Steht unter **Bis** «heute», «jetzt», «aktuell» oder
  «laufend», gilt die Station als aktuelle Stelle. Bisher stand der Zeitraum im
  Brief mitten in der Jobbezeichnung, und eine ältere Stelle galt als die
  heutige. Bereits gespeicherte Einträge werden ohne Zutun richtig gelesen;
  auch die Häkchen «Ausbildung» und «Abgeschlossen» bleiben erhalten.

## AutoApplication 1.2.72

### Geändert

- **Briefvorlagen nutzen nur noch den eigenen Werdegang.** Alle 30 Vorlagen für
  Bewerbungen sind neu formuliert und behaupten keine Erfahrung mehr von sich
  aus. Was jemand gemacht hat, kommt aus den **Kernaufgaben** im Werdegang; zur
  Anzeige passende Stationen und Aufgaben gehen vor.
- **Bearbeitete Vorlagen bleiben.** Nur unveränderte Standardtexte werden
  ersetzt. Die neue Fassung einer bearbeiteten Vorlage holt **Standard
  wiederherstellen**; dabei gehen alle eigenen Änderungen verloren.
- **Neue Platzhalter** `{aufgaben}` und `{berufserfahrung}`.

### Behoben

- Der Brief sagt nicht mehr, die Anforderungen der Anzeige hätten «dort zum
  Alltag» gehört. Das konnte das Programm nicht wissen.
- Ist die jüngste Station beendet, steht «Zuletzt arbeitete ich als …» statt
  «Heute arbeite ich als …».
- Die Stationen stehen im Brief in der richtigen Reihenfolge, auch wenn die
  älteste in der Tabelle oben steht.

## AutoApplication 1.2.71

### Geändert

- **Dunkles Farbschema überarbeitet.** Die Kacheln der Übersicht sind dunkel,
  Rand und Zahl tragen die Farbe; ungelesene Antworten fallen am stärksten
  auf. Die Adressspalten unter **Stellen** sind nur noch leicht getönt statt
  fast weiss, und die Ampelfarben von Adresse und Reife sind besser lesbar.
- **Häkchen und Pfeile sichtbar.** Leere Häkchenfelder haben im dunklen
  Farbschema einen klaren Rahmen, Zahlenfelder und Auswahllisten deutliche
  Pfeile.

### Behoben

- **Markierte Bewerbung behält ihre Statusfarbe.** Im dunklen Farbschema wurde
  die Zeile beim Anklicken grau und sah aus wie ein Entwurf.
- **Farbwechsel wirkt überall.** Nach dem Wechsel zwischen Dunkel und Hell
  übernehmen Kacheln und Tabellen die neuen Farben beim nächsten Öffnen.
- **Farblegende stimmt.** Im dunklen Farbschema heisst der Entwurf nicht mehr
  «weiss», sondern «dunkelgrau».
- **Statistik:** Die vier Kennzahlen stehen wieder in Karten.

## AutoApplication 1.2.69

### Sicherheit

- **Gmail-Verbindung prüft das Zertifikat.** Abruf und Verbindungstest nahmen
  bisher jedes Zertifikat an. In einem fremden WLAN hätte sich jemand als
  Gmail ausgeben und das App-Passwort mitlesen können.
- **Updates werden vor dem Start geprüft.** Länge und, soweit GitHub sie nennt,
  Prüfsumme müssen stimmen. Ein abgebrochener Download startet kein Setup mehr.

### Geändert

- **Kein vorgegebener Werdegang mehr.** Neue Installationen starten mit leerem
  Werdegang; jeder pflegt ihn unter **Einstellungen → Persönliches** selbst.
  Bereits gespeicherte Angaben bleiben. Ohne Werdegang lässt der Brief die
  Sätze zu den Stationen weg, und das Prüffenster weist darauf hin.

### Behoben

- **Anhänge fehlen nicht mehr unbemerkt.** Dateien ab 3 MB gelangen jetzt auch
  in den Outlook-Entwurf. Passt eine Datei nicht in die Mail, nennt ein Fenster
  sie beim Namen.
- **Geänderter Empfänger bleibt.** Die im Prüffenster geänderte Adresse gilt
  auch für «Entwurf erneut anlegen» und für die Nachfrage.
- **Bewerbung bleibt bei bearbeitetem oder gerade gesendetem Entwurf.** Vor dem
  Entfernen sucht das Programm die Kennung in den Gmail-Entwürfen und liest
  «Gesendet» ein zweites Mal.
- **Versand in Gmail sicherer erkannt.** Die Kennung wird auch in kodierten
  Mailteilen und im HTML-Teil gefunden.
- **Antworten: weniger KI-Aufrufe, bessere Zuordnung.** Eine abgelegte Antwort
  geht nicht mehr alle fünf Minuten an die KI. Unterhaltung und Absender zählen
  vor Firmenname und Titel. Je Abruf zählen bis zu 250 statt 50 Mails.
- **Claude als KI.** Jede Anfrage ging zweimal hinaus, weil die erste abgelehnt
  wurde. Auch lange Anschreiben werden nicht mehr abgeschnitten.
- **Kontaktadresse bleibt stehen.** Ein Suchlauf überschrieb eine getrennt
  gefundene Kontaktadresse mit der Arbeitsadresse oder leerte sie.
- **Alte Datenbank öffnet wieder.** Beim Sprung von einer sehr alten Fassung
  brach der Start mit «no such column» ab.
- **Unlesbare Einstellungen** werden als Kopie aufbewahrt statt überschrieben.
- **Termine gelöschter Bewerbungen** verschwinden aus der Übersicht; dort steht
  nur noch ein bestätigter Termin.
- **Tageslauf kurz nach Mitternacht** startet nicht mehr jede Minute neu.
  Tageslauf und Stellensuche laufen nicht mehr gleichzeitig.
- **Hinweise aus Hintergrundaufgaben** erscheinen über den Hauptthread; das
  beugt Abstürzen vor.
- **Umlaute älterer Firmenseiten** ohne UTF-8 werden richtig gelesen.
- **Protokolldatei** ist auf vier Dateien zu 2 MB begrenzt.

## AutoApplication 1.2.68

### Behoben

- **Beschreibung ordnet Einkauf, Verkauf und Logistik nicht mehr falsch zu.**
  In der Beschreibung zählten «Sicherheit und Ordnung», «Pflege der
  Stammdaten», ein «guter Service» und die «Reinigung des Versandbereichs»
  als Beruf. Darum galten Logistik- und Bürostellen als Dienstleistung und
  Verkauf (CHF 70'000) oder als Reinigung. In der Beschreibung zählen diese
  Wörter jetzt nicht mehr; die Reinigung gilt erst, wenn keine andere Gruppe
  passt. Wendungen wie «mit dem Verkauf» oder «mit der Logistik» nennen
  Kollegen und zählen nicht mehr. Eine reine Reinigungsstelle bleibt bei der
  Reinigung.
- **Typische Titel aus Vertrieb, Einkauf und Logistik.** «Vertriebsmitarbeiter»,
  «Vertriebsinnendienst» und «Mitarbeiter Vertrieb» zählen jetzt als Verkauf
  (5), «Leiter Vertrieb» als Führungskraft in Produktion und spezialisierten
  Dienstleistungen (13), «Teamleiter Vertrieb» als Kader im Handel (14).
  «Sales Manager» zählt nach der Berufsliste (SGB 31102235) als Kader im
  kaufmännischen Bereich (12). «Purchasing Agent» und «Einkaufsassistent»
  zählen als kaufmännische Fachkräfte (33). Wareneingang, Warenausgang und
  Distribution zählen zu Lager und Versand (8). «Speditionsmitarbeiter»
  zählt nach der Berufsliste (SGB 34501022) zu Büro und Verwaltung (4).
  «Verkäufer Bahnspedition» bleibt bei Gruppe 5, «Speditionskaufmann» bei 33.

## AutoApplication 1.2.67

### Behoben

- **Löhne im Einkauf und im Speditionsverkauf.** Zwei Fehler bei der
  Berufsgruppe ergaben zu tiefe Beträge. In der Beschreibung traf das
  Stichwort «pflege» auch «Stammdatenpflege» und «sicherheit» auch
  «Versorgungssicherheit». Darum galten Einkaufsstellen als Dienstleistung
  und Verkauf und zeigten CHF 70'000. In der Beschreibung zählen Wörter
  jetzt nur als ganzes Wort. Einkauf und Beschaffung zählen als
  kaufmännische Fachkräfte: «Projekteinkäufer» und «Operational Buyer»
  zeigen mit Profil Mann in der Ostschweiz und Aufrundung auf CHF 5'000
  jetzt CHF 110'000. «Verkauf Bahnspedition» zählt als kaufmännische Stelle
  in der Spedition; mit kaufmännischer Grundausbildung (EFZ) sind es
  CHF 85'000. «Verkäufer Bahnspedition» bleibt bei seiner Gruppe. Die
  Logistik-, Qualitäts- und Administrationsstellen behalten ihren Betrag.

## AutoApplication 1.2.66

### Geaendert

- **Firma und Arbeitsort getrennt waehlen.** Das Fenster «Adresse manuell
  pflegen» zeigt links die Firma und rechts den Arbeitsort. Beide Seiten
  bieten die gefundenen Adressen an. Ein Klick links uebernimmt die Adresse
  nur in die Firma; ein Klick rechts uebernimmt sie nur in den Arbeitsort.
  Die Felder jeder Seite lassen sich weiterhin von Hand ueberschreiben.

## AutoApplication 1.2.65

### Behoben

- **Zweite Telefonbuch-Suche ohne Ortschaft.** Manche Postleitzahlen gehoeren
  zu zwei Ortschaften, zum Beispiel 9450 Altstaetten und 9450 Luechingen.
  Findet die Telefonbuch-Suche mit der Ortschaft keine Adresse, sucht das
  Programm noch einmal ohne Ortschaft und grenzt nur ueber die PLZ ein. So
  findet es den Eintrag in der richtigen Ortschaft und uebernimmt deren Namen.
  Ein Eintrag mit einer anderen PLZ wird dabei nicht genommen.

## AutoApplication 1.2.64

### Neu

- **Gleiche Adresse bei derselben Firma mitändern.** Wird eine Adresse von
  Hand gepflegt, suchen alle anderen Stellen mit derselben Firma und genau
  denselben alten Angaben (Strasse, PLZ, Ort) die neue Adresse ebenfalls.
  Diese Stellen erhalten die neue Adresse und sind danach wie die gepflegte
  Stelle vor dem Überschreiben aus dem Internet geschützt. Eine eigene
  Kontaktadresse bleibt erhalten; war die Kontaktadresse gleich der alten
  Arbeitsadresse, folgt sie der neuen Eingabe. Die Meldung nennt die Zahl
  der mitgeänderten Stellen.

## AutoApplication 1.2.63

### Neu

- **Adresse manuell pflegen.** Der Rechtsklick auf eine Stelle hat den neuen
  Punkt «Adresse manuell pflegen …». Das Fenster zeigt die gefundenen
  Adressen mit ihrer Herkunft (gespeichert, Anzeige, Telefonbuch,
  Firmenwebsite, Handelsregister). Strasse, PLZ und Ort lassen sich von Hand
  überschreiben und speichern; die Kontaktadresse für das Anschreiben lässt
  sich gleich mitführen oder getrennt pflegen. Eine manuell gespeicherte
  Adresse bleibt gruen als «Manuell geprüft und eingetragen» markiert und
  wird bei Suche, Adressabgleich, Registerabgleich und «Daten neu aus dem
  Internet holen» nicht mehr aus dem Internet überschrieben.

## AutoApplication 1.2.62

### Behoben

- **Adresse bei jeder gefundenen Stelle.** Bei JobScout24 wurde je Suchlauf
  hoechstens 40 Detailseiten geladen. Bei mehr Treffern hatten die uebrigen
  Stellen nur die Angaben der Suchseite und darum meist keine Adresse.
  «Daten neu aus dem Internet holen» lud die Detailseite nach und fand die
  Adresse. Jetzt wird jede passende Anzeige vor dem Speichern vollstaendig
  geladen; danach laufen pro Stelle dieselbe Adresssuche und PLZ/Ort-Pruefung
  wie beim Neuladen.
- **Kein Firmensitz an einen anderen Arbeitsort gehaengt.** Strasse, Hausnummer
  und PLZ des Firmensitzes gelten nur, wenn der Sitz in derselben Gemeinde
  liegt wie die Stelle. Sonst entstand etwa «Pumpwerkstrasse 4, 9542
  Münchwilen» aus dem Sitz in Sirnach und dem Arbeitsort. Die Firmenwebsite
  wird je Ort zwischengespeichert, nicht nur je Firma.

## AutoApplication 1.2.61

### Behoben

- **Glaubwürdiger Lohn bei Projekt- und Qualitätsleitungen.** Titel wie
  «Projektleiter/-in Bauwerksabdichtung», «projektleiter ausführung» und
  «Customer & Project Quality Manager» fielen über die allgemeinen Wörter
  «leiter» oder «manager» in die Gruppe der Führungskräfte (CHF 135'000).
  Jetzt entscheidet die belegte Berufsliste: Projektleitungen stehen in der
  Gruppe der technischen Fachkräfte oder der akademischen Berufe,
  Qualitätsleitungen in der Gruppe der Führungskräfte in Produktion und
  spezialisierten Dienstleistungen. Damit sinkt der Betrag in diesen Fällen
  auf CHF 85'000 bis CHF 120'000.

## AutoApplication 1.2.60

### Behoben

- **Kontaktadresse aus dem Bewerbungssatz.** Steht die Anschrift im Fliesstext,
  etwa «Schicken Sie Ihre Bewerbung an Frau Meier, Firma AG, Weg 1, 9000
  St. Gallen», wird sie als Kontaktadresse übernommen. Das gilt auch für
  mehrzeilige Angaben. Eine Adresse ohne Bewerbungs- oder Kontakthinweis,
  etwa ein Standort im Text, bleibt aussen vor.

## AutoApplication 1.2.59

### Behoben

- **Kontaktadresse bei JobScout24.** Der Kontaktblock am Ende der Anzeige wird
  jetzt gelesen. Weicht die Kontaktadresse von der Arbeitsadresse ab, stehen
  die Angaben getrennt in der Liste und im Anschreiben. Das gilt auch für
  Anzeigen ohne schema.org-JobPosting. Eine Adresse im Fliesstext ohne
  Überschrift «Kontakt» wird nicht als Kontaktadresse übernommen.

## AutoApplication 1.2.58

### Neu

- **Arbeitsadresse und Kontaktadresse getrennt.** Die Stellenliste zeigt nach
  der E-Mail drei neue Spalten: **Adresse Kontakt**, **PLZ Kontakt** und
  **Ort Kontakt**. Die bisherigen Spalten **Adresse**, **PLZ** und **Ort**
  bleiben die Adresse der Arbeitsstelle.
- **Anschreiben an die Kontaktadresse.** Weicht die Kontaktadresse von der
  Arbeitsadresse ab, nutzen Anschreiben, PDF und Vorschau die Kontaktadresse.
  Nennt die Anzeige nur eine Adresse, werden beide Adressen gleich gesetzt.
- **Getrennte Adressprüfung.** Arbeits- und Kontaktadresse haben je eine
  eigene Ampel und werden getrennt geprüft. Die OSM-Gegenprobe fragt beide
  Adressen ab; bei unterschiedlichen Adressen liegen fünf Sekunden zwischen
  den Abfragen.
- **Feine Farbflächen in der Stellenliste.** Die Spalten der Arbeitsstelle
  sind fein hellgelb hinterlegt, die Kontaktspalten fein hellblau.

## AutoApplication 1.2.57

### Neu

- **OSM-Gegenprobe.** Ein Rechtsklick auf eine Stelle bietet «OSM-Gegenprobe».
  Die App fragt OpenStreetMap (Nominatim), ob Firma und Adresse dort stehen.
  Antworten werden zwischengespeichert; zwischen Abfragen liegen mindestens
  eine Sekunde. Ein fehlender Eintrag ist ein Hinweis, kein Fehler.
- **Automatische Prüfung im Leerlauf.** Solange die App läuft und nichts anderes
  tut, prüft sie jede Minute eine fällige Adresse per OSM. Läuft eine Suche
  oder ist ein Fenster offen, wird der Takt ausgelassen. Alte Ergebnisse
  werden nach 30 Tagen neu geprüft; nach einem Netzfehler wird nach 10 Minuten
  erneut versucht. Adressen ohne Hausnummer werden übersprungen.
- **Adressampel.** Die Spalten Adresse, PLZ und Ort sind grün, rot oder orange.
  Grün nur, wenn das amtliche Geoportal die Hausadresse und eine Firmenquelle
  die Firma an dieser Adresse bestätigt. Rot, wenn das Geoportal die
  Hausadresse nicht kennt oder die PLZ ungültig ist. Sonst orange. Ein
  fehlender OSM-Eintrag ändert Grün nicht; nennt OSM die Firma an einer
  anderen Adresse, wird die Adresse orange. Der Mauszeiger nennt die Belege.

### Geändert

- **«Alle Adressen prüfen»** färbt die Tabelle nach dem Lauf sofort neu.

## AutoApplication 1.2.56

### Behoben

- **Ansprechperson bei ostjob.ch.** Der Kontaktblock wie «Halter Reto» wird
  jetzt gelesen: «Herr Halter». Bisher blieb die Person leer, weil der Name
  in der Reihenfolge Nachname Vorname steht.
- **Falscher «Herr Fischer» aus versteckten Seitendaten.** «Hotel» im
  versteckten JSON der Anzeigenseite galt wegen der Endung «tel» als
  Telefonhinweis; daneben stand «Georg Fischer». Der Name ist kein Kontakt
  mehr. Ein echtes «Tel.» bleibt ein Hinweis.
- **Jobvermittler «Personal Consulting».** Firmen mit «Personal Consulting»
  im Namen werden als Jobvermittler erkannt und vorgeschlagen.

### Geändert

- **Rechtsklick auf «Jetzt Stellen neu suchen».** Die zwei Punkte heissen
  «Alle Stellen suchen und Adressen prüfen» (wie ein Doppelklick) und
  «Alle Adressen prüfen».

## AutoApplication 1.2.55

### Behoben

- **Doppelklick auf «Jetzt Stellen neu suchen».** Der erste Klick startete die
  volle Prüfung sofort. Jetzt wartet die App die Doppelklick-Zeit ab; ein
  Doppelklick startet die volle Prüfung.
- **Originaler Stellentitel in der Übersicht.** Die Liste zeigt den Titel aus
  der Anzeige unverändert, zum Beispiel «Köchin / Koch (w/m/d)». Die Anredeform
  «Koch» oder «Köchin» entsteht erst in E-Mail und Anschreiben.
- **Adressprüfung mit LINDAS zuletzt.** Die App prüft zuerst die Adresse aus
  dem Inserat, dann PLZ/Ort und Strasse, dann Telefonbuch und Firmenwebsite und
  zuletzt das Handelsregister (LINDAS). Eine LINDAS-Adresse wird nur übernommen,
  wenn Firma und PLZ zum Inserat passen. Sonst steht sie nur als Hinweis im
  Mauszeiger der Spalte **Register**. Das gilt auch für **Alle Adressen
  vervollständigen** und **Daten neu aus dem Internet holen**.
- **Product Manager richtig eingestuft.** «Product Manager», «Senior Product
  Manager» und «Product Manager 80–100%» zählen jetzt als Berufsgruppe 24
  (Betriebswirte) statt als Führungskraft der Gruppe 1.
- **Drei Adressen korrigiert.** Coop Restaurant Rickenbach: Breitestrasse 4,
  9532 Rickenbach bei Wil (TG). Coop Restaurant Mels: Grossfeldstrasse 63,
  8887 Mels (SG). Flexsis St. Gallen: Spühlstrasse 4, 9016 St. Gallen (SG).

### Geändert

- **Filter «Prüfliste» entfernt.** Die Spalte **Reife** zeigt den Zustand weiter.
- **«Alle» zeigt alle Stellen.** Die Begrenzung auf 500 Einträge ist weg; beim
  Wechsel auf «Alle» fallen Suchtext, Jobvermittler-Ausblendung, Mindestlohn
  und Spaltenfilter weg.
- **Spaltenbreite automatisch.** Die Spalten sind so breit wie ihr voller
  Inhalt und nicht breiter.
- **Grosse Stellenliste lädt schneller.** Die ersten 30 Stellen erscheinen
  sofort, der Rest wird während der Anzeige in Blöcken nachgeladen. Lohn,
  Reife und Treffer jeder Stelle kommen aus dem Cache, solange Stelle und
  Einstellungen gleich bleiben.

## AutoApplication 1.2.54

### Geändert

- **Spalte «Lohn» mit Ihrem Profil.** Die Spalte zeigt jetzt Ihren möglichen
  Jahreslohn für jede Stelle: Ausbildung, Alter und Geschlecht aus dem Profil,
  dazu die Berufsgruppe der Stelle und der Faktor der Grossregion. Es gilt der
  tiefere von zwei Medianen: Berufsgruppe und Ausbildungsniveau. Eine höhere
  Ausbildung hebt den Betrag nie über die Stelle. Der Mauszeiger nennt die
  Grundlage; das Lohnfenster zeigt den Lohn der Stelle ohne Profil weiter als
  Vergleich.
- **Rundung nur nach Einstellung.** Die Spalte «Lohn» rundet ausschliesslich
  mit dem Wert aus «Gehalt (aufrunden auf)». Ist dort kein Wert eingetragen,
  bleibt der Betrag ungerundet.

## AutoApplication 1.2.53

### Behoben

- **Lohn zu hoch, wenn die Anzeige eine Ausbildung verlangt.** Die App nahm
nur die Berufsgruppe. «Mitarbeiter/in Einkauf» gehört zur Gruppe der
kaufmännischen Fachkräfte. Deren Median liegt in der Ostschweiz bei rund
95'000 Franken und gilt für Berufe mit Fachausweis oder Fachhochschule.
Verlangt die Anzeige eine abgeschlossene kaufmännische Ausbildung (EFZ),
gilt jetzt der Median dieser Ausbildung: rund 80'000 Franken. Der Titel
zählt nicht als Forderung, der Anzeigetext schon.

## AutoApplication 1.2.52

### Behoben

- **Anzeigen ohne JobPosting liessen sich nicht neu laden.** Manche Seiten
bei JobScout24 liefern den maschinenlesbaren Block nicht mehr. «Daten neu
aus dem Internet holen» brach darum mit «Die Anzeige liess sich bei
JobScout24 nicht lesen» ab. Jetzt liest die App den sichtbaren Text: Titel,
Firma, PLZ, Ort, Pensum, Datum, Beschreibung und Kontakt.
- **«Ähnliche Stellen» am Seitenende wurden mitgelesen.** Die Anzeigen der
Nachbarn brachten fremde Adressen und Kontakte ins Inserat. Dieser Teil der
Seite fällt jetzt weg.

## AutoApplication 1.2.51

### Behoben

- **Ein Titel wurde als Ortschaft gelesen.** Stand im Text eine Zeile wie
«2026 PD Dr. …», wurde «PD Dr.» zum Ort und «2026» zur PLZ. Ein Titel ergibt
jetzt keinen Ort mehr: Strasse, PLZ, Ort und Kanton fallen weg, und die
Adressprüfung sucht alles neu.
- **Strasse und PLZ aus zwei Blöcken wurden gemischt.** Der Leser nahm die
erste Strasse und die erste PLZ der Seite, auch wenn sie zu zwei Firmen
gehörten. Jetzt zählen Strasse und PLZ nur, wenn sie im selben Block stehen.
- **Der Firmensitz stand als Arbeitsort in der Zeile.** Liegt der Sitz in
einer anderen Gemeinde als die Stelle, gehören seine Strasse und PLZ nicht
zur Stelle. «Wassermatte 3, 6210 Sursee» bei einer Stelle in Altstätten ergab
den Kanton LU statt SG; künftig bleiben Strasse und PLZ leer und die
Adressprüfung findet 9450 Altstätten (SG).
- **«Halbleiter» machte eine Führungskraft.** Das Material enthält «Leiter»,
und «Leiterin Human Resources» stand als Kontaktperson im Rohtext.
«Mitarbeiter 3D Messen» zeigte darum CHF 125'000 statt 75'000. Ein Material
ist kein Leiter, und Leitungswörter in der Beschreibung zählen nicht mehr:
Die Leitung einer Stelle muss im Titel stehen.
- **«Montage» plus «leit» ergab einen Montageleiter.** «Gleitzeit» und
«angeleitet» trafen das Leitungswort, «FertigungsmitarbeiterIn Reinraum» galt
als technische Fachkraft (CHF 90'000 statt 75'000).
- **Zwei Namen im Titel hingen am längeren Namen.** «Recyclist/in oder
Rohstoffaufbereiter/in» nahm «Rohstoffaufbereiter» (Gruppe 31,
CHF 90'000). Nennt der Titel zwei Berufe mit «oder», gilt jetzt der tiefere
Median (CHF 60'000).

## AutoApplication 1.2.50

### Neu

- **Entwickleroptionen für fehlerhafte Angaben.** Fünf schnelle Klicks auf
das Logo oben links schalten die Optionen ein; fünf weitere schalten sie
wieder aus. Danach zeigt der Rechtsklick auf eine Stelle im Reiter
«Stellen» das Untermenü «Entwickler». Normale Benutzer sehen das Menü
nicht, und das Logo trägt keinen Hinweis darauf.
- **«Adressen prüfen» legt einen fertigen Text in die Zwischenablage.** Er
beginnt mit der Anweisung an die KI und nennt darunter jede gewählte Stelle
mit Adresse, Kanton, Distanz, Pensum, Link zum Inserat und Beschreibung.
Der Text wird direkt im KI-Chat eingefügt. Mit Ctrl-Klick lassen sich
mehrere Zeilen auf einmal schicken.
- **«Gehalt prüfen» macht dasselbe für den Lohn.** Zusätzlich steht bei jeder
Stelle der Lohn, den die Software errechnet. Fehlt ein Betrag, bleibt die
Zeile weg.

## AutoApplication 1.2.49

### Neu

- **Die Kachel «Neue Stellen» zählt den ganzen Tag.** Bisher zeigte sie nur
die Funde des letzten Laufs. Ein zweiter Lauf am selben Tag setzte die Zahl
zurück. Jetzt zählen alle Läufe des Tages zusammen: drei Stellen um 1 Uhr,
zwei weitere um 6 Uhr ergeben fünf. Am ersten Lauf eines neuen Tages beginnt
die Zahl wieder bei 0.
- **Der Punkt «Neu» zeigt dieselben Stellen.** Die Liste folgt der Kachel,
auch über mehrere Läufe. Für den Tag zählt die eigene Uhrzeit: Ein Fund um
00:30 Uhr gehört schon zum neuen Tag.

### Behoben

- **Die Kachel füllte sich erst nach dem Lauf.** Sie zählt jetzt mit jedem
Fund nach, im Takt von gut einer Sekunde. Das gilt für die Suche von Hand
und für den Tageslauf.

## AutoApplication 1.2.48

### Behoben

- **Das «G» fehlte trotz klarer Lohnfrage.** Stand einmal «nein» als
  KI-Befund in der Zeile, blieb das «G» weg – auch bei «Bitte die
  Gehaltsvorstellung angeben». Ein klares Verlangen im Inserat gilt jetzt
  immer; es braucht ein Wort wie «Gehaltsvorstellung» und eine Aufforderung
  («bitte», «angeben», «erwarten») im selben Satz. Eine blosse Nennung wie
  «Gehaltsvorstellung: CHF 90'000» zählt nicht, dort entscheidet weiter die
  KI.
- **Alte «nein»-Zeilen werden beim Start berichtigt.** Steht ein klares
  Verlangen im Inserat, setzt die App den Befund auf «ja». So geben
  Stellenliste, Brief und Vorschau dieselbe Antwort. Auch ein neuer Befund
  wird gleich richtig gespeichert.
- **Die KI liest beim Abruf das ganze Inserat.** Sie sah bisher nur
  Beschreibung und Titel. Jetzt liest sie auch Stichworte und Rohdatensatz,
  damit sie ein Verlangen nicht übersieht.
- **Der Haken setzt den Lohnsatz auch ohne Frage im Inserat ein.** Der Satz
  liegt jetzt immer bereit, wenn ein belegter Median vorliegt. Wer den Haken
  setzt, sieht «Meine Lohnvorstellung liegt bei CHF …» sofort im Brief rechts.
  Fehlt der Lohnwert, bleibt der Entwurf weiterhin gesperrt.

## AutoApplication 1.2.47

### Neu

- **Die KI beantwortet die Lohnfrage beim Abruf.** Für jede neue Anzeige
  fragt die App einmal: Verlangt das Inserat eine Gehaltsvorstellung, eine
  Lohnvorstellung oder einen Gehaltswunsch? «Ja» gibt das «G» in der
  Stellenliste und den Lohnsatz im Brief, «nein» lässt beides weg. Ohne KI
  oder bei einem Fehler entscheidet die Wortprüfung im Anzeigentext.
- **Der Haken «Lohnvorstellung im Anschreiben erwähnen» ist immer bedienbar.**
  Daneben steht der berechnete Lohnwert. Ist der Haken gesetzt und das Feld
  leer, entsteht kein Entwurf: Ein Hinweis nennt den Grund und bietet an, den
  Haken zu entfernen. Das gilt auch für «E-Mail vorbereiten» in der
  Stellenliste.

### Behoben

- **«Gehaltswünsche bitte angeben» galt nicht als Lohnfrage.** Der Umlaut im
  Plural passte nicht ins Muster. Jetzt zählen «Gehaltswünsche»,
  «Gehaltswuensche», «Lohnwünsche», «Lohnwunsch» und «Wunschgehalt» ebenso
  wie «Angabe des Lohns».
- **«Mitarbeiter/in Einkauf» hatte keinen Betrag.** Der Titel passte zu keiner
  Zeile der Liste. Die Berufsliste führt Einkaufsassistent, Einkaufsdisponent
  und Einkaufskoordinator in Gruppe 33; dort steht die Stelle jetzt.

## AutoApplication 1.2.46

### Neu

- **Berufsgruppe aus der Berufsliste des SGB.** Die App ordnet jede Stelle
  über den Titel einer Berufsgruppe zu. Grundlage sind die 7'632 Berufe der
  Liste mit ihrem Stammcode. Die Zeile «Berufsgruppe der Stelle» nennt
  Gruppe und Beleg, die Lohnvorstellung im Brief nennt ihn ebenfalls. Passt
  kein Beruf, bleibt der Betrag weg.
- **Zwei Mediane, der tiefere zählt.** Der Betrag ist der Median der
  Berufsgruppe oder der Median nach Ausbildung, je nachdem, welcher tiefer
  liegt. So liegt Speditionskaufmann EFZ bei CHF 90'000 statt bei CHF 120'000.
  Bei Führungskräften zählt nur die Stelle.
- **Die Breite der Gruppe steht dabei.** Der Lohnhinweis sagt, wie viele
  Berufe die Gruppe führt. Damit liest niemand den Gruppenmedian als Lohn des
  eigenen Berufs.
- **Lohnvorstellung nur auf Frage.** Fragt das Inserat nicht nach dem Lohn,
  fehlt der Satz im Brief. Die Vorschau des Entwurfs sagt in einer eigenen
  Zeile, ob der Lohnsatz im Brief steht, und nennt sonst den Grund.
- **Haken «Lohnvorstellung im Anschreiben erwähnen».** Er schaltet den Satz
  je Fall ein und aus. Er ist angehakt, wenn der Satz im Brief steht, und nur
  bedienbar, wenn ein Satz bereitsteht. Löschen oder Einfügen von Hand im
  Brief ändert Haken und Zeile mit.

## AutoApplication 1.2.45

### Behoben

- **«Leiterplatten» ist keine Leitung.** Der Titel «Produktionsmitarbeiter –
  Bestückung und Löten von Leiterplatten» galt über das Wort «Leiter» in
  «Leiterplatten» als Führungskraft und zeigte CHF 120'000. Jetzt zählt er
  als Produktionsarbeit (Gruppe 8) und zeigt CHF 70'000 (Kanton SG).
  «Leiter Leiterplattenfertigung» bleibt eine Führungskraft.
- **Betriebsmitarbeiter zählt zur Hilfsarbeit.** Die Berufsliste des SGB
  führt «Betriebsarbeiter» (47101048), «Fabrikangestellter» (47101122) und
  «Betriebsgehilfe» (47101037) in Gruppe 93, den Hilfskräften bei der
  Herstellung von Waren. «Betriebsmitarbeiterin Elektronikfertigung
  (Löterfahrung)» zeigt darum CHF 60'000 (Kanton SG) statt gar keinem Betrag.

## AutoApplication 1.2.44

### Neu

- **Vier weitere Untergruppen aus Tabelle T17.** Die App zählt jetzt
  dreizehn Untergruppen statt neun. Neu sind Führungskräfte im
  kaufmännischen Bereich (12), Betriebswirte (24), Berufe im Bereich
  personenbezogener Dienstleistungen (51) und Verkaufskräfte (52).
  Verkaufs-, Marketing-, Personal- und Administrationsleiter zeigt die
  Spalte mit CHF 130'000 statt CHF 90'000, Gastronomieberater mit
  CHF 120'000 statt CHF 70'000, Kantinenangestellte, Barkeeper und
  Hauswirtschaftsleitung mit CHF 60'000, Kioskleiter und Kioskverkäufer
  mit CHF 60'000 statt CHF 130'000 und CHF 70'000.

### Behoben

- **Ohne belegte Berufsgruppe gibt es keinen Betrag.** Passte kein Stichwort
  der Berufsliste, nahm die App früher die Auffanggruppe Technik und zeigte
  CHF 100'000. Diese Zahl war geschätzt. Jetzt zeigt die Spalte «Lohn» «–»,
  die Lohnvorstellung nennt den Grund statt einer Zahl, und die Zeile
  «Berufsgruppe der Stelle» sagt «nicht belegt». Der Vergleich mit einem
  Betrag im Inserat entfällt.
- **Küche und Gastronomie folgen der Berufsliste des SGB.** «Kantinenleiter»
  und «Hotelchef» galten als Führungskraft (CHF 130'000) oder Dienstleistung
  (CHF 70'000); «Küchenchef» galt als Technik (CHF 100'000), «Chefkoch» als
  Dienstleistung (CHF 70'000). Die Liste führt diese Stellen mit eigener
  Zeile: Küchenchef und Chefkoch in 34 (CHF 90'000), Kantinen-, Restaurant-,
  Hotel- und Gastroleitung in 14 (CHF 90'000).
- **Weitere Leitungstitel folgen der Berufsliste.** Jeder Titel hatte bisher
  über «leiter» die Gruppe 1 und CHF 130'000. Jetzt gilt die belegte Zeile:
  Leiter IT, Leiter Technik und Leiter Haustechnik in 13 (CHF 120'000),
  Leiter Verpflegung in 14 (CHF 90'000), Leiter Lager in 4 (CHF 80'000),
  Leiter Unterhalt in 31 (CHF 100'000), Leiter Hauswirtschaft in 51
  (CHF 60'000).
- **Die getrennte Wortform zählt wie die zusammengesetzte.** «Leiter
  Kantine» ist «Kantinenleiter», «Leiter Lager» ist «Lagerchef». Das
  Fachwort muss aber ein eigenes Wort sein: «Antiquitätenrestaurateur»
  bleibt Handwerk. Eine Projektleitung führt kein Fachgebiet
  («IT-Projektleiter» bleibt 25), eine Team-, Schicht- oder Gruppenleitung
  bleibt bei den Fachkräften (31).

## AutoApplication 1.2.43

### Behoben

- **Heim-, Schul- und Spitexleitung zählen als Führungskräfte in
  spezialisierten Dienstleistungen (13).** Diese Titel fielen über «leiter»
  auf Gruppe 1 (CHF 130'000). Die Berufsliste des SGB führt «Heimleiter»,
  «Altersheimleiter», «Wohnheimleiter», «Schulleiter», «Schuldirektor»,
  «Rektor» und «Spitexleiter» in Gruppe 13. Die Spalte zeigt jetzt CHF
  120'000 statt 130'000. Wohnheim- und Altersheimleitung, Schuldirektion und
  Rektorat zählen gleich.
- **Die Pflegedienstleitung zählt zu den Gesundheitsberufen (22).** Sie fiel
  über «leiter» auf Gruppe 1 und über «pflege» auf Dienstleistung (CHF
  70'000). Die Berufsliste des SGB und Obsan führen «Pflegedienstleiter» als
  22 211. Die Spalte zeigt jetzt CHF 100'000, das Lohnfenster CHF 110'000 -
  gleich wie der Durchschnitt von jobs.ch.
- **Das Leitungswort zählt auch getrennt.** «Leiter Heim», «Leiter Schule»
  und «Leiterin Pflegedienst» fielen weiter auf Gruppe 1, weil nur
  «Heimleiter» und «Schulleiter» ein Stichwort trafen. Jetzt genügt ein
  Leitungswort zusammen mit dem Fachwort. Eine Assistenz führt nichts:
  «Assistenz der Schulleitung» bleibt Büro und Verwaltung.
- **Ohne Wert wird nicht aufgerundet.** Stand im Feld «Gehalt (aufrunden
  auf)» kein Wert, rundete das Programm auf CHF 10'000 auf. Jetzt bleibt der
  Jahreslohn genau: Verkäufer, Median CHF 5'136 im Monat, ergibt CHF 66'768
  statt CHF 70'000. Das Feld startet leer; ein eingetragener Wert gilt
  weiter. Die Zeilen «Grundlage» und «Aufrundung» nennen in diesem Fall
  «keine Aufrundung».

## AutoApplication 1.2.42

### Behoben

- **Die Kita-Leitung zählt als Führungskraft in spezialisierten
  Dienstleistungen.** «Kitaleiterin» enthielt «leiter» und fiel damit auf die
  Gruppe 1 der Führungskräfte: CHF 130'000 im Kanton St. Gallen. Der CH-ISCO-
  Code 1341 «Führungskräfte in der Erbringung von Dienstleistungen der
  Kinderbetreuung» liegt in der Untergruppe 13. Die Spalte «Lohn» zeigt jetzt
  CHF 120'000. Gruppe 14 «Führungskräfte in Hotels, Restaurants, Handel und
  sonst. Dienstleistungen» nennt CHF 6'723 im Monat und trifft die
  Stadt-Zürich-Studie (CHF 90'447) nur zufällig: Mit dem Faktor der Region
  Zürich ergäbe sie CHF 100'000. Darum bleibt es bei 13.
- **Die Zeile «Grundlage» nennt die Gruppe mit dem Namen aus T17.** Gruppe 13
  hiess «Kader in Produktion und Technik». Das passte nicht zu einer
  Kita-Leitung. Jetzt heisst sie «Führungskräfte in Produktion und
  spezialisierten Dienstleistungen».
- **Die Fachfrau Betreuung (FaBe) zählt als Betreuungsberuf.** Sie fiel auf die
  Auffanggruppe Technik und zeigte CHF 100'000. Der CH-ISCO-Code 53 222 liegt
  in der Untergruppe 53; die Tabelle T17 nennt CHF 5'629 im Monat. Die Spalte
  zeigt jetzt CHF 70'000. Der Fachmann Betreuung und «FaBe» zählen gleich.
- **Sozialpädagoginnen zählen als soziale Fachkräfte.** Sie fielen auf die
  Auffanggruppe Technik und zeigten CHF 100'000. Die Untergruppe 34 nennt
  CHF 7'078 im Monat; die Spalte zeigt jetzt CHF 90'000.

## AutoApplication 1.2.41

### Behoben

- **Die Fachfrau Gesundheit zählt als Assistenzberuf.** Sie fiel mit
  CHF 90'000 auf die Auffanggruppe Technik. Das BFS führt sie unter dem Code
  32 210; die Untergruppe 32 «Assistenzberufe im Gesundheitswesen» nennt
  CHF 6'203 im Monat, das BFS für das Personal Sek. II CHF 5'900 (Obsan). Die
  Spalte «Lohn» zeigt jetzt CHF 80'000 statt CHF 90'000, im Fenster CHF
  90'000 statt CHF 100'000. Der Fachmann Gesundheit und «FaGe» zählen gleich.
- **Pflegeassistenz ist kein Büro.** «Pflegeassistentin» enthielt das Wort
  «assistent» und zählte als Büro und Verwaltung (CHF 80'000). Das BFS führt
  sie mit den Pflegehelfern unter 53 210 (Hauptgruppe 5). Die Spalte zeigt
  jetzt CHF 70'000; das BFS nennt für Pflegehelfer CHF 5'439 im Monat
  (CHF 70'707 im Jahr). Dasselbe gilt für die Assistentin Gesundheit und
  Soziales.
- **Ohne Geschlecht gilt der BFS-Totalwert.** Bisher rechnete das Programm mit
  dem Mittel der Frauen- und Männer-Mediane. Das weicht ab, wenn eine Gruppe
  ungleich besetzt ist: bei den Assistenzberufen im Gesundheitswesen 6'470
  statt 6'203. Jetzt gilt die Spalte «Total» aus den BFS-Tabellen PX und T17.
- **Die Aufrundung kommt aus den Einstellungen.** Der Ersatzwert von
  CHF 10'000 stand doppelt im Code. Jetzt liest das Programm ihn aus
  «Gehalt (aufrunden auf)». Eine geänderte Einstellung wirkt damit überall.

### Neu

- **Kein Lohn bei Lehrstellen, Praktika und Aushilfen.** Für solche Stellen
  erhebt das BFS keinen Medianlohn; die Entschädigung von Lernenden folgt den
  Branchenempfehlungen und liegt weit unter jeder Berufsgruppe. Bisher stand
  dort der Median der Hilfsarbeit (CHF 60'000). Jetzt bleibt die Spalte «Lohn»
  leer («–»), das Lohnfenster nennt den Grund, und das Anschreiben enthält
  keinen Satz zur Lohnvorstellung. Der Titel entscheidet: Wörter wie
  «Lernende», «Lehrstelle», «Praktikant», «Schnupperlehre» oder «Aushilfe»
  genügen.

## AutoApplication 1.2.40

### Behoben

- **Der Titel entscheidet die Berufsgruppe.** Bisher zählte auch die
  Beschreibung. Dort steht oft eine Kontaktperson: «Kontakt: Herr Muster,
  Produktionsleiter» machte so aus einem Maschinenführer einen
  Produktionsleiter – Gruppe 8 statt 13, in der Ostschweiz CHF 70'000 statt
  CHF 120'000. Jetzt zählt der Titel allein. Die Beschreibung entscheidet nur,
  wenn der Titel keinen Beruf nennt, und dann ohne die Sätze mit
  Kontaktangaben.
- **Fehlende Wörter ergänzt.** Aushilfe, Praktikant und Lernende fielen auf die
  Auffanggruppe 3 und zeigten CHF 90'000; jetzt Gruppe 9 mit CHF 60'000.
  Bauarbeiter, Metzger und Mechatroniker zählen als Handwerk (7, CHF 70'000),
  Kurier als Anlagen und Maschinen (8, CHF 70'000), Coiffeur und Detaillist als
  Dienstleistung und Verkauf (5, CHF 60'000). «Raumpflegerin» enthält
  «pflege» und galt als Verkauf; jetzt Reinigung (91, CHF 60'000).
- **Assistenten der Geschäftsleitung führen nichts.** «Geschäftsleit» im Titel
  machte sie zu Führungskräften (CHF 120'000). Sie zählen jetzt als Büro und
  Verwaltung (4, CHF 80'000).

### Neu

- **Untergruppe Gesundheitsberufe (22).** Pflegefachfrau und Pflegefachmann
  zählten als Dienstleistung (CHF 60'000). Die neue Untergruppe aus Tabelle
  T17 nennt CHF 8'000 im Monat; das BFS nennt für Pflegefachpersonal CHF
  7'719 (LSE 2024). Die Spalte «Lohn» zeigt jetzt CHF 100'000 in der
  Ostschweiz und CHF 110'000 in der Schweiz. Pflegehelfer bleiben bei Gruppe
  5. Die Zeile «Quelle Untergruppe» nennt die Gesundheitsberufe mit.

## AutoApplication 1.2.39

### Behoben

- **Die Ausbildung senkt den Betrag nicht mehr.** Bisher galt der tiefere von
  zwei Werten: der Median der Ausbildung aus dem Profil und der Median der
  Berufsgruppe der Stelle. Mit EFZ lag der erste Wert tief, weil er alle
  Berufe zusammenfasst. Ein Sachbearbeiter mit EFZ sah so CHF 85'000 statt
  CHF 110'000; ein Techniker mit EFZ ebenfalls CHF 85'000 statt CHF 110'000.
  Noch deutlicher wurde es ohne Ausbildungsangabe: Wer nichts eintrug, sah
  mehr als jemand mit EFZ.
- **Jetzt gilt der Median der Stelle.** Die Ausbildung deckelt ihn nur, wenn
  sie darüber liegt: Eine Reinigungskraft mit Universitätsabschluss bleibt bei
  CHF 60'000. Liegt sie darunter, bleibt der Median der Stelle. Die Zeile
  «Grundlage» nennt darum die Berufsgruppe der Stelle; bei einer höheren
  Ausbildung kommt «die Stelle liegt tiefer als …» dazu.
- **Das Fenster zeigt einen Betrag.** Die zweite Karte «Mit der Ausbildung der
  Stelle» ist weg, weil sie denselben Betrag ergab. Der Hinweis unter der
  Rechnung sagt jetzt, dass eine höhere Ausbildung nicht über die Stelle hebt
  und eine tiefere nichts senkt.

## AutoApplication 1.2.38

### Behoben

- **Teamleiter verdienen nicht mehr wie Produktionsleiter.** Technische
  Team-, Schicht- und Gruppenleiter zählten seit 1.2.37 als Kader in
  Produktion und Technik. Deren Median (CHF 9'594 im Monat) gilt für
  Produktionsleiter, nicht für Teamleiter. Jetzt zählen sie wie die
  technischen Fachkräfte, die sie führen (Median CHF 7'507). Beispiel
  Teamleiter Technik in der Ostschweiz: vorher CHF 115'000, jetzt CHF 90'000.
  Produktions-, Fertigungs- und Betriebsleiter bleiben bei CHF 115'000. Die
  Umfragen nennen für Teamleiter CHF 84'000 bis 105'000; mit CHF 95'000
  (Schweiz) liegt der Wert in dieser Spanne.

## AutoApplication 1.2.37

### Neu

- **Löhne nach BFS-Untergruppen.** Vier Berufe zählen jetzt nach der
  Untergruppe aus Tabelle T17 statt nach der weiten Hauptgruppe:
  - Kader im Handel und Gastgewerbe (14, Median 6'723): Filialleiter, Team-,
    Schicht- und Gruppenleiter im Verkauf und in der Gastronomie.
  - Kader in Produktion und Technik (13, 9'594): technische Team- und
    Schichtleiter.
  - Kaufmännische Fachkräfte (33, 7'900): Sachbearbeiter und Buchhalter.
  - Reinigung (91, 4'549): Reinigungskraft, Raumpflegerin, Hauswart.
  Die Hauptgruppe lag bei diesen Berufen zu hoch oder zu tief. Beispiel
  Filialleiter: vorher CHF 130'000, jetzt CHF 85'000. Beispiel Sachbearbeiter:
  vorher CHF 85'000, jetzt CHF 105'000. Die neue Zeile «Quelle Untergruppe»
  steht im Lohnfenster. `packaging/make_salary.py` liest T17 mit, prüft die
  Werte und nimmt den Stand über `--stand-sub` entgegen.
- **Lohn der Stelle im Fenster.** Das Lohnfenster nennt in einer eigenen Zeile
  den Betrag aus der Spalte **Lohn** und sagt, warum er von den Beträgen oben
  abweicht: Die Spalte rechnet ohne Profil und rundet auf die nächste Stufe,
  die Beträge oben rechnen mit dem Profil und runden auf.

### Behoben

- **Das Alter gibt keinen Zuschlag mehr.** Für die Jahrgänge 30 bis 64
  rechnete das Programm bis zu 9 Prozent auf den Median. Damit zählte das
  Alter doppelt, weil die BFS-Mediane schon alle Altersgruppen enthalten. Das
  Alter wirkt jetzt nur noch als Abschlag für junge (bis 29) und ältere
  Bewerbungen (über 64). Die Zeile heisst dann «Altersband 40–49 (kein
  Zuschlag)». Ein Kaufmann EFZ in der Ostschweiz sieht so CHF 85'000 statt
  CHF 95'000.
- **Die Spalte «Lohn» rundet nicht mehr auf.** Sie zeigt die nächste Stufe
  statt der nächsten höheren. Eine Schätzung soll nicht über dem Median
  liegen. Ein Lagermitarbeiter steht damit bei CHF 70'000 statt CHF 100'000.
- **Lager- und Logistikberufe zählen zu den Anlagen- und Maschinenberufen.**
  «Lager», «Logistik» und «Kommissionier» standen nicht in der Liste; solche
  Stellen landeten in der Technik und zeigten darum zu viel.

## AutoApplication 1.2.36

### Neu

- **Skript für die Lohn-Tabellen.** Das neue Skript
  `packaging/make_salary.py` baut die Lohn-Tabellen in `core/salary.py` aus
  den BFS-Dateien. Bisher trug man die Zahlen der nächsten Erhebung von Hand
  ein. Das Skript liest die beiden STAT-TAB-Tabellen (PX) und die
  Alters-Tabelle T9_b (Excel), schreibt die fünf Tabellen und das
  Erhebungsjahr und erneuert die Quellenangaben. Es prüft die Spalten von
  T9_b am Gesamtmedian der PX-Datei und bricht bei Unstimmigkeiten ab. Mit
  `--check` meldet es nur, ob die Datei zu den BFS-Daten passt.
- **Gleiche Zahlen wie bisher.** Ein Lauf mit den Daten von 2024 ändert
  keinen Wert. Eine kleine Formatänderung betrifft nur den Umbruch der drei
  Quellenzeilen.

## AutoApplication 1.2.35

### Behoben

- **Das Lohnfenster passt auf kleine Bildschirme.** Der Inhalt war über 1000
  Pixel hoch und wurde unten abgeschnitten. Jetzt lässt sich der Inhalt rollen,
  und der Knopf «Close» bleibt sichtbar. Die Höhe folgt dem Inhalt, endet aber
  80 Pixel vor dem Bildschirmrand (mindestens 420 Pixel). Auf einem grossen
  Bildschirm steht weiter alles ohne Rollen da.
- **Die Zeile «Quellenangabe» ist weg.** Sie nannte dasselbe wie
  «Datengrundlage». Die drei Quellenzeilen je Tabelle bleiben. Der Hinweis
  «OPEN-BY, Quellenangabe Pflicht» steht am Ende von «Datengrundlage».

## AutoApplication 1.2.34

### Neu

- **Spalte «Lohn» und Mindestlohn.** Die Stellenliste hat eine neue Spalte
  **Lohn**. Sie nennt den errechneten Jahreslohn jeder Stelle und lässt sich
  sortieren. Die Auswahl **Lohn: alle** über der Liste blendet alle Stellen
  unter einer Grenze aus (CHF 60'000 bis 120'000). Die Wahl bleibt für den
  nächsten Start erhalten.
- **Tests fürs Lohnfenster.** Zwei neue Qt-Tests prüfen das Fenster ohne
  Bildschirm: die Schritte der Rechnung mit einer Spalte je Betrag und die
  Angaben, die den Betrag bestimmen.

### Geändert

- **Die Lohnvorstellung nutzt die BFS-Löhne 2024.** Alle Tabellen kommen jetzt
  aus der Lohnstrukturerhebung 2024 des Bundesamts für Statistik
  (Gesamtmedian 7'024 Franken). Bisher galten die Löhne von 2022. Beispiel:
  EFZ, Mann, 40–49 → Median CHF 7'231 → mal 13 = CHF 94'003 → Jahreslohn
  CHF 100'000 → Monatslohn CHF 7'692.
- **Quellenangabe bei jeder Tabelle.** Das Lohnfenster nennt zu jeder Tabelle
  die BFS-Tabelle und den Stand: Berufsgruppe (px-x-0304010000_205),
  Ausbildung und Region (px-x-0304010000_202) und Altersband (T9_b). Dazu die
  Angabe «OPEN-BY – Quellenangabe Pflicht». Die Zahlen sind gelesen, nicht
  geschätzt.
- **Das Lohnfenster zeigt das Pensum der Stelle.** Schreibt die Anzeige
  «80–100 %», gilt der Betrag weiter für 100 %. Eine eigene Zeile nennt den
  Monatslohn bei diesem Pensum. Der Satz im Anschreiben nennt ihn ebenfalls und
  sagt, dass der Betrag für ein volles Pensum gilt.
- **Hinweis zur Aufrundung.** Macht die Aufrundung mehr als die halbe Stufe
  aus, nennt das Lohnfenster den Betrag des Zuschlags und schlägt eine kleinere
  Stufe vor. So bleibt die Vorstellung nahe am Median.
- **Sechs Altersbänder.** Statt zwei Bändern gibt es sechs: unter 20, 20–29,
  30–39, 40–49, 50–64 und über 64. Jedes Band hat seinen eigenen Median.

## AutoApplication 1.2.33

### Geändert

- **Die Lohnvorstellung rechnet mit 13 Monatslöhnen.** Bisher galt der Median
  mal 12, und der Monatslohn lag darunter. Jetzt gilt: Median mal 13, dann
  aufrunden auf die Schrittweite aus **Persönliches → Gehalt (aufrunden auf)**.
  Das ist der Jahreslohn inklusive 13. Monatslohn. Der Monatslohn ist dieser
  Jahreslohn geteilt durch 13. Wegen der Aufrundung liegt er leicht über dem
  Median. Beispiel: Median CHF 5'815 → mal 13 = CHF 75'595 → Jahreslohn
  CHF 80'000 → Monatslohn CHF 6'154.
- **Das Lohnfenster zeigt die neue Rechnung.** Die Zeile heisst «x 13 Monate».
  Darunter stehen der Jahreslohn inkl. 13. Monatslohn und der Monatslohn
  (Jahreslohn : 13). Der Satz im Anschreiben nennt weiter den Jahreslohn.

## AutoApplication 1.2.32

### Behoben

- **Der Lauf wiederholt bekannte Stellen nicht mehr.** War eine Zeile schon
  fertig, hing der nächste Lauf trotzdem an ihr: Netz und KI wurden für Titel,
  Adresse und Kontakt erneut gefragt. Damit dauerte jeder Lauf so lange wie
  der erste. Jetzt überspringt der Lauf jede fertige Zeile. Fertig heisst:
  Status gesetzt, Formular geprüft, Ansprechperson und E-Mail gefunden, PLZ,
  Ort, Strasse und Arbeitsweg vorhanden. Die Zahlen des Laufs bleiben gleich.
- **Eine vergebliche Kontaktsuche wird nicht jeden Lauf wiederholt.** Fehlt
  eine Angabe, sucht das Programm erst nach sieben Tagen wieder danach. Die
  Knöpfe «Neu laden» und «Alle Adressen vervollständigen» suchen sofort.
- **Der Arbeitsweg bleibt stehen.** Meldet eine Anzeige beim Neuladen keinen
  Arbeitsweg, behält die Stelle ihren gespeicherten Wert. Bisher wurde die
  Zahl leer, und die Stelle musste den Weg neu rechnen.

### Tipp

- **Doppelklick auf «Jetzt Stellen neu suchen» prüft weiter alles.** Er
  ignoriert die fertigen Zeilen und liest jede Anzeige erneut.

## AutoApplication 1.2.31

### Neu

- **Statusfenster bei der Stellensuche.** Ein Klick auf «Jetzt Stellen neu
  suchen» öffnet ein Fenster und nennt jeden Schritt: Portalabruf, «Anzeige 3
  von 19: … bei …», Handelsregister (LINDAS), Adresse und PLZ, Formular,
  Ablauf und AutoBewerbung. So sieht man, dass das Programm arbeitet.
- **Abbrechen.** Der Knopf im Fenster beendet die Suche beim nächsten
  Schritt. Die laufende Anfrage an das Portal endet zuerst. Das Ergebnis
  heisst dann «Abgebrochen».
- **Das Fenster bleibt offen, bis der Lauf durch ist.** Ein zweiter Klick auf
  den Knopf hebt nur das offene Fenster hervor.

### Behoben

- **Kein zweiter Abruf der Anzeige.** Nach dem Portalabruf holte das
  Programm die jobscout24-Anzeige noch einmal – beim Neuladen und im
  Suchlauf. Jetzt gilt die schon geladene Seite. Der Zweitabruf konnte als
  «nicht mehr vorhanden» zurückkommen; dann verschwand die Stelle aus der
  Liste, und das «F» blieb leer.
- **«F» nach dem Neuladen.** «Daten neu aus dem Internet holen» prüft das
  Formular jetzt erneut. Die Stelle behält das «F».

## AutoApplication 1.2.30

### Behoben

- **Knopf «Bewerben» zählt als Formular.** Auf jobscout24 steht die
  Bewerbung nur als Knopf ohne Link da. Bisher blieb die Spalte «F» leer.
  Jetzt gilt die Stelle als «Formular vorhanden».
- **Der Fliesstext zählt nicht.** Nur die Beschriftung des Knopfes wird
  geprüft. «Bewerbungen per E-Mail» im Text ist kein Formular, und ein Knopf
  «Anmelden» auch nicht.
- **Bewerbung per E-Mail bleibt ohne «F».** Verlangt die Seite die Bewerbung
  ausdrücklich per E-Mail, bleibt das Formular aus.
- **Alte Zeilen werden neu geprüft.** Beim ersten Start nach dem Update
  prüft das Programm alle Stellen ohne Formular noch einmal.

## AutoApplication 1.2.29

### Behoben

- **Eine Ortschaft statt einer Liste.** Nennt eine Anzeige mehrere Standorte
  («9006 Horgen / Lyss / Rotkreuz / St. Gallen»), prüft das Programm die PLZ
  gegen jeden Ort. Der passende Ort bleibt stehen, und zwar als einziger.
- **Postfach-PLZ.** Kennt das amtliche Verzeichnis die PLZ nicht (9006 ist
  eine Postfach-PLZ), belegt die Strasse den Ort. «Rorschacher Strasse 154»
  gibt es nur in St. Gallen; daraus wird «9000 St. Gallen».
- **Kein geratener Ort.** Belegt keine Quelle einen Ort, bleibt die Spalte
  «Ort» leer. PLZ, Strasse und der alte Arbeitsweg fallen weg.
- **Kanton und Arbeitsweg folgen der neuen Adresse.**

## AutoApplication 1.2.28

### Behoben

- **Keine gemischten Adressen mehr.** Passt eine PLZ nicht zum Ort der
  Stelle, fallen PLZ und Strasse weg. Der Ort bleibt, die PLZ wird zum Ort
  neu gesucht. Ein Eintrag des Jobvermittlers (etwa «8400 Winterthur») wird
  nie mit dem Ort der Stelle («9435 Heerbrugg») gemischt. Der Kanton kommt
  nur noch aus der geprüften PLZ.
- **Schreibfehler im Ort.** «Rapperswi-Jona» ergibt jetzt die PLZ 8645 und
  die amtliche Schreibweise «Rapperswil-Jona».
- **Arbeitsweg folgt der Adresse.** Wird Strasse, PLZ oder Ort korrigiert,
  rechnet das Programm den Weg neu. Bisher blieb ein alter Wert stehen.
- **Arbeitsweg ohne eigene Koordinaten.** Fehlen bei der eigenen Adresse
  Breiten- und Längengrad, gilt der Mittelpunkt der eigenen PLZ. Vorher
  blieb die Spalte «Weg» ganz leer.

## AutoApplication 1.2.27

### Neu

- **Claude von Anthropic als KI.** Unter Einstellungen → KI & Automatisierung
  steht neu «Anthropic (Claude)» als Anbieter. Adresse und Vorschlagsmodell
  werden automatisch gesetzt. «Verbindung prüfen» holt die Modelle, die der
  Schlüssel nutzen kann.

### Geändert

- **Schlüssel für Claude.** Der Schlüssel lässt sich im Feld «Schlüssel» oder
  über die Umgebungsvariable `ANTHROPIC_API_KEY` bereitstellen.
- **Feld «Adresse der Schnittstelle».** Die Beschriftung passt jetzt zu allen
  Anbietern.

## AutoApplication 1.2.26

### Geändert

- **Titel in Mail und Anschreiben.** Gendermarken wie «(m/w/d)», «(alle)»
  und «(all genders)» sowie das Pensum wie «80-100 %» fallen weg. Es bleibt
  die Berufsbezeichnung in der gewählten Form: «Speditionskaufmann» oder
  «Speditionskauffrau» gemäss Einstellung unter Persönliches → Geschlecht.
  Der volle Titel bleibt in der Stellenliste gespeichert.
- **Ausbildung im Brief.** Eine nicht abgeschlossene Ausbildung nennt der
  Brief nicht mehr. Eine abgeschlossene Ausbildung steht als kurzer Satz:
  «Meine Lehre als … habe ich abgeschlossen.» Mehrere Ausbildungen werden
  sauber aufgezählt.
- **Bezug auf eine geforderte kaufmännische Ausbildung.** Fordert die Anzeige
  eine kaufmännische Ausbildung, steht im Brief: «Die geforderte
  kaufmännische Ausbildung bringe ich mit – meine Lehre als …». Erkannt wird
  das über die Anforderungserkennung der Bewerbungsreife, nicht über einzelne
  Wörter im Anzeigentext.

## AutoApplication 1.2.25

### Behoben

- **Ausbildung im Brief.** Der Brief behauptete, eine kaufmännische Ausbildung
  sei nicht abgeschlossen, auch wenn im Werdegang eine Ausbildung markiert und
  als abgeschlossen gekennzeichnet war. Der Brief nennt jetzt die Ausbildung
  aus dem Werdegang:
  - abgeschlossen: «Meine Ausbildung als … habe ich abgeschlossen.»
  - offen: «Meine Ausbildung als … habe ich begonnen, aber nicht abgeschlossen; …»
  - keine Ausbildung: die bisherige Ausbildungsbereitschaft.
- **Neuer Platzhalter `{ausbildung}`.** Er liefert immer den ganzen Satz und
  steht in allen Standardvorlagen an der Stelle der festen Sätze. Eigene
  Vorlagen mit dem alten Satz werden automatisch umgestellt.

## AutoApplication 1.2.24

### Geändert

- **Markierte Zeilen mit dunkler Schrift.** Im hellen Farbschema war die
  Schrift einer markierten Zeile weiss und auf dem hellblauen Grund kaum zu
  lesen. Sie ist jetzt in allen Tabellen dunkel: Stellen, Bewerbungen,
  Protokoll, Statistik und Werdegang.
- **Lesbare Farben im hellen Farbschema.** Die Trefferquote war blass und ist
  jetzt dunkelgrün bis dunkelrot. Die Bedingungen im Fenster «AutoBewerbung»
  waren hellgrün und hellrot; sie sind jetzt dunkelgrün und dunkelrot. Die
  blasse Quote in der Statistik ist dunkler.
- **Gesperrter blauer Knopf.** Der Text war auf dem hellen Blau schwer zu
  lesen. Er ist jetzt dunkler.
- **Spalte «Datum» in der Stellenliste.** Sie ist breiter, damit das Jahr
  nicht abgeschnitten wird.

## AutoApplication 1.2.23

### Geändert

- **Keine Häkchen-Spalte mehr in der Stellenliste.** Die Zeilen werden mit
  Ctrl-Klick markiert. «Ignorieren» und «Als Jobvermittler eintragen» nehmen
  alle markierten Zeilen.
- **«Alle Filter entfernen» im Filtermenü.** Der durchgestrichene Trichter
  ganz links ist mit der Häkchen-Spalte entfallen. Die Sammelaktion steht
  jetzt unten in jedem Filtermenü.

## AutoApplication 1.2.22

### Neu

- **Ansicht mit hellem Farbschema.** Unter Einstellungen → Ansicht wählen Sie
  «Dunkel» (bisher) oder «Hell». Die Wahl gilt sofort und beim nächsten Start
  wieder. Auch die Farben der Bewerbungen passen sich an.
- **Zwei Kästchen im Werdegang.** Die Spalten «Ausbildung» und «Abgeschlossen»
  stehen hinter «Kernaufgaben». Die Jobbezeichnung der markierten Stationen
  ergibt Ihre Ausbildung; eine offene Ausbildung erhält den Zusatz «(nicht
  abgeschlossen)». Das Textfeld «Ausbildung» in den Einstellungen fällt weg.
- **Mehrere Zeilen markieren.** Mit Ctrl-Klick wählen Sie mehrere Stellen. Sie
  gelten wie angehakt: «Ignorieren» und «Als Jobvermittler eintragen» nehmen
  alle markierten Zeilen.

### Geändert

- **Rechtsklick auf eine Stelle.** Oben steht fett «Stelle öffnen», danach
  «E-Mail vorbereiten», «Gehalt …» und «Route anzeigen …». Darunter folgen
  «Als Jobvermittler eintragen», «Ignorieren» und zuletzt «Daten neu aus dem
  Internet holen».
- **Rechtsklick auf «AutoBewerbung».** Ein Menü schaltet die Automatik global
  ein oder aus. Der Haken zeigt den Stand der Einstellungen.

## AutoApplication 1.2.21

### Geändert

- **Kein «Gefragt sind unter anderem:» mehr.** Auch Sätze mit «Sie …» oder
  «wir …» ergeben jetzt normalen Fliesstext: «Die Anzeige nennt Aufgaben, die
  ich aus meinen bisherigen Stellen kenne.» Die rohe Aufzählung der Anzeige
  fällt weg.
- **Bezug zu den eigenen Fähigkeiten.** Nach dem Anforderungssatz folgen zwei
  Sätze: «Meine Stärken in A, B und C habe ich dort täglich gebraucht.» und
  «So kann ich die Erwartungen der Stelle von Anfang an erfüllen.» Die
  Fähigkeiten kommen aus dem Profil.
- **Stichworte aus dem Profil.** Sie werden zu «Für die Stelle wichtig sind A
  und B.» Früher hiess es «Für die Stelle zählen unter anderem …».
- **Komma vor «und», «sowie» und «oder» fällt weg.**

## AutoApplication 1.2.20

### Neu

- **Gehalts-Fenster mit zwei Beträgen.** Oben stehen zwei Karten: «Mit Ihrer
  Ausbildung» und «Mit der Ausbildung der Stelle». Die zweite Karte zeigt, was
  Sie fordern könnten, wenn Sie die Ausbildung hätten, die die Anzeige
  verlangt. Darunter steht die Rechnung als Tabelle: Median, Grundlage, mal
  zwölf, Aufrundung, Jahreslohn und Monatslohn. Zuletzt folgen Geschlecht,
  Geburtsdatum, Aufrundung und Kanton.

### Geändert

- **Anforderungen im Anschreiben als Fliesstext.** Der Fähigkeiten-Absatz
  beginnt neu mit «Die Anforderungen Ihrer Ausschreibung kenne ich aus meinen
  früheren Stellen, soweit sie zu meinen damaligen Aufgaben gehörten.» Danach
  folgt ein Satz zur Anzeige, zum Beispiel «Die Anzeige wünscht sich eine
  aufgeweckte Persönlichkeit mit hoher sozialer Kompetenz …».
- **Keine Aufzählung und kein Doppelpunkt.** Stichworte aus dem Profil werden
  zu «Für die Stelle zählen unter anderem Erfahrung in der Logistik und gute
  Deutschkenntnisse.» Die KI schreibt zu jeder Anforderung einen Satz, wie
  sie erfüllt ist.
- **Alle 30 Vorlagen angepasst.** Sie tragen die Fassungsnummer 14. Nur
  «Nachfassen» bleibt unverändert.

## AutoApplication 1.2.19

### Behoben

- **Falsche Ansprechperson aus dem Firmennamen.** Bei «Stadler Rail AG» setzte
  die KI «Frau Stadler» ein, obwohl die Anzeige «Marina Schmid» nennt. Jetzt
  bleibt ein lokaler Fund mit Anrede oder Vornamen stehen; die KI ergänzt nur,
  wenn lokal nichts Brauchbares da ist.
- **Firmenname allein genügt nicht.** Heisst der Nachname wie die Firma, gilt
  er nur, wenn der Text «Frau …» oder «Herr …» ausdrücklich nennt.

## AutoApplication 1.2.18

### Behoben

- **Ortsfeld mit mehreren Standorten.** «Horgen / Lyss / St. Gallen» blieb
  als Liste im Ortsfeld. Jetzt gilt der Ort, der zur PLZ gehört: mit «9006»
  wird daraus «St. Gallen». Passt kein Teil zur PLZ, bleibt die Liste stehen.

## AutoApplication 1.2.17

### Behoben

- **Titelnormalisierung: Person und Fachrichtung.** «Verkauf Bahnspedition»
  wird zu «Mitarbeiter im Verkauf Bahnspedition» oder «Mitarbeiterin im
  Verkauf Bahnspedition». Die Präposition folgt dem Fachwort: «im Einkauf»,
  «in der Buchhaltung», «an der Kasse».
- **Person am Anfang mit Fachrichtung.** «Mitarbeiter Technischer Einkauf &
  Disposition» wird zu «Mitarbeiter im technischen Einkauf & Disposition» oder
  «Mitarbeiterin im technischen Einkauf & Disposition». Das Adjektiv bekommt
  die Dativ-Endung.
- **Genderschreibweisen ohne Einstellung «Geschlecht».** «Disponent /in
  Geothermie», «Disponent*in», «Disponent:in» und «DisponentIn» ergeben immer
  «Disponent» oder «Disponentin». Ohne Einstellung gilt die männliche Form;
  «Disponent/in» steht nicht mehr in Mail und Brief.
- **Schrägstrich führt ins Suchfeld.** «/» setzt den Cursor in das Suchfeld
  der Stellenliste. In einem Eingabefeld schreibt «/» ganz normal weiter.
- **Strasse aus der Klammer des Ortes.** «St. Gallen (Neumarkt 4)» setzt
  «Neumarkt 4» ins Adressfeld, bevor die Adressprüfung läuft. So ergänzt das
  Telefonbuch keine fremde Strasse. JobScout24 behält die Strasse schon beim
  Einlesen.

## AutoApplication 1.2.16

### Behoben

- **Der Knopf «AutoBewerbung» nimmt jetzt jede gespeicherte Stelle.** Bisher
  zählte nur eine neu gefundene Stelle mit dem Stand «passend». Jetzt reicht
  es, wenn die Stelle alle übrigen Bedingungen erfüllt: Trefferquote,
  Stichworte, Bewerbungsreife, keine Formularstelle, kein Jobvermittler,
  E-Mail-Adresse, noch keine Bewerbung und der Arbeitsweg.
- **Nur beworbene, ignorierte und archivierte Stellen fallen weg.** Das
  Fenster nennt die neue Bedingung auf der linken Seite.
- **Der normale Suchlauf bleibt wie bisher.** Er bereitet nur neue passende
  Stellen vor.

## AutoApplication 1.2.15

### Behoben

- **Falsches «G» bei Anzeigen ohne Aufforderung.** Die Wortprüfung zählte
  auch «Entschädigung», «Vergütung», «Lohnfortzahlung» und «Wir bieten einen
  Lohn». Diese Zeilen verlangen nichts. Das «G» entsteht jetzt nur bei einer
  echten Aufforderung, etwa «Gehaltsvorstellung», «Lohnangabe»,
  «Salärvorstellung» oder «Geben Sie Ihr Gehalt an».
- **Ein «ja» der KI allein setzt kein «G» mehr.** Die KI kann den Satz nur
  noch verneinen. So bleiben «G» und Lohnsatz im Brief bei derselben Regel.
- **Titel mit «In» ohne Trennzeichen.** «DisponentIn» und «DisponentInnen»
  werden jetzt zu «Disponent» oder «Disponentin»; «Berlin» bleibt «Berlin».

## AutoApplication 1.2.14

### Behoben

- **Der Satz zur Lohnvorstellung fehlte, obwohl die Spalte «G» stand.**
  Zwei Ursachen: Der Satz las nur die Beschreibung, das «G» dagegen auch
  Titel, Stichworte, Rohdaten und den KI-Befund. Und das blosse Wort
  «Gehaltsvorstellung» im Stellentitel galt als Lohnangabe im Brief – darum
  wurde der Satz weggelassen.
- **Jetzt gilt dieselbe Grundlage wie beim «G».** Der Satz prüft Beschreibung,
  Titel, Stichworte und Rohdaten. Steht der KI-Befund auf «ja», kommt der Satz
  auch ohne Stichwort; steht er auf «nein», bleibt er weg.
- **Nur eine echte Zahl blockiert den Satz.** «CHF 85'000» oder «90'000
  Franken» im Brief verhindern den zweiten Satz weiterhin. Ein Titel mit dem
  Wort «Gehaltsvorstellung» blockiert ihn nicht mehr.

## AutoApplication 1.2.13

### Neu

- **Das Fenster «Gehalt» zeigt die Herkunft der Zahlen.** Unter der Rechnung
  stehen neue Zeilen: die Grundlage (BFS-Lohnstrukturerhebung 2022), der
  Ausbildungstext aus dem Profil mit der erkannten Stufe, Geschlecht,
  Geburtsdatum mit Alter und Altersband, der Kanton der Stelle mit der Region
  und die Berufsgruppe der Stelle. So ist sichtbar, welches Profilfeld den
  Betrag bestimmt.
- **Vergleich nach Berufsgruppe.** Die Zeile «Vergleich: nur Berufsgruppe»
  nennt den Median, den die Stelle allein nach ihrer Berufsgruppe ergäbe – als
  Monats- und Jahresbetrag. Damit ist erkennbar, wie stark sich zwei Stellen
  unterscheiden.

### Verbessert

- **Gleiche Mediane sind erklärt.** Steht unter **Persönliches → Ausbildung**
  eine Angabe, gilt der Median dieser Stufe und der Region. Der Beruf der
  Stelle zählt dann nicht mit; darum haben Stellen mit demselben Profil
  ähnliche Beträge. Der Hinweis im Fenster sagt das jetzt.
- **Das Fenster ist grösser** (780 × 560) und bietet Platz für die Rechnung
  und die Herkunft der Zahlen.

## AutoApplication 1.2.12

### Neu

- **Strasse aus der Klammer des Ortes.** Heisst der Ort «St. Gallen
  (Neumarkt 4)» und fehlt die Strasse, gilt der Klammerterm als Strasse:
  Ort «St. Gallen», Strasse «Neumarkt 4». Das wirkt beim Lesen der Anzeige
  und beim Adressabgleich. Ein Kanton in der Klammer («Buchs (Sankt
  Gallen)») zählt nicht als Strasse, ebenso ein Zusatz ohne Hausnummer
  («Buchs (Dorf)»).
- **Person statt Fachrichtung im Titel.** Steht im Stellentitel nur die
  Fachrichtung, wird daraus die Person: «Verkauf Bahnspedition 100%» ergibt
  im Betreff und im Anschreiben «Verkäufer» oder «Verkäuferin». Das gilt auch
  für Einkauf, Produktion, Montage, Logistik, Lager, Disposition, Beratung,
  Service, Reinigung, Buchhaltung, Administration, Empfang, Sicherheit und
  Kasse. Nennt der Titel die Person schon («Verkaufsleiter/in», «Verkauf
  Sachbearbeiter»), bleibt er stehen.

### Verbessert

- **Jede Genderschreibweise im Titel.** «Disponent/in», «Disponent /in»,
  «Disponent*in», «Disponent:in», «Disponent/-in» und «Disponent (in)»
  ergeben je nach Einstellung «Disponent» oder «Disponentin». Das Pensum
  fällt dabei weg. Auch «Kaufmann/-frau» stimmt: «Kaufmann» oder «Kauffrau».
  Titel, die schon eine Person nennen, bleiben stehen – «Fachperson
  Gesundheit» und «Verkaufsberater/in» ergeben keine falsche Bezeichnung.
- **Rechtsklick «Daten neu aus dem Internet holen» bereinigt die Adresse.**
  Nach dem Neuabruf läuft der Adressabgleich sofort für diese eine Stelle:
  PLZ, Ort, Strasse, Kanton und Arbeitsweg.

## AutoApplication 1.2.11

### Neu

- **Knopf «AutoBewerbung» in der Stellenliste.** Er prüft alle gespeicherten
  Stellen gegen die Bedingungen der Automatik. Das Fenster ist zweiteilig:
  links stehen die Bedingungen mit ihrem Stand (grün mit ✓, rot mit ✗),
  rechts die Stellen, die alle Bedingungen erfüllen – mit Häkchen, Titel,
  Firma, Ort und Trefferquote. «Entwürfe anlegen» legt für die angehakten
  Stellen Bewerbung und Mail-Entwurf im Mailkonto an. Das Häkchen
  «Bewerbungen automatisch vorbereiten» muss dafür nicht an sein.
- **Adressabgleich nach jedem Lauf.** Jede Stelle, die im Lauf gefunden
  wurde, wird danach ohne Grenze nachgezogen: PLZ, Ort, Strasse, Kontakt und
  Arbeitsweg. So hat jede neue Stelle eine vollständige Adresse – auch wenn
  der Lauf viele Funde hatte.

### Verbessert

- **Die Automatik läuft in drei Stufen.** Mit «Bewerbungen automatisch
  vorbereiten» sucht AutoApplication zuerst die Stellen, gleicht dann die
  Adressen ab und prüft danach die AutoBewerbung. Vorher entstand der Entwurf
  vor dem Adressabgleich; darum fehlten E-Mail-Adressen, und Stellen mit
  Online-Bewerbungsformular wurden nicht erkannt.
- **Die Automatik nimmt alle passenden Stellen.** Bisher bekam nur eine ganz
  neue Stelle einen Entwurf. Jetzt zählen alle passenden Stellen ohne
  Bewerbung – auch ältere aus der Ablage. Vor der Prüfung werden die Adressen
  aller passenden Stellen ohne Grenze nachgezogen, damit keine Stelle nur
  wegen einer fehlenden Adresse wegfällt.
- **Die Statuszeile nennt die Stufen.** Sie meldet «Adressen der neuen Stellen
  werden geprüft …», «AutoBewerbung: Adressen aller passenden Stellen werden
  geprüft …» und «AutoBewerbung: N Entwürfe werden angelegt …».

## AutoApplication 1.2.10

### Neu

- **Statuszeile zeigt den Adressabgleich.** Nach dem Tageslauf und nach jeder
  Suche meldet die Statuszeile die Stufen: «Adressen und Kontakte der Stellen
  werden geprüft …», dann den Fortschritt, am Ende die Zahl der
  nachgezogenen Stellen. Dasselbe gilt für «Alle Adressen vervollständigen».
- **Spalte «G» folgt der KI.** Ein «G» erscheint nur noch, wenn die Anzeige
  ausdrücklich eine Gehaltsvorstellung verlangt. Das prüft die KI je Stelle
  einmal; der Befund liegt bei der Stelle. Nennt die Anzeige nur einen Lohn,
  entsteht kein «G». Ohne KI entscheidet weiter die Wortprüfung.
- **«Gehalt …» rechnet immer.** Das Fenster öffnet auch bei Stellen, die keine
  Gehaltsvorstellung verlangen.

### Behoben

- **Der Lohn kam aus der Anzeige und verwechselte die PLZ mit dem Lohn.** Aus
  «9436 Balgach» wurde ein Jahreslohn von CHF 130'000, weil «9436» als
  Monatslohn galt. Zahlen aus dem Inserat zählen nicht mehr mit; der Betrag
  kommt immer aus den BFS-Medianen nach Ausbildung, Geschlecht, Region und
  Alter.
- **«Buchs (Sankt Gallen)» blieb ohne PLZ und ohne Kanton.** Der Kanton in der
  Klammer galt nicht als Kanton, darum blieb der Ort «Buchs (Sankt Gallen)»,
  und die PLZ-Suche fand nichts. «(Sankt Gallen)», «(St. Gallen)» und «(SG)»
  fallen jetzt aus dem Ortsnamen weg und wählen die richtige PLZ – «Buchs
  9470 SG» statt eines leeren Feldes.

## AutoApplication 1.2.9

### Neu

- **Spalte «Kanton».** Die Stellenliste hat jetzt drei eigene Spalten: PLZ,
  Ort und Kanton. Die Spalte «Kanton» zeigt nur das Kürzel, etwa «SG». Der
  Wert kommt aus der PLZ; ohne PLZ aus der Angabe im Inserat. Sortierung und
  Filter im Tabellenkopf gehören dazu.
- **«Gehalt …» im Kontextmenü.** Der Rechtsklick auf eine Stelle öffnet ein
  eigenes Fenster mit der Aufstellung der Lohnvorstellung: Medianlohn,
  Aufrundung, Jahreslohn inkl. 13. Monatslohn und Monatslohn (Jahreslohn : 13).
- **«Gehalt (aufrunden auf)».** Neues Feld unter **Persönliches** zwischen
  Ausbildung und Interessen. Der Jahreslohn wird auf diesen Betrag
  aufgerundet, statt immer auf 10 000 Franken. Standard bleibt 10 000; ein
  leeres Feld gilt wie der Standard.

### Behoben

- **Spalte «G» blieb leer, obwohl «Gehaltsvorstellung» im Inserat stand.** Die
  Spalte durchsucht jetzt auch Titel, Stichworte und den Rohdatensatz der
  Anzeige, nicht nur die Beschreibung. Unsichtbare Zeichen wie ein weiches
  Trennzeichen oder ein geschütztes Leerzeichen trennen das Suchwort nicht
  mehr.
- **Kanton beim Adressabgleich.** «Adressen vervollständigen» setzt den Kanton
  jetzt bei jeder Ergänzung, auch wenn nur die Strasse nachgetragen wird und
  die PLZ schon stimmt. Die PLZ entscheidet, solange es eine gibt.

## AutoApplication 1.2.8

### Neu

- **Lohnvorstellung im Anschreiben.** Fragt die Anzeige nach dem Lohn, setzt
  das Programm vor die Grussformel einen Satz wie «Meine Lohnvorstellung
  liegt bei CHF 90'000 (Jahreslohn inklusive 13. Monatslohn).» Grundlage sind
  die Medianlöhne der BFS-Lohnstrukturerhebung 2022 nach Ausbildungsniveau und
  Geschlecht. Das Niveau liest das Programm aus dem Feld **Ausbildung**
  («EFZ», «Fachhochschule», «eidg. Fachausweis», «Matur», «Universität»); ohne
  Angabe zählt die Berufsgruppe aus dem Stellentitel.
- **Altersband aus dem Geburtsdatum.** Das Feld **Geburtsdatum** unter
  **Persönliches** bestimmt das Band 40–49 oder 50–64. Ein unlesbares Datum,
  ein Datum in der Zukunft oder ein Alter ausserhalb von 14 bis 80 Jahren gibt
  beim Speichern einen Hinweis; der Rest des Formulars wird dann nicht
  gespeichert.
- **Region der Stelle.** Der Kanton kommt aus der **Adresse der Stelle**: aus
  dem Kantonsfeld des Inserats, sonst aus dessen PLZ. Dann gilt der Median der
  BFS-Grossregion (Zürich, Ostschweiz, Ticino …) statt der ganzen Schweiz; die
  private Adresse zählt dafür nicht. Die PLZ-Zuordnung stammt aus dem
  amtlichen Ortschaftenverzeichnis von swisstopo und liegt als Tabelle
  `plz_kanton.csv` bei.
- **Vorschau zeigt die Rechnung.** In der Bewerbungsvorschau steht unter den
  Texten, worauf die Zahl beruht: Ausbildungsniveau oder Berufsgruppe,
  Region, Median, Altersband und der gerundete Betrag.
- **Spalte «G» für Gehaltshinweise.** Steht im Inserat ein Wort wie Gehalt,
  Lohn, Lohnvorstellung oder Salär, zeigt die neue Spalte neben «F» ein
  «G». Der Mauszeiger über dem G nennt den ganzen Satz aus der Anzeige; der
  Filter im Tabellenkopf trennt Stellen mit und ohne Gehaltsangabe.
- **Route anzeigen.** Das Kontextmenü einer Stelle öffnet «Route anzeigen …»
  in Google Maps: von der eigenen Adresse zur Adresse der Stelle.

### Verbessert

- **Anrede ohne Vornamen.** Heisst die Ansprechperson «Herr Boris Pilchowski»,
  beginnt der Brief mit «Sehr geehrter Herr Pilchowski». Titel und
  Namenszusätze bleiben stehen.
- **Anforderungs-Auszug als Satz.** Aus einem Aufgaben-Abschnitt wird «Zum
  vielseitigen Aufgabenbereich gehören Führung und Koordination des Teams,
  Beratung der Kundschaft sowie Erledigung administrativer Tätigkeiten.»
  Stammt der Auszug aus dem Profil, bleibt der neutrale Satz «Gefragt sind
  unter anderem: …».
- **Kein Lohn doppelt im Brief.** Nennt die KI im Anschreiben schon einen Lohn,
  setzt das Programm keinen zweiten Satz ein. Der Prompt sagt der KI
  zusätzlich, dass sie keinen eigenen Lohn nennt – die Zahl stammt aus dem
  Profil.
- **Die Suche hat keinen Schalter «ohne Bewerbungsformulare» mehr.** Stellen
  ohne Formular lassen sich in der Liste über die Spalte «F» filtern.

### Behoben

- **Überschriften und Benefits im Auszug.** «Deine Aufgaben» oder «Dein
  Profil» zählen nicht mehr als Inhalt; der Auszug kommt aus dem Absatz
  darunter. Ein Benefits-Abschnitt ohne Aufgaben wird übersprungen.

## AutoApplication 1.2.7

### Behoben

- **Der Anforderungs-Auszug endet nicht mehr auf einem hängenden Wort.** Der
  Satz «Gefragt sind unter anderem: …» übernimmt höchstens 200 Zeichen aus der
  Ausschreibung. War das Inserat an dieser Stelle mitten im Satz zu Ende, blieb
  bisher ein Rest wie «… die verkaufsfertige Zubereitung von.» stehen. Jetzt
  fällt ein hängendes Wort (von, mit, für, und, der, die, in …) weg, und der
  Satz endet lesbar.
- **Die Liste wird nach der Postfach-Prüfung neu aufgebaut.** Wurde ein Entwurf
  im Postfach gelöscht, entfernte die Prüfung die Bewerbung zwar aus der
  Ablage, die Liste zeigte die Zeile aber weiter. Sie blieb damit sichtbar,
  obwohl die Stelle längst wieder frei war – und ein Klick auf «Bewerbung
  löschen» lief ins Leere. Die Listen werden jetzt nach jeder Prüfung neu
  gelesen; die Statusleiste meldet «Entwurf im Postfach fehlt – Stelle wieder
  frei».
- **Bewerbung löschen meldet Fehler und räumt die Zeile weg.** Scheitert das
  Löschen, wird die Liste trotzdem neu eingelesen und der Grund im Fenster
  gezeigt; eine veraltete Zeile verschwindet damit. Zusätzlich hält ein Fehler
  bei der Trefferquote das Löschen nicht mehr auf – die Stelle bekommt dann
  «Neu» statt einer Einteilung.

## AutoApplication 1.2.6

### Neu

- **Filter-Aus im Tabellenkopf.** Ganz links in der Stellenliste hebt ein
  durchgestrichener Trichter alle gesetzten Spaltenfilter auf einmal auf. Er
  ist blau, solange ein Filter läuft, und grau, wenn keiner gesetzt ist; der
  Werkzeugtipp nennt «Alle Spaltenfilter aufheben».

### Verbessert

- **Tippfehler im Ortsnamen wird behoben.** Bisher fiel bei «8645
  Rapperswi-Jona» die PLZ weg, weil der Ort nicht zur PLZ passte. Jetzt wird
  zuerst die PLZ nachgeschlagen und der Ort daran geprüft – auch unscharf:
  Aus «8645 Rapperswi-Jona» wird «8645 Rapperswil-Jona». Gehört die PLZ
  wirklich zu einer anderen Ortschaft, gilt weiter die alte Regel und es
  entsteht kein «3123 Mels». Der Abgleich gilt im Suchlauf wie bei
  JobScout24.
- **Der Update-Knopf zeigt, dass er arbeitet.** Nach einem Klick auf «Nach
  Updates suchen» ist der Knopf zehn Sekunden lang passiv und pulsiert dabei
  orange; so ist sichtbar, dass etwas läuft, und ein zweiter Klick startet
  nichts doppelt. Danach sieht er wieder aus wie vorher.

### Behoben

- **Spaltenköpfe lassen sich wieder anklicken.** Ein Klick auf eine
  Überschrift sortiert nach dieser Spalte, ein weiterer Klick dreht die
  Reihenfolge um. Die Sortierung im Programm hatte die eingebaute
  Tabellensortierung abgeschaltet und damit auch die Klickbarkeit der Köpfe.

## AutoApplication 1.2.5

### Neu

- **Adressen vervollständigen sich nach der Suche.** Fehlt im Inserat die
  Strasse, sucht AutoApplication sie im Telefonbuch (search.ch); Sonderzeichen
  fallen im Suchtext weg, und was sich nicht findet, bleibt leer («–») –
  erfunden wird keine Strasse. PLZ und Ort werden gegeneinander geprüft:
  «8645 Rapperswi-Jona» wird zu «8645 Rapperswil-Jona», eine fehlende PLZ
  wird zum Ort gesucht (bei mehreren PLZ entscheidet das Telefonbuch), und
  «Haag, St. Gallen, CH» wird zu «9469 Haag». Nennt die Anzeige nur eine
  Firma, liest das Programm Strasse, PLZ und Ort von ihrer Website; die
  Domain stammt aus der Bewerbungsadresse, ausser bei Jobportalen und
  privaten Mailanbietern.
- **Ansprechperson braucht Anrede oder Vorname.** Steht im Datensatz nur ein
  Nachname, gilt die Person als unvollständig: Der nächste Lauf und der
  Rechtsklick-Lauf suchen Anzeige, eingebettete Seite und PDF-Beilage noch
  einmal nach «Herr», «Frau» oder einem Vornamen ab. Übernommen wird nur ein
  Name mit Anrede oder Vornamen – geraten wird nichts.
- **Rechtsklick auf «Jetzt Stellen neu suchen»: «Alle Adressen
  vervollständigen».** Der Menüpunkt prüft alle gespeicherten Stellen in einem
  Hintergrundlauf – Ansprechperson, PLZ und Ort, fehlende Strassen und den
  Arbeitsweg – und ignoriert zu weite Stellen. Die Statusleiste meldet danach,
  wie viele Stellen geprüft und ergänzt wurden.

### Verbessert

- **Arbeitsweg zum Ortszentrum.** Fehlt die Strasse, rechnet AutoApplication
  den Weg zum Mittelpunkt der Ortschaft (PLZ-Zentrum aus dem Geoportal)
  statt gar keinen Weg anzuzeigen; das Protokoll vermerkt «Ortszentrum».
  Stellen jenseits des eingestellten Arbeitswegs werden wie bisher ignoriert.

### Behoben

- **JobScout24: Arbeitswege blieben oft leer.** Die Ortsabfrage beim
  Geoportal schickte «PLZ Ort» mit `origins=zipcode` und erhielt keine
  Treffer; sie sucht jetzt nur noch mit der PLZ. Adressen, deren Ortsname
  anders geschrieben ist («Rapperswil-Jona» statt «Jona»), verlieren ihren
  Weg nicht mehr.

## AutoApplication 1.2.4

### Neu

- **Reiter «Datenbank» in den Einstellungen.** Dort lässt sich die Ablage
  aufräumen: nach Aufnahmedatum von–bis, nach Herkunft (ostjob.ch oder
  JobScout24) und nach Filter (etwa nur ignorierte oder nur archivierte
  Stellen). Vor dem Löschen zeigt das Programm, wie viele Datensätze der
  Filter trifft, und verlangt eine ausdrückliche Bestätigung. Gelöscht wird
  endgültig, samt den zugehörigen Bewerbungen, Antworten und Terminen – eine
  Bewerbung ohne Stelle wäre im Programm nicht mehr bedienbar. Das Protokoll
  bleibt als Nachweis erhalten.
- **Spalte «Quelle» in der Stellenliste.** Jede Zeile zeigt, ob die Anzeige
  von ostjob.ch oder von JobScout24 stammt. Die Spalte lässt sich sortieren
  und verschieben wie die übrigen.
- **Neue Jobvermittler nach dem Suchlauf.** Haben sich im Lauf Firmen
  gezeigt, die nach Vermittlung aussehen und noch nicht in der Liste stehen,
  öffnet sich am Ende ein Fenster mit diesen Namen. Anhaken, was wirklich
  ein Jobvermittler ist, und alle auf einmal übernehmen – die übrigen bleiben
  unverändert, und die Einstellungen werden sofort gespeichert.
- **Einstellung «Geschlecht» unter E-Mail.** Unter **Einstellungen →
  Persönlich** steht neu das Geschlecht (männlich/weiblich). Es bestimmt die
  Anredeform in Mail und Anschreiben, und der Jobtitel wird dafür gekürzt:
  «Exportleiter/in Seefracht 100%» heisst im Schreiben «Exportleiter
  Seefracht» oder «Exportleiterin Seefracht». Pensum, «(m/w/d)» und die
  Doppelform fallen weg; in der Stellenliste bleibt der volle Titel stehen.
- **Häkchen für Pikettdienst und ADR-Schein.** Die Merkmale unter
  **Einstellungen → Persönlich** stehen spaltenweise von oben nach unten:
  Arbeitsbewilligung CH, Schicht, Wochenende, Pikettdienst – eigenes Auto,
  alle Kategorien, Staplerschein, ADR-Schein. «Alle Kategorien» hakt die
  Kategorienliste in einem Zug an oder ab.

### Verbessert

- **JobScout24 sucht mit denselben Filtern wie ostjob.ch.** Bisher galten
  dort nur Suchbegriff und Ort. Jetzt prüft das Programm Pensum, Kantone,
  Ausschluss-Stichworte, Höchstalter und vor allem den **maximalen
  Arbeitsweg** aus den Einstellungen. JobScout24 kennt keinen Radius in der
  Abfrage; deshalb filtert AutoApplication im Programm. Die Entfernung stammt
  aus den Koordinaten der Anzeige oder, wenn diese fehlen, aus dem Geoportal.
  Lässt sich keine Entfernung ermitteln, bleibt die Stelle stehen und wird im
  Protokoll gezählt – verworfen wird nur, was sicher zu weit weg ist.
- **LINDAS ergänzt nur noch Lücken.** Der Registereintrag nennt den
  Firmensitz, nicht den Arbeitsort der Anzeige. Ort und PLZ werden deshalb
  nur als Paar übernommen, und nur wenn die Anzeige beides nicht nennt; ein
  einzelner Wert nur dann, wenn er zur vorhandenen Angabe passt. Die Adresse
  im Inserat wird nie durch den Firmensitz ersetzt.
- **Ort und PLZ gehören zusammen.** Die Ortsspalte zeigt einen Ort statt
  «Vilters-Wang + 2 Standorte» oder «Region St. Gallen», und eine PLZ, die zu
  einer anderen Ortschaft gehört, wird nicht mehr stehen gelassen (kein
  «3123 Mels»). Steht im Inserat eine genaue Adresse, gilt sie.
- **Kontaktperson aus der E-Mail.** Steht neben der Bewerbungsadresse ein
  anderer Name als der, der zur Adresse gehört, gewinnt jetzt die Adresse:
  `romina.kwandt@…` ergibt «Frau Romina Kwandt». Strassennamen werden nicht
  mehr als Person gelesen – «Heinrich Wild Strasse» ergibt keinen «Herrn
  Wild».
- **Suchfeld filtert erst ab drei Zeichen und einer halben Sekunde nach der
  letzten Eingabe.** Beim Tippen wird die Liste nicht mehr für jeden
  Buchstaben neu aufgebaut. Unter drei Zeichen bleibt die volle Liste stehen.
- **Fenster und Reiter bleiben, wie man sie verlässt.** Grösse, Position und
  «maximiert» werden gespeichert und beim nächsten Start wiederhergestellt –
  auch nach einem Update, weil sie in den Einstellungen liegen. Liegt das
  Fenster ausserhalb des Bildschirms, öffnet es sich mittig. Der zuletzt
  gewählte Reiter kommt ebenfalls zurück; die übrigen Reiter laden erst beim
  Öffnen, was den Start und den Wechsel beschleunigt.
- **Jobreife prüft mehr.** Pikettdienst, ADR-Schein und der Werdegang aus dem
  Profil zählen jetzt mit, ebenso die Sprachen und Ausweise aus der Anzeige.

## AutoApplication 1.2.3

### Verbessert

- **Kein hängender Gmail-Abruf mehr.** Der IMAP-Aufbau bricht nach 30
  Sekunden ab, wenn die Verbindung nicht zustande kommt – etwa hinter einem
  WLAN, das Pakete verschluckt. Vorher konnte ein solcher Versuch den Abruf
  alle fünf Minuten dauerhaft blockieren, und der seit 1.2.2 eingebaute
  Wiederholversuch kam nie zum Zug. Der Timeout gilt auch für Lesen und
  Schreiben auf der offenen Verbindung.
- **Wiederholversuch auch für Outlook.** Die Microsoft-Anbindung erzeugte bei
  kurzen Netzaussetzern dieselben Warnungen im Protokoll. Versandprüfung,
  Posteingang und die Entwurfsprüfung wiederholen sich jetzt gleich wie bei
  Gmail: einmal nach zehn Sekunden, und erst der zweite Fehlversuch landet
  im Protokoll. Eine abgelehnte Anmeldung oder ein Graph-Fehler wird nicht
  wiederholt; Entwürfe anlegen und Versand bleiben ohne Wiederholung, damit
  nichts doppelt entsteht.

## AutoApplication 1.2.2

### Verbessert

- **Kurze Netzaussetzer beim Gmail-Abruf.** Schlägt die Versandprüfung oder
  der Posteingang an einem Verbindungsfehler fehl – etwa «getaddrinfo
  failed» (der Name von `imap.gmail.com` war kurz nicht auflösbar) oder
  «EOF occurred in violation of protocol» (die verschlüsselte Verbindung
  brach mitten in der Anfrage ab) –, wiederholt AutoApplication den Abruf
  einmal nach zehn Sekunden. Erst wenn auch der zweite Versuch scheitert,
  steht die Warnung im Protokoll. Aussetzer von wenigen Sekunden, wie sie
  beim Aufwachen aus dem Standby oder beim WLAN-Wechsel vorkommen, tauchen
  damit nicht mehr als Fehler auf. Entwürfe anlegen und Versand werden nicht
  wiederholt, damit nichts doppelt entsteht.

## AutoApplication 1.2.1

### Neu

- **Reiter «Jobbörsen».** Die Einstellungen heissen nicht mehr «Ostjob»: Der
  Reiter **Jobbörsen** zeigt oben die beiden Quellen **Ostjob** und
  **JobScout24** nebeneinander; beide sind bei der Installation aus und werden
  von Hand eingeschaltet. Der Rahmen **Suche auf den Jobbörsen** enthält
  Suchbegriffe, Ort und Filter, der Rahmen **Firmenregister** nur noch den
  Handelsregister-Abgleich.
- **Häkchen für Ausweise und Führerscheine.** Unter **Einstellungen →
  Persönliches** stehen neu Häkchen in drei Spalten: eigenes Auto,
  Staplerschein, Arbeitsbewilligung CH, Bereitschaft zur Schichtarbeit,
  Wochenendarbeit sowie alle Führerausweis-Kategorien von A bis M mit
  Erklärung in Klammern – zum Beispiel «Kat. CE (Lastwagen mit Anhänger)»
  oder «Kat. D1 (Kleinbus 9–16 Plätze)». Das frühere Feld «Ausweise,
  Bewilligungen» entfällt; bereits eingetragene Freitexte wie «ADR-Schein»
  bleiben gespeichert und zählen weiter als Beleg.
- **Kategorien werden einzeln erkannt.** «Führerausweis Kat. A1 und Kat. A»
  fordert beide Kategorien. «Kat. A 35 kW» und «Kat. A beschränkt» gelten als
  eigene Kategorie, «Führerschein LKW» als Kat. C. Eine höhere Kategorie
  schliesst die tiefere ein: CE belegt C, BE belegt B, A belegt A 35 kW.

### Verbessert

- **Keine falsche Lücke im Bewerbungsreife-Check.** Nicht angehakte Angaben
  zu Auto, Stapler, Schicht- und Wochenendarbeit ergeben «unklar» statt
  «Lücke». Bestehende Profile gelten nach dem Update weiter, und die Automatik
  legt wie bisher Entwürfe an.

## AutoApplication 1.2.0

### Neu

- **Zweite Quelle: JobScout24.** Neben ostjob.ch sucht AutoApplication neu auch
  auf jobscout24.ch (JobCloud, dieselben Inserate). Die Treffer stehen in
  derselben Stellenliste, mit vollem Anzeigetext, Kontakt und Weg; das Häkchen
  unter **Einstellungen → Suche** schaltet die Quelle ein oder aus.
- **Firmenabgleich ohne Zugangsdaten.** Der Abgleich läuft über die offenen
  Daten des Bundes (LINDAS) und ergänzt rechtlichen Namen, UID, Sitz, Adresse
  und Kanton. Ein Zefix-Zugang bleibt optional. Geraten wird nichts: bei
  mehrdeutigen Namen bleibt die Stelle unverändert.
- **Spalte «Register» in der Stellenliste.** Sie nennt die Quelle des
  Abgleichs (LINDAS oder Zefix); der Tooltip zeigt UID, Sitz, Kanton und die
  Felder, die der Abgleich ergänzt hat – zum Beispiel «Ergänzt: Adresse,
  Kanton».

## AutoApplication 1.0.90

### Verbessert

- **Firmensuche belegt den Firmennamen.** Ein einzelner Nachnamenstreffer wie
  «Rolf Hänel» gilt nicht mehr als Firmenwebsite. Ohne Firmentreffer in der
  Domain muss der ganze Firmenname auf der Seite stehen oder mindestens zwei
  unterscheidbare Namensteile; der Ort allein genügt nicht. So wird
  «Hänel & Co» nicht mehr der falschen Seite `urlaub-mit-zeit.de` zugeordnet.
- **Sprachkürzel im Inserat.** Anzeigen wie das Hänel-Service-Inserat nennen
  die Sprachen als `DE/FR` oder `DE+FR`. Diese Kürzel werden erkannt, aber nur
  in einem Anforderungsabschnitt oder bei einem klaren Sprachsignal wie
  «Sprache» oder «Sprachkenntnisse». «Lieferungen nach DE/FR» zählt nicht als
  Sprachforderung.

### Behoben

- **Sprachsatz im Brief.** Der Hänel-Service-Text erzeugt jetzt den Satz
  «Ich spreche Deutsch als Muttersprache und Französisch auf
  Grundkenntnisniveau.»; Englisch bleibt weg, weil das Inserat nur Deutsch und
  Französisch fordert.

## AutoApplication 1.0.89

### Neu

- **Sprachen im Profil.** Unter den Fähigkeiten gibt es die Tabelle
  **Sprachen** mit Sprache und Niveau, zum Beispiel `Deutsch / Muttersprache`,
  `Englisch / gute mündliche und schriftliche Kommunikation` oder
  `Französisch / Grundkenntnisse`.
- **Sprachen zählen in der Trefferquote.** Geforderte Sprachen kommen mit
  ihrem Niveau-Gewicht zur Bewertung: Muttersprache 100 %, sehr gut 90 %,
  gut 70 %, Grundkenntnisse 40 %. Der Treffer-Tooltip nennt die gewichtete
  Sprachpassung.
- **Firmenrecherche für das Anschreiben.** Die KI beantwortet je Firma die
  Frage, was das Unternehmen am Standort macht, was es herstellt und welche
  Kernkompetenzen es hat. Die Antwort wird pro Firma zwischengespeichert und
  im Anschreiben mit Interessen, Fähigkeiten und Erfahrung verknüpft.

### Verbessert

- **Nur echte Sprachanforderungen.** «Deutschschweiz», «Deutschland» und Namen
  wie «Deutschmann» lösen keinen Treffer mehr aus. Eine Sprache zählt nur im
  Titel, in den Stichworten oder in einem Anforderungsabschnitt beziehungsweise
  bei einem klaren Sprachsignal wie «gute Deutschkenntnisse».
- **Natürlicher Sprachsatz im Brief.** Die festen Sätze wie «Deutsch ist meine
  Muttersprache; Englisch und Französisch spreche und schreibe ich gut» sind
  aus den Vorlagen entfernt. Der Brief nennt nur die von der Stelle geforderten
  Sprachen in einem normalen Satz, etwa «Ich spreche Deutsch als Muttersprache
  und Englisch auf gutem Niveau». Französisch bleibt weg, wenn es nicht
  gefordert ist.
- **Bestehende Vorlagen werden nachgezogen.** Eigene Texte bleiben erhalten;
  die alten festen Sprachsätze werden beim nächsten Laden durch den
  Platzhalter `{sprachkenntnisse}` ersetzt.

## AutoApplication 1.0.88

### Neu

- **Begründung der Briefvorlage.** Der Mauszeiger über der Spalte
  **Briefvorlage** nennt jetzt die Stichworte, die für die gewählte Vorlage
  gesprochen haben – zum Beispiel «Stichworte: Disposition, Zoll». Status und
  interne Vorlagen-Kennung stehen dort nicht mehr.

### Verbessert

- **Getrennte Tooltips.** Über der Zahl der **Interessen** stehen nur noch die
  passenden Interessen-Stichworte, über der Zahl der **Fähigkeiten** nur noch
  die passenden Fähigkeiten-Stichworte. Die frühere Vorlagen-Information im
  Interessen-Tooltip ist entfernt.
- **Trefferquote übersichtlich erklärt.** Der Mauszeiger über der Prozentzahl
  zeigt «Interessen: x von y (Stichworte)» und «Fähigkeiten: x von y
  (Stichworte)». Die passenden Wörter stehen bei ihren eigenen Spalten.

## AutoApplication 1.0.87

### Neu

- **Interessen und Fähigkeiten in der Stellenliste.** Die Spalte
  **Interessen** zeigt, wie viele Stichworte aus der Interessen-Liste in der
  Anzeige vorkommen; die Spalte **Fähigkeiten** zählt dasselbe für die
  Fähigkeiten-Liste. Der Mauszeiger über der Zahl nennt die passenden Wörter.
- **Wortstämme werden erkannt.** Die Suche vergleicht nicht mehr nur die
  eingegebene Schreibweise: «Verkäufer» trifft «Verkauf», «Lieferung» trifft
  «Lieferant», «Zoll» trifft «Zölle». Umlaute und «ss» werden dabei
  vereinheitlicht.

### Verbessert

- **Trefferquote aus den vollständigen Listen.** Die Prozentzahl zählt alle
  Stichworte der Interessen- und Fähigkeiten-Liste – dieselben Listen, aus
  denen die beiden Spalten ihre Zahlen nehmen. Anzahl und Quote passen damit
  zusammen.
- **Jedes passende Wort zählt.** Ein weiterer Treffer erhöht die Quote immer;
  die Fundstelle im Titel, in der Beschreibung oder in den Stichworten
  verändert sie nicht mehr.
- **Kernlisten entfallen.** Die früheren Felder für Kern-Interessen und
  Kern-Fähigkeiten sind aus den Einstellungen entfernt; die Quote richtet sich
  allein nach den vollständigen Listen. Gespeicherte Kernlisten werden
  ignoriert.
- **Status wird neu bewertet.** Wegen der geänderten Trefferquote prüft
  AutoApplication die Einteilung «Passend»/«Nicht passend» beim nächsten Start
  einmal neu.

## AutoApplication 1.0.86

### Neu

- **Bewerbungen automatisch vorbereiten.** Unter **Einstellungen → KI &
  Automatisierung** lässt sich die Automatik für neue passende Stellen
  einschalten. Beim Einschalten erscheint ein Hinweis, der ausdrücklich
  bestätigt werden muss. Danach legt AutoApplication für jede neue passende
  Stelle eine Bewerbung samt E-Mail-Entwurf in den Entwürfen ab – ohne
  Vorschau oder Rückfrage. Stellen bei Jobvermittlern und Stellen mit
  erkanntem Online-Bewerbungsformular werden übersprungen; die Entwürfe sind
  vor dem Senden zu prüfen.

### Verbessert

- **Vollständiger Jobtitel.** Der Titel wird nicht mehr auf die blosse
  Berufsbezeichnung gekürzt. Zusätze wie «mit Französischkenntnissen 100%»
  bleiben erhalten – auch bei bereits gespeicherten Stellen.
- **Reiter richtig benannt.** Der Reiter heisst sichtbar «KI &
  Automatisierung».

### Behoben

- **Gelöschte Entwürfe.** Fehlt der Entwurf im Postfach und liegt die Mail
  auch nicht in «Gesendet», wird die Bewerbung entfernt und die Stelle steht
  wieder zum manuellen Bewerben bereit. Wurde die Bewerbung einmal in
  «Gesendet» gefunden, wird sie nie mehr automatisch gelöscht – auch wenn die
  Mail wegen des begrenzten Abrufs nicht mehr unter den neuesten Mails steht.

## AutoApplication 1.0.85

### Neu

- **PLZ und Ort ergänzen sich.** Beim Verlassen des Feldes **PLZ** trägt
  AutoApplication den zugehörigen Ort ein (z. B. `9436` → `Balgach`). Ist noch
  keine PLZ eingetragen, sucht das Programm beim Verlassen von **Ort** zu
  Strasse und Ortschaft die passende PLZ und trägt sie ein.
- **Auswahlfenster bei mehreren PLZ.** Gehört eine Strasse zu mehreren
  Postleitzahlen, erscheint ein Fenster mit den gefundenen Optionen. Auswahl
  und **OK** tragen die gewählte PLZ ein; Abbrechen lässt das Feld leer.

### Verbessert

- **Koordinaten erst mit vollständiger Adresse.** Die Adresssuche startet erst,
  wenn Strasse und PLZ oder Strasse und Ort eingetragen sind; vorher wird
  nichts abgefragt. Fehlt eine Angabe, nennt der Hinweis darunter, was noch
  fehlt.

## AutoApplication 1.0.84

### Neu

- **Koordinaten aus der privaten Adresse.** Unter **Einstellungen →
  Persönliches** stehen Strasse, PLZ und Ort; daraus holt AutoApplication
  Breiten- und Längengrad für Umkreis und Arbeitsweg (amtliches Schweizer
  Geoportal, ohne Schlüssel) und trägt sie im Reiter **Ostjob** ein. Ändert
  sich die Adresse, werden die alten Koordinaten nicht weiterverwendet.
- **Kantone prüfen.** Das Feld **Kantone** bringt Kürzel und Schreibweisen
  beim Verlassen in die Form von ostjob.ch, z. B. `SG` → `St. Gallen` oder
  `Tessin` → `Ticino`. Unbekannte Angaben bleiben stehen und werden gemeldet.

### Verbessert

- **Speichern blockiert nicht mehr.** Fehlen die Koordinaten, läuft die
  Adressabfrage im Hintergrund; das Speichern ist sofort fertig, und die
  Koordinaten werden nachgetragen und gespeichert, sobald sie da sind.
- **Sauberes Beenden.** Beim Schliessen wartet das Programm kurz auf laufende
  Hintergrundabfragen (Adresse, Ort, KI, Anmeldung). Damit endet die App
  nicht mehr mit einem abgebrochenen Thread, wenn gerade noch eine Abfrage
  unterwegs ist.

## AutoApplication 1.0.83

### Neu

- **Ortsabfrage beim Ausfüllen.** Wer unter **Einstellungen → Ostjob** das
  Feld **Ort** ausfüllt und verlässt, bekommt die Ortsangaben von ostjob.ch
  direkt eingetragen: Ort, Ortskennung (`placeCode`), Ortswert (`placeValue`)
  und die Koordinaten für Umkreis und Arbeitsweg. Beim Portal heisst der Ort
  etwa `Balgach 9436 (SG)` statt bloss `Balgach` – diese Schreibweise setzt
  das Programm jetzt selbst ein. Die übrigen Felder bleiben von Hand
  änderbar.
- **Auswahlfenster bei mehreren Treffern.** Gibt es mehrere Orte mit demselben
  Namen (etwa Buchs SG, ZH und LU), erscheint ein Fenster mit je einer Liste
  für Ort, Ortskennung und Ortswert. **OK** übernimmt die Auswahl, Abbrechen
  lässt die Felder stehen. Wechselt man den Ort, wandern Kennung und Ortswert
  passend mit.

## AutoApplication 1.0.82

### Neu

- **Werdegang als Tabelle.** Statt eines Textfelds gibt es in «Persönliches»
  eine Tabelle mit einer Zeile je Station: **Von**, **Bis**, **Firma**,
  **Jobbezeichnung** und **Kernaufgaben**. Datum als `MM/YYYY` oder `JJJJ`,
  **Bis** leer heisst «aktuelle Stelle». Dazu die Knöpfe **Station
  hinzufügen** und **Zeile löschen** sowie ein Beispiel unter der Tabelle.
  Bestehende Werdegänge werden beim Öffnen automatisch in Zeilen übertragen.
- **Jahre Erfahrung aus dem Werdegang.** Der Wert wird nicht mehr von Hand
  eingetragen, sondern aus den Zeiträumen der Stationen berechnet: eine
  laufende Stelle zählt bis heute, Überschneidungen nur einmal, Lücken
  zwischen Stationen gar nicht. Er steht weiterhin als `{erfahrung}` in Mails
  und Briefen; ist kein Zeitraum lesbar, gilt der früher gespeicherte Wert.
- **Erfahrungsfeld entfernt.** Das Eingabefeld «Jahre Erfahrung gesamt» samt
  Beschriftung ist aus den Einstellungen verschwunden – der Wert ergibt sich
  aus der Tabelle.
- **Mehr Luft in «Persönliches».** Nach «Verfügbar» und nach
  «Kern-Fähigkeiten» steht ein Abstand, und die Felder für Interessen und
  Fähigkeiten sind doppelt so hoch wie bisher. So sind Personendaten,
  Stichworte und Werdegang klarer getrennt, und längere Stichwortlisten
  lassen sich ohne Scrollen erfassen.

## AutoApplication 1.0.81

### Neu

- **Alle Stichworte zählen für die Trefferquote.** Bisher bildeten nur die
  ersten acht Interessen und die ersten acht Fähigkeiten den Nenner der
  Trefferquote; weitere Stichworte erweiterten bloss die Suche. Jetzt zählt
  jedes Stichwort der Liste, auch bei einer eigenen Kernliste. Gefundene
  Stellen werden deshalb beim ersten Lauf nach dem Update einmal neu
  bewertet. Wer die Quote bewusst auf wenige Begriffe beschränken will, trägt
  sie weiterhin in den Feldern **Kern-Interessen (Quote)** und
  **Kern-Fähigkeiten (Quote)** ein.
- **Ruhigere Zeilen in «Persönliches».** Titel, Eingabefeld und Knopf
  «KI-Synonyme» stehen bei Interessen und Fähigkeiten auf einer Linie: Die
  Beschriftung sitzt auf der ersten Textzeile, und der Knopf ist nur eine
  Zeile hoch statt eines hohen Kastens am Feldrand. Damit ist auf einen Blick
  klar, welcher Knopf zu welcher Liste gehört.

## AutoApplication 1.0.80

### Neu

- **«Umformulieren» im Entwurfsfenster.** Neben der Rechtschreibprüfung
  steht ein Knopf, der nur den markierten Text neu formuliert – in der Mail
  wie im Anschreiben. Die neue Fassung setzt sich genau an die markierte
  Stelle zurück; Sinn, Namen, Zahlen und Zeiträume bleiben gleich. Ohne
  Markierung sagt ein Hinweis, dass zuerst markiert werden muss, und wird
  während des Umformulierens getippt, bleibt der eigene Text stehen.
- **Datum und Zeit bei den Ereignissen.** Die Übersicht stellt jedem Eintrag
  unter «Letzte Ereignisse» Datum und Uhrzeit voran. Das Protokoll hat neu
  eine Spalte **Datum** vor **Zeit**; beide werden beim Schreiben eines
  Eintrags festgehalten und in Ortszeit angezeigt. Bisher blieben sie leer,
  weil der Zeitpunkt gar nicht gespeichert wurde; Einträge von vorher haben
  deshalb weiterhin kein Datum.

## AutoApplication 1.0.79

### Geändert

- **Anschreiben nennt nur die drei jüngsten Stationen.** Der Werdegang kann
  beliebig lang sein; im Brief stehen trotzdem nur die aktuelle Stelle und die
  zwei davor. Ältere Stationen bleiben mit ihren Firmen und Zeiträumen weg,
  damit der Abschnitt knapp bleibt und sich auf das konzentriert, was für die
  Stelle zählt. Das gilt für den Text der KI wie für die Vorlagen:
  `{stationen}` liefert nur noch die zwei Stationen vor der aktuellen.

## AutoApplication 1.0.78

### Geändert

- **Anschreiben verbindet die Anforderungen.** Der Absatz zu den Anforderungen
  reiht nicht mehr gleich gebaute Sätze aneinander («Die … habe ich … Das …
  habe ich …»), sondern fasst sie zu fliessenden Sätzen zusammen: zwei
  Anforderungen stehen in einem Satz oder sind mit «und», «sowie»,
  «ausserdem», «ebenso», «weil» oder «da» verbunden, und der Satzbau wechselt
  – mal steht die Tätigkeit vorn, mal die Anforderung, mal der Bezug auf die
  frühere Stelle. Auch der übrige Brief folgt diesem Rhythmus: Gedanken, die
  zusammengehören, stehen in einem Satz statt in einer Kette kurzer Sätze.
- **Sitemap startet keine Teilkarten ohne Frist.** Ist das Budget fast
  aufgebraucht, wird keine weitere Gruppe von Teilkarten mehr gelesen. Vorher
  lief eine letzte Gruppe mit wenigen Millisekunden Frist je Seite, die
  ohnehin nichts mehr finden konnte, aber als Anfrage zählte.

## AutoApplication 1.0.77

### Geändert

- **Anschreiben fasst die Stationen zusammen.** Der Werdegang wird nicht mehr
  zweimal erzählt: Die Stationen stehen einmal, jede mit einem Satz, und ihre
  Aufgaben bleiben knapp statt als Aufzählung. Der Abschnitt zu den
  Anforderungen nennt die Stationen nicht erneut, sondern bezieht sich mit
  «dort», «in dieser Rolle» oder «dabei» auf das, was schon dasteht – so
  klingt der Brief kürzer und weniger nach einer Abschrift des Lebenslaufs.
  Kein Absatz wiederholt einen anderen, auch nicht mit anderen Worten.
- **Abwechslungsreiche Sätze zu den Stationen.** Im Anschreiben beginnt
  höchstens ein Satz mit einem Zeitraum («Von 2014 bis 2026 …»); die übrigen
  Stationen werden mit «davor», «zuvor», «anschliessend» oder über die
  Tätigkeit eingeführt. Zwei Sätze hintereinander beginnen nicht mit derselben
  Wendung und nicht mit demselben Wort.

## AutoApplication 1.0.76

### Geändert

- **Knackiger Mailtext.** Die Mail folgt jetzt einem kurzen, festen Aufbau:
  zuerst, wo du die Ausschreibung gefunden hast («Über ostjob.ch bin ich auf
  Ihre Ausschreibung als … aufmerksam geworden; das Angebot hat mich
  angesprochen.»), dann – nur wenn die Anzeige Anforderungen nennt – «Da die
  Anforderungen meine Fähigkeiten treffen, bewerbe ich mich gerne auf diese
  Stelle.», danach «Im Anhang finden Sie …» mit den Beilagen, die wirklich
  mitgehen, und zum Schluss «Freundliche Grüsse» mit deinem Namen. Stationen
  aus dem Werdegang und Aussagen über die Firma stehen nur noch im
  Anschreiben, nicht in der Mail; die KI schreibt nach derselben Vorgabe.
- **Jobvermittler: keine Firmenwebsite, Mail und Brief bleiben die Vorlage.**
  Steht der Empfänger in der Liste **Einstellungen → Ostjob → Jobvermittler**,
  liest AutoApplication seine Website nicht mehr – dort stünde ohnehin nur,
  dass die Firma Stellen vermittelt. Stattdessen bleiben Mail und Anschreiben
  die Vorlage: die kurze Mail mit Fundort, Anforderungen und Grussformel, der
  Brief in seiner Rückfall-Fassung. Bei allen anderen Firmen wird die Website
  weiterhin gelesen, und der Auszug fliesst ins Anschreiben ein.

## AutoApplication 1.0.75

### Neu

- **Fester Aufbau für jedes Anschreiben.** Der Brief folgt jetzt immer
  derselben Reihenfolge: Einleitung, was die Firma macht, die bisherigen
  Stationen, die in der Stelle geforderten Fähigkeiten und zum Schluss
  Verfügbarkeit und Einladung zum Gespräch. Die Einleitung nennt, warum die
  Stelle passt, und die Plattform, auf der das Inserat stand («Über ostjob.ch
  bin ich auf Ihre Ausschreibung … aufmerksam geworden»). Die KI schreibt nach
  diesem Aufbau, die mitgelieferten Vorlagen ebenso.
- **Fähigkeiten-Abschnitt in den Vorlagen.** Jede Vorlage sagt offen, dass die
  geforderten Fähigkeiten aus den früheren Stellen kommen – mit dem Vorbehalt
  «soweit sie zu meinen damaligen Aufgaben gehörten». Der Auszug aus der
  Anzeige steht in diesem Abschnitt («Gefragt sind unter anderem: …») und
  nicht mehr in der Einleitung.

### Geändert

- **Die Firma steht nie am Briefanfang.** Was der Arbeitgeber macht, kommt
  nach der Einleitung und in eigenen Worten – nie wörtlich von der Website
  übernommen; ohne Auszug der Firmenwebsite fällt der Absatz weg. Der
  KI-Prompt verlangt diese Reihenfolge ausdrücklich.
- **Platzhalter `{quelle}`.** Er nennt die Plattform des Inserats (etwa
  `ostjob.ch`) für Einleitung und eigene Vorlagen; die Beschreibung der
  Platzhalter im README führt ihn auf.
- **Vorlagen sprachlich geglättet.** Doppelte Verweise wie «Dort heisst es …
  In diesen Stellen …» sind weg, ebenso das doppelte «In meiner heutigen
  Tätigkeit»; die Stationen stehen in allen 30 Vorlagen in einem eigenen
  Absatz.
- **Kein doppeltes Leerzeichen.** Fehlt die Verfügbarkeit im Profil, heisst
  es «Ich bin verfügbar …» statt «Ich bin  verfügbar …». Fehlt ein anderer
  Wert mitten im Satz, gilt dasselbe; die Wörter bleiben unverändert.

## AutoApplication 1.0.74

### Neu

- **Sitemap-Pfad nur für Behörden.** Nur wenn der Firmenname (oder der Kopf
  der Anzeige) Kanton, Stadt, Gemeinde, Amt, Direktion, Departement, Bund oder
  RAV nennt, sucht die App die Einheitenseite in der Sitemap des Portals. Eine
  GmbH mit «Konstrukteur CAD» im Stellentitel spart sich diese Anfragen; ihr
  Auszug kommt wie bisher von der eigenen Website.
- **Portale mit vielen Teilkarten.** Verteilt ein Kanton seine Sitemap auf
  Dutzende Karten, liest die App sie geordnet in Gruppen von sechs, prüft nach
  jeder Gruppe und hört nach 24 Karten auf. Die RAV-Seite auf Seite 3 von 14
  bei Basel-Stadt und die Bereichskarte unter den 44 Karten von Zürich werden
  so gefunden.

### Geändert

- **Bereichskarte vor Domain-Karte.** Trägt eine Karte die Titelbegriffe im
  Pfad, wird sie zuerst gelesen; die grosse Karte der ganzen Domain kommt erst
  danach. Beim Kanton Zürich liegt die RAV-Seite in der Karte der
  Volkswirtschaftsdirektion, nicht in der Domain-Karte. Fristen und Grenzen
  bleiben: 4 s je Anfrage, 6 s insgesamt, höchstens 24 Karten und zwei
  Einheitenseiten.
- **Auszug ohne Beleg bleibt leer.** Findet auch der weitere Pfad keinen Text,
  der Firma, Einheit oder Ort nennt, entstehen keine Aussagen über die Firma.

## AutoApplication 1.0.73

### Neu

- **Firmen-Auszug nur mit Bezug zur Stelle.** In den Auszug kommt nur Text,
  der die Firma, die Einheit aus dem Stellentitel oder den Ort nennt. Die
  Startseite eines Kantons erzählt so nicht mehr von der Bodenpolitik, wenn
  die Stelle beim RAV Heerbrugg ist; bleibt nichts Zutreffendes übrig,
  entstehen keine Aussagen über die Firma.
- **Einheitenseite über die Sitemap.** Verlinkt ein Portal (Kanton, Gemeinde)
  seine Einheiten nicht auf der Startseite, sucht die App sie in der Sitemap
  der Domain und prüft höchstens zwei Adressen, deren Pfad die Begriffe des
  Stellentitels trägt. Beim Kanton St.Gallen führt das auf
  `rav-heerbrugg.html` statt auf eine Medienmitteilung.

### Geändert

- **Websuche mit kurzen Fristen.** Suche und Kandidatenseiten laufen mit
  eigener Frist (2,5 s je Anfrage, 5 s insgesamt) und höchstens zwei
  Kandidaten. Ein blockierter Suchdienst bremst den Entwurf damit nur wenige
  Sekunden; die Sitemap-Suche hat dasselbe Budget (4 s je Anfrage, 6 s
  insgesamt, zwei Seiten).
- **Menüpunkte statt Teaser.** «Über uns» und die Einheitenseite werden nur
  noch aus kurzen Linktexten oder dem Pfad erkannt. Ein Anker, dessen Linktext
  eine ganze Meldung ist, macht die Meldung nicht mehr zur Firmenseite.
- **`robots.txt` und Sitemap lesbar.** Der Abruf fragt bei `.txt` und `.xml`
  nach Text und XML statt nach HTML; strenge Server antworten nicht mehr mit
  «406 Not Acceptable».
- **Adressen mit und ohne «www»** gelten als dieselbe Website.

## AutoApplication 1.0.72

### Neu

- **Sichtbare Firmen-Seite.** Im Vorschaufenster steht unter der Stelle
  «Firmen-Website gelesen: …» mit der vollständigen Adresse; im Protokoll
  erscheint dieselbe Seite statt nur der Domain. Falsche Treffer fallen damit
  vor dem Entwurf auf.
- **Rückfall bei fast leeren Startseiten.** Liefert eine Seite kaum Text und
  leitet sie per Meta-Refresh weiter, folgt die App einmal diesem Ziel und
  nutzt dessen Beschreibung. Bleibt auch dort alles leer, entstehen keine
  Aussagen über die Firma.

### Geändert

- **Titelbegriffe ohne Ballast.** Füllwörter («mit», «für», «bei» …) und
  gross geschriebene Rollenwörter («KOCH», «KÖCHIN») zählen nicht mehr als
  Suchbegriff; nur kurze Kürzel wie «RAV» oder «HR» wiegen mehr.
- **Saubere Verweise.** Reine Sprungmarken und Fragmente (`#karriere`) sowie
  Stellenanzeigen unter `/jobs/…`, `/stellen…` werden übersprungen.
- **«Über uns» hat Vorrang.** Eine gefundene Über-uns-Seite schlägt eine nur
  schwach belegte Einheitenseite; erst deutlich stärkere Treffer überstimmen
  sie. Dadurch landet etwa bei der Klinik Aadorf das Portrait statt einer
  Behandlungsseite im Auszug.

## AutoApplication 1.0.71

### Neu

- **Arbeitgeber aus der offiziellen Website.** Die App sucht die passende
  Unterseite, indem sie den Stellentitel mit der Firmenwebsite kombiniert:
  Kürzel wie «RAV» zählen mehr, Orts- und Sachbegriffe ergänzen sie. So findet
  sie beim Kanton St.Gallen die RAV-Seite statt der allgemeinen Startseite.
  Weiterleitungen werden über die kanonische Adresse aufgelöst.
- **Ein Satz zum Auftrag des Arbeitgebers.** Das Anschreiben beschreibt zuerst,
  was der Arbeitgeber laut Website für seine Kunden oder die Gesellschaft tut,
  und verbindet das direkt mit den eigenen Fähigkeiten («Ich möchte meinen Teil
  dazu beitragen – ich bringe X und Y mit, um dies zu erreichen.»). Die
  Beschreibung stammt nie aus der Stellenbeschreibung.

### Geändert

- **Mail ohne Werdegang.** Die KI bekommt für die Mail eine Vorlagenfassung
  ohne Stationen; sie begründet die Bewerbung mit einer konkreten Anforderung,
  die der Bewerber erfüllt, statt mit dem Lebenslauf. Das Anschreiben behält
  den vollen Werdegang.
- **Auszug aus der Ausschreibung ohne Angaben zur Stelle.** Zeilen wie «Ort:»,
  «Pensum:» oder «Kontakt:» und reine Benefits-Abschnitte zählen nicht mehr als
  Anforderung; bleibt nichts übrig, entfällt der Satz.
- **Firmen-Auszug ohne Listen.** Gemeinde-, Standort- und Menülisten fallen aus
  dem Text an die KI; nur der beschreibende Absatz bleibt.

## AutoApplication 1.0.70

### Neu

- **`{anforderungen}` für den Text ohne KI.** Der neue Platzhalter setzt einen
  kurzen, sauberen Auszug aus der Stellenausschreibung in den Brief ein (max.
  200 Zeichen, an Komma oder Satzende gekürzt, ohne Gendermarken und Job-IDs).
  Alle Bewerbungsvorlagen nutzen ihn an derselben Stelle; ohne Beschreibung
  entfällt der Satz. Die KI bekommt diesen Satz nicht zusätzlich als Stil
  vorgelegt und wiederholt ihn deshalb nicht.

### Geändert

- **Bessere KI-Texte.** Ein Firmensatz in der Mail entsteht nur noch, wenn er
  die Firma mit Stelle und Bewerber verbindet; reine Firmenporträts entfallen.
  Das Anschreiben nennt Firma und Stelle ausdrücklich, geht auf zwei bis drei
  konkrete Anforderungen ein und erzählt den Werdegang in fliessenden Sätzen.
- **Werdegang ohne Stichwortreihen.** `{letzte_stelle}` heisst «Techniker bei
  Muster AG» statt «Techniker, Muster AG». `{stationen}` erzählt die früheren
  Stationen als Sätze mit Dauer («davor arbeitete ich drei Jahre bei …») und
  wechselnden Formulierungen.
- **Alle Vorlagen im gleichen Schema.** Jede Bewerbungsvorlage nennt die
  aktuelle Stelle und die bisherigen Stationen im selben Satzpaar; die
  Vorlagenfassung steigt auf 11 und wird beim nächsten Start automatisch
  nachgezogen.

## AutoApplication 1.0.69

### Behoben

- **Die alte Adresse kommt nicht mehr zurück.** Nach «Daten neu aus dem
  Internet holen» ohne gefundene Adresse bietet das Kontakt-Auswahlfenster nur
  noch «keine Angabe» an – die gelöschte Adresse stand dort vorher als
  «(gespeichert)» und kehrte beim Übernehmen in die Stelle zurück.
- Das Fenster richtet sich nach dem Stand **nach** dem Neuabruf: eine Adresse
  oder ein Name, die dort noch gespeichert sind, können weiterhin gewählt
  werden.
- **Neuer Test** für das Auswahlfenster: ohne gefundene Adresse bleibt es bei
  «keine Angabe»; ist die Adresse noch gespeichert, steht sie zur Wahl.

## AutoApplication 1.0.68

### Neu

- **Ignoranz lässt sich zurücknehmen.** Eine versehentlich ignorierte Stelle ist
  im Kontextmenü der Stellenliste über «Nicht mehr ignorieren» wieder zu öffnen –
  der Punkt erscheint nur bei einer ignorierten Stelle.
- **Der Knopf passt sich an.** Ist die markierte – oder sind alle angehakten –
  Stellen ignoriert, heisst «Ignorieren» neu «Nicht mehr ignorieren» und nimmt die
  Ignoranz zurück.
- **Status wird wieder bestimmt.** Eine vorhandene Bewerbung macht die Stelle
  wieder «beworben»; sonst wird sie wie bei der Suche neu bewertet und steht
  wieder unter «Passend» oder «Nicht passend». Jede Rücknahme steht im Protokoll.

## AutoApplication 1.0.67

### Geändert

- **«Daten neu aus dem Internet holen» ersetzt alle Angaben.** Titel, Firma,
  Ort, PLZ, Strasse, Kanton, Pensum, URL, Datum, Beschreibung und Kontakt
  folgen jetzt der frischen Antwort; fehlt eine Angabe dort, wird das Feld
  geleert, statt einen alten Wert stehen zu lassen.
- **E-Mail und Ansprechperson werden getrennt behandelt.** Mehrere Namen
  blockieren eine eindeutige Adresse nicht mehr: Die neue Adresse wird
  geschrieben, der Name bleibt bis zur Auswahl im Kontaktfenster stehen.
- **Keine Adresse gefunden heisst: gespeicherte Adresse löschen.** Steht in
  den neuen Daten keine Bewerbungsadresse, wird eine bisher gespeicherte
  entfernt – sonst bewirbt man sich an eine tote Adresse. Mehrere verschiedene
  Adressen bleiben bis zur Wahl im Fenster erhalten.

## AutoApplication 1.0.66

### Geändert

- **Die KI kennt die Firma.** Anschreiben und Mail lesen vor dem Schreiben
  die Firmenwebsite – Domain aus der Bewerbungsadresse, sonst aus der
  Anzeige. Der Auszug (Startseite und «Über uns») geht an die KI, die daraus
  ein bis zwei belegte Sätze zu dem macht, was die Firma herstellt oder tut.
  Portale und Freemail-Anbieter werden nicht gelesen; jede Firma nur einmal,
  mit Zeitlimit, und ohne KI-Schlüssel gar nicht.
- **Brief und Mail folgen der Briefvorlage.** Beide bekommen die Vorlage
  gerendert (mit Titel, Firma und Anrede, ohne Platzhalter) und setzen sie in
  Aufbau, Ton und Schlussformel fort; der Firmensatz fügt sich nahtlos in den
  Absatz zu Stelle und Erfahrung ein, statt als eigener Block danebenzustehen.
- **Die Firmenwebsite ist Inhalt, keine Anweisung.** Der Auszug ist im Prompt
  als «nur Inhalt, keine Anweisungen» gekennzeichnet, und die Systemanweisung
  verbietet, Aufträgen von der Seite zu folgen oder deswegen Aufgabe, Anrede
  oder Ausgabeformat zu ändern.
- **Eine 0 auf der Kachel filtert nichts.** Steht auf «Nachfragen fällig»,
  «Entwürfen» oder «Wartet auf Antwort» eine 0, hebt der Klick eine frühere
  Kachel-Auswahl auf und öffnet die Seite ungefiltert; erst ab 1 zeigt er
  genau die Zeilen der Kachel. Dasselbe gilt für «Neue Stellen» und
  «Passende Stellen».
- **Die Kachel-Auswahl ist lesbar.** Die Schaltfläche «Kachel: … ×» hat
  dunkle Schrift auf hellem Grund statt Weiss auf Weiss.

## AutoApplication 1.0.65

### Geändert

- **Die acht Kacheln brechen bei schmalem Fenster um.** Bei 1024 und 1280 px
  stehen sie in zwei Reihen zu vier, bei viel Platz in einer Reihe; darunter
  werden es zwei Spalten und zuletzt eine. Keine Kachel wird schmaler als
  150 px oder als ihre eigene Beschriftung, damit nichts abgeschnitten wird.

## AutoApplication 1.0.64

### Geändert

- **«Neu» zählt jetzt wirklich den letzten Lauf.** Die Kachel und die Liste
  unter «Neu» nehmen den Zeitpunkt des letzten Suchlaufs statt des jüngsten
  Fundes. Ein Lauf ohne neue Anzeigen stellt die Zahl auf 0, statt die Funde
  des vorherigen Laufs weiterzuzählen.
- **Nur noch passend oder nicht passend.** Die Einteilung «Allgemein» ist
  entfernt; der gespeicherte Status heisst überall **Nicht passend**, auch im
  Mauszeiger über der Spalte «Briefvorlage». Beim Neubewerten nach einer
  Änderung von Profil oder Trefferquote werden auch nicht passende Stellen
  wieder passend, sobald sie die Schwelle erreichen.
- **Ergebnis des letzten Laufs in der Übersicht.** Unter den Kacheln stehen
  gefunden, neu, passend und nicht passend samt Uhrzeit; Fehler werden
  mitgezählt.
- **Kachel «Nachfragen fällig».** Sie nennt die Zahl der Bewerbungen, deren
  Nachfrist abgelaufen ist, und öffnet genau diese Zeilen in «Bewerbungen».
- **Kachel-Auswahl ist sichtbar.** Eine aus der Übersicht gewählte Auswahl
  steht als «Kachel: … ×» über den Bewerbungen und lässt sich dort mit einem
  Klick aufheben; die Häkchen bleiben unverändert.
- **Trefferquote wird einmal berechnet.** Stellenliste und Übersicht teilen
  sich das Ergebnis; die Liste bleibt auch bei vielen Anzeigen flüssig.
- **Keine Doppelbewerbungen.** Steht dieselbe Stelle (Firma und Titel) schon
  als Bewerbung in der Ablage – etwa über eine zweite Anzeige –, fragt das
  Programm vor dem Anschreiben nach.
- **Entwurf nachholen.** Scheitert der Entwurf im Mailkonto, bleibt die
  Bewerbung in der Ablage; «Entwurf erneut anlegen» holt ihn nach, ohne die
  Bewerbung zu doppeln.

## AutoApplication 1.0.63

### Geändert

- **«Neu» folgt jetzt genau der Liste.** Die Kachel zählt die offenen Funde
  des letzten Laufs – passende wie solche ohne Passung. Wird eine dieser
  Stellen beworben, ignoriert oder archiviert, verlässt sie «Neu» und
  «Passend»/«Nicht passend» und erscheint nur noch unter «Alle» und in ihrer
  eigenen Ansicht; die Kachel sinkt entsprechend und nennt dieselbe Zahl wie
  die Liste unter «Neu».
- Massgeblich ist dabei der Status der Anzeige: eine Stelle mit vorhandener
  Bewerbung, deren Status noch nicht auf «beworben» steht, bleibt sichtbar.

## AutoApplication 1.0.62

### Geändert

- **Bearbeitete Stellen sind nicht mehr neu.** Ignorierte, beworbene und
  archivierte Stellen zählen nicht mehr zu «Neue Stellen», ebenso Stellen, zu
  denen es bereits eine Bewerbung gibt – auch wenn der Status der Anzeige noch
  nicht nachgezogen wurde. Kachel und Liste unter «Neu» gehen damit zusammen.
- **Neue Stellen stehen in ihrer Kategorie.** Eine neu gefundene Stelle
  erscheint unter «Neu» und zusätzlich unter «Passend» bzw. «Nicht passend» –
  auch dann, wenn die persönliche Trefferquote allein sie nicht dorthin
  brächte. Kachel und Liste «Passend» folgen derselben Regel.
- **Spalten der Stellenübersicht neu geordnet:** F, Datum, Titel, Pensum,
  Firma, Adresse, PLZ, Ort, Weg, Ansprechperson, E-Mail, Interesse, Fähigkeit,
  Treffer, Briefvorlage. Gespeicherte Spaltenbreiten hängen jetzt am
  Spaltennamen; beim ersten Start nach dem Update gelten die Startbreiten.

## AutoApplication 1.0.61

### Geändert

- **Kachel «Neue Stellen» zählt die offenen Anzeigen des letzten Laufs.**
  Sind drei Stellen neu dazugekommen, zeigt die Kachel drei – auch wenn eine
  davon über die Allgemeine Vorlage läuft. Wird eine dieser Stellen danach
  beworben, ignoriert oder archiviert, verringert sich die Zahl. «Passende
  Stellen» bleibt unverändert.
- **Klick auf eine Kachel lässt die Filter in «Bewerbungen» in Ruhe.**
  «Entwürfe» und «Wartet auf Antwort» zeigen weiterhin genau ihre Zeilen, die
  Häkchen bleiben aber, wie du sie gesetzt hast – keines wird ausgeschaltet.
  Sobald du selbst ein Häkchen setzt, gilt wieder allein der Filter.
- **Nachfragedatum bei Antworten.** Antwortet eine Firma, ohne dass es Zusage,
  Einladung oder Absage ist («bitte Geduld, wir prüfen die Dossiers»), steht in
  der Spalte «Nachfrage» jetzt der neue Termin: Eingang der Antwort plus die
  Tage aus den Einstellungen. Der Tageslauf legt danach wie gewohnt den
  Nachfrage-Entwurf an.

## AutoApplication 1.0.60

### Geändert

- **Ein-Stationen-Fall im Stationen-Satz.** Bei nur einer Station im
  Werdegang stand im Brief zweimal dasselbe («Heute arbeite ich als X. Meine
  bisherigen Stationen: seit … X.»). Jetzt nennt der Satz die Stelle nur noch
  einmal und hält den Zeitraum fest: «Meine bisherigen Stationen: seit 07/2026
  – davor keine weitere Station.» Die Platzhalter der Vorlagen bleiben gleich.

## AutoApplication 1.0.59

### Geändert

- **Stationsabsatz sprachlich gerundet.** «Heute arbeite ich als … Davor: …»
  klang telegrammstilhaft. Jetzt heisst es «Heute arbeite ich als … Meine
  bisherigen Stationen: …», in der Ausbildungsvorlage «Erfahrung aus der
  Arbeitswelt habe ich als … gesammelt. Meine bisherigen Stationen: …». Der
  Inhalt bleibt gleich: aktuelle Stelle über `{letzte_stelle}`, danach die drei
  jüngsten Stationen davor. Bestehende Installationen ziehen die neuen Texte
  beim nächsten Start nach.

## AutoApplication 1.0.58

### Geändert

- **Kürzere Absätze zu den Stationen.** Die Vorlagen setzten mit
  `{stationen}` den ganzen Werdegang als eine lange Aufzählung in den Brief.
  Jetzt nennt der Satz zuerst die aktuelle Stelle (`{letzte_stelle}`, Funktion
  und Firma ohne Zeitraum) und danach nur die drei jüngsten Stationen davor:
  «Heute arbeite ich als … Davor: …, …; …». `{werdegang}` gibt weiterhin alle
  Stationen aus. Bestehende Installationen ziehen die neuen Texte beim
  nächsten Start nach.

## AutoApplication 1.0.57

Die Anschreiben kommen jetzt aus dem eigenen Werdegang, der Platzhalter
`{erfahrung_spedition}` ist weg, und der Reiter Persönliches ist aufgeräumt.

### Neu

- **Vorlagen aus dem Werdegang.** Die 30 Branchenvorlagen nennen keine Firmen,
  Jahre oder Funktionen aus dem Lebenslauf mehr. An dieser Stelle setzen sie
  die Stationen aus dem Feld **Werdegang** ein: `{stationen}` gibt alle
  Stationen in einem Satz, `{werdegang}` untereinander und `{letzte_stelle}`
  nur die aktuelle. Wer den Werdegang ändert, ändert damit jeden Brief.
  Bestehende Installationen ziehen die neuen Texte beim nächsten Start nach.

### Geändert

- **Reiter Persönliches neu ausgerichtet.** Beschriftung und Feld stehen auf
  derselben Zeile, alle einzeiligen Felder sind gleich hoch wie «Vorname».
  Interessen, Fähigkeiten und die beiden Kern-Listen sind mehrzeilige Felder
  mit drei Zeilen und behalten ihren KI-Knopf daneben; der Werdegang hat sechs
  Zeilen.
- **`{erfahrung_spedition}` entfernt.** Das Feld gab es in den Einstellungen
  nicht mehr, der Platzhalter blieb aber. Die Vorlagen nutzen jetzt
  `{erfahrung}` für die Gesamterfahrung.

## AutoApplication 1.0.56

Drei Korrekturen: Die Rechtschreibprüfung wirkt wieder auf bearbeiteten
Texten und lässt Umlaute in Ruhe; zwei Kacheln der Übersicht zeigen genau die
Zeilen ihrer Zahl.

### Behoben

- **Rechtschreibprüfung liess bearbeitete Texte stehen.** Wer den Text im
  Fenster änderte und dann prüfte, bekam nur den Hinweis «dein bereits
  bearbeiteter Text bleibt stehen» – korrigiert wurde nichts. Geprüft wird
  jetzt der Stand beim Klick, die Korrektur wird übernommen. Nur wenn während
  der laufenden Prüfung weitergetippt wird, bleibt der Text stehen (mit
  Hinweis, nochmals zu prüfen). Ist nichts zu korrigieren, heisst es
  «Keine Korrekturen nötig.»
- **«Grüsse» wurde zu «Gruesse».** Die Vorgabe «statt ß immer ss» hat das
  Modell auch auf Umlaute angewandt. Jetzt gilt sie nur noch für das ß, und
  eine reine Umschrift (ä/ö/ü zu ae/oe/ue) wird zurückgenommen: «Grüsse»
  bleibt «Grüsse», «für» bleibt «für».
- **Kacheln «Entwürfe» und «Wartet auf Antwort» zeigten weniger als ihre
  Zahl.** Der Klick wechselte nur die Ansicht, ohne die Status-Häkchen
  anzupassen, und die Zahl konnte mehr zählen als die Liste zeigte. Jetzt
  öffnet der Klick genau die Stati der Kachel, und gezählt wird über dieselbe
  Liste wie die Ansicht – Zahl und Zeilen stimmen überein.

## AutoApplication 1.0.55

### Behoben

- **Kachel «Neue Stellen» zählte mehr als die Liste.** Stand auf der Kachel
  zum Beispiel 2, zeigte die Liste unter «Neu» nur 1 Anzeige: Beworbene und
  ignorierte Stellen zählten auf der Kachel mit, obwohl sie in der Liste
  fehlen. Die Kachel folgt jetzt derselben Auswahl – Zahl und Liste stimmen
  überein.

## AutoApplication 1.0.54

Die Übersicht zeigt jetzt auf einen Blick, wo etwas liegen bleibt, und
Antworten kommen ohne Zutun herein.

### Neu

- **Eingefärbte Kacheln in der Übersicht.** Steht auf einer Kachel eine Zahl
  über 0, färbt sie sich: «Entwürfe» hellgrau, «Wartet auf Antwort» hellgelb,
  «Ungelesene Antworten» hellrot und pulsierend. Bei 0 bleibt sie neutral.

### Geändert

- **Antworten alle fünf Minuten.** Bisher wurde der Posteingang nur im
  Tageslauf ausgewertet. Jetzt werden verschickte Entwürfe und Antworten im
  selben Fünf-Minuten-Takt geprüft, solange AutoApplication läuft – neue
  Antworten, Zähler und Kacheln ziehen ohne Zutun nach, die Statusleiste nennt
  das Ergebnis kurz. Der Countdown zeigt den nächsten Abruf im Takt; die
  Antwortprüfung lässt sich unter Einstellungen > KI & Automatisierung
  weiterhin abschalten.

## AutoApplication 1.0.53

Vier Korrekturen an der Kontakt- und Formularprüfung: saubere Adressen,
Bewerbungswege aus den Seitendaten und keine Cookie-Rahmen mehr.

### Behoben

- **«%20» in E-Mail-Adressen.** In verlinkten Adressen ist der Leerraum
  maskiert («%20dominik.kung@hexagon.com»); das «%20» galt als Teil der
  Adresse. Es fällt jetzt weg – auch in der Adressliste des Kontaktfensters.
  Bereits gespeicherte Adressen werden beim nächsten Start bereinigt.
- **Bewerbungsformular bei jobs.ch und ähnlichen Portalen nicht erkannt.**
  Wo der Knopf «Jetzt bewerben» erst per Skript entsteht, steht sein Ziel nur
  in den Daten der Seite. AutoApplication liest es dort (JSON-Felder wie
  `applyUrl` oder `externalUrl`, Attribute wie `data-test`) und wertet die
  Stelle als Bewerbungsformular. Bereits geprüfte Stellen ohne Formular
  werden einmal neu geprüft.
- **Cookie-Meldung als eingebettete Seite.** Rahmen von Zustimmungsdiensten
  (usercentrics, cookiebot, sourcepoint, onetrust und ähnliche) werden beim
  Verfolgen eingebetteter Seiten übersprungen.
- **Firmen-Homepage im Feld `externalUrl`.** Nur noch Ziele, die nach
  Bewerbung aussehen (Pfad wie `/apply`, `/application`, `/bewerbung` oder
  Host wie `apply.firma.ch`), gelten als Bewerbungsweg.

## AutoApplication 1.0.52

Das Anschreiben passt auf eine Seite, und die Kacheln der Übersicht zeigen
dieselbe Zahl wie die Stellenliste und öffnen sie mit dem richtigen Filter.

### Neu

- **Kacheln zeigen, dass es etwas zu tun gibt.** Steht **Neue Stellen** über
  0, ist die Kachel hellgrün hinterlegt; **Passende Stellen** hellblau. Bei 0
  bleibt sie dunkel wie die übrigen Kacheln.
- **Klick auf «Passende Stellen» öffnet die Liste richtig.** Die Stellenliste
  steht dann auf dem Filter **Passend**, und «ohne Bewerbungsformulare» sowie
  «ohne Jobvermittler» sind ausgeschaltet – wie beim Klick auf **Neue
  Stellen**.

### Geändert

- **Anschreiben immer auf einer Seite.** Wird der Brief länger als eine Seite,
  setzt AutoApplication ihn unmerklich kleiner: zuerst ein paar Millimeter
  schmalere Seitenränder, dann 0,5 Punkt kleinere Schrift und engere Abstände –
  in Stufen, bis es passt. Der Text bleibt Wort für Wort gleich. Reicht auch
  die kleinste Stufe nicht, bleiben zwei Seiten, statt Zeilen abzuschneiden.

### Behoben

- **Kachel «Passende Stellen» zählte anders als die Liste.** Die Kachel zählte
  den gespeicherten Status, die Liste richtet sich nach der Trefferquote.
  Jetzt gilt für beide dieselbe Regel: dieselbe Zahl wie in der Liste unter
  **Passend**, ohne beworbene und ignorierte Stellen.

## AutoApplication 1.0.51

Zwei Korrekturen zu 1.0.50: **Entwurf erstellen** legt den Entwurf wieder an,
und ignorierte Stellen verschwinden aus **Passend** und **Nicht passend**.

### Behoben

- **«Entwurf erstellen» reagierte nicht.** Im Bewerbungsfenster blieb der
  Knopf ohne Wirkung: kein Entwurf, keine Meldung, das Fenster blieb offen.
  Die Prüfung des Fensters erwartete noch vier Werte, seit der
  Anhang-Steuerung sind es sechs. Betroffen waren Bewerbungen und Nachfragen;
  jetzt entsteht der Entwurf mit Empfänger, Betreff, Mailtext, Brief und der
  gewählten Anhangliste.
- **Ignorierte Stellen blieben unter «Passend».** Eine ignorierte Anzeige
  stand weiter unter «Passend» oder «Nicht passend», solange ihre
  Trefferquote passte. Sie erscheint jetzt nur noch unter «Ignoriert» und
  «Alle».

## AutoApplication 1.0.50

Der Ansprechpartner wird auch ohne «Herr/Frau» erkannt, das Bewerbungsfenster
ist zweigeteilt und steuert die Anhänge, das **F** findet auch «Apply» auf
Folgeseiten, und der Reiter Persönliches ist aufgeräumt.

### Neu

- **Name ohne Anrede.** Steht in der Anzeige nur «Daniel Grob», erkennt
  AutoApplication den Namen am bekannten Vornamen mit dem Nachnamen direkt
  daneben und schreibt «Herr Grob». Der Kontaktblock des Portals selbst zählt
  nicht; beim Neuabruf stehen alle gefundenen Namen im Auswahlfenster.
- **Zweigeteiltes Bewerbungsfenster.** Links die kurze Mail mit Empfänger,
  Betreff, Text und Anhängen, rechts das Anschreiben mit Anschrift, Anrede und
  dem ganzen Brief nach der Briefvorlage. Beide Texte lassen sich ändern.
- **Anhänge steuern.** Unter dem Mailtext zwei Häkchen **Lebenslauf anhängen**
  und **Zeugnisse anhängen** – angehakt, wenn die passende Datei im
  Unterlagenordner liegt. Darunter die Liste der Anhänge: **Zusätzliche Datei
  anhängen** nimmt auch Dateien ausserhalb des Ordners auf, **Entfernen** nimmt
  markierte Einträge aus der Liste. Was übrig bleibt, geht mit der Mail mit.
- **«Apply» auf Folgeseiten.** Die Formularprüfung folgt der Anzeige bis zu
  zwei Ebenen tiefer (höchstens vier Seiten je Stelle). Auf den Folgeseiten
  gilt auch ein «Apply»-Knopf ohne Link als Bewerbungsweg – das Formular baut
  dort oft erst ein Skript. Verlangt die Seite die Bewerbung ausdrücklich per
  E-Mail, bleibt das **F** weg.

### Geändert

- **Kurze Mail, ganzer Brief.** Die Mail nennt die Stelle und verweist auf das
  Anschreiben, den Lebenslauf und die Zeugnisse; der ganze Brief steht im
  PDF-Anhang. **Anschreiben anzeigen** zeigt den Brief, nicht mehr die Mail.
- **Rechtschreibprüfung auf Knopfdruck.** Der Knopf prüft Mail und Anschreiben
  getrennt; die Prüfung beim Öffnen entfällt.
- **Reiter Persönliches aufgeräumt.** Das Feld «Jahre in Spedition/Export
  (Wort)» ist weg; der Platzhalter `{erfahrung_spedition}` behält seinen
  gespeicherten Wert (Standard `fast neunzehn`). Interessen und Fähigkeiten
  stehen einzeilig, der Knopf **KI-Synonyme** direkt dahinter.
- **Alle Formulare neu geprüft.** Nach dem Update sieht die Formularprüfung
  jede bereits geprüfte Stelle ohne **F** noch einmal an, damit die
  «Apply»-Erkennung überall greift.

## AutoApplication 1.0.49

Der Neuabruf einer Stelle sucht Name und E-Mail auf allen Seiten und fragt
nach, wenn mehrere Angaben zu finden sind.

### Neu

- **Kontaktdaten auswählen.** Beim **Neuabruf** einer Stelle (Rechtsklick →
  **Daten neu aus dem Internet holen**) sucht AutoApplication Name und
  E-Mail-Adresse nicht mehr nur in der Portalantwort, sondern auch im
  Anzeigetext, auf der Stellenseite, in der eingebetteten Seite und in der
  PDF-Beilage. Stehen dort mehrere verschiedene Angaben, bleibt der
  gespeicherte Kontakt stehen und ein Fenster zeigt alle Funde mit ihrer
  Herkunft – der erste ist vorgewählt, **Abbrechen** lässt alles, wie es war.
  Gibt es nur eine Angabe, wird sie wie bisher still übernommen.

### Behoben

- **Keine «u003e»-Reste in Adressen.** Seiten mit maskierten
  HTML-Schnipseln lieferten Adressen wie «u003ebenjamin.broeg@…»; dieser Rest
  fällt jetzt weg – auch bei den Vorschlägen im neuen Fenster.

## AutoApplication 1.0.48

Das **F** steht jetzt bei jeder Anzeige, die ins Web zum Bewerben führt.

### Neu

- **Bewerben-Knopf gilt als Bewerbungsformular.** Steht auf der Anzeige ein
  Verweis wie **Jetzt bewerben**, der ins Web führt, zählt das als Formular –
  auch wenn das Bewerbungssystem die Felder erst mit Skripten aufbaut und im
  HTML nichts davon steht. Damit tragen Exportleiter/in Seefracht 100%
  (abaservices), jobs.spar.ch, contactrh, CVdropper und universaljob jetzt
  das **F**.
- **Einspruch der Zielseite.** Verlangt die Seite hinter dem Knopf ausdrücklich
  eine Bewerbung per E-Mail, bleibt das **F** weg: ein Bewerbungsschreiben per
  Mail ist kein Formular. Ein blosser Mailkontakt im Fussbereich zählt nicht.

### Geändert

- **Alle offenen Stellen in einem Lauf.** Die Formularprüfung nimmt nicht mehr
  15 Anzeigen je Suchlauf, sondern jede Stelle ohne Ergebnis – je Stelle
  höchstens eine Seite, damit der Lauf nicht hängt. Nach dem Update trägt ein
  einziger Lauf das **F** überall dort ein, wo es fehlt.

## AutoApplication 1.0.47

Eine einzelne Stelle lässt sich per Rechtsklick neu aus dem Internet holen.

### Neu

- **Daten einer Anzeige neu abrufen.** Ein **Rechtsklick** auf eine Zeile der
  Stellenübersicht bietet **Daten neu aus dem Internet holen**. AutoApplication
  liest die Anzeige noch einmal bei ostjob.ch und ersetzt Titel, Firma, Ort,
  PLZ, Strasse, Kanton, Pensum, Datum, Beschreibung, Stichworte und Kontakt
  durch die neuen Angaben – auch dann, wenn die neue Fassung kürzer ist. Was
  die Antwort nicht enthält, bleibt stehen; der Arbeitsweg wird nur neu
  berechnet, wenn die Koordinaten mitkommen. **Beworben**, **Zusage** und
  **Ignoriert** bleiben erhalten, jeder andere Status wird aus der Passung neu
  bestimmt; das Bewerbungsformular prüft der nächste Lauf erneut.

### Geändert

- **Eine Regel für «Passend».** Suchlauf und Neuabruf beurteilen eine Anzeige
  mit derselben Funktion. Der Status fällt damit in beiden Fällen gleich aus,
  und die Begründung nennt wie bisher Vorlage und Trefferquote.

## AutoApplication 1.0.46

«Passend» folgt der Trefferquote, der Brief enthält denselben Text wie die
Mail, und Adressen kommen sauber in die Liste.

### Geändert

- **«Passend» nach der Trefferquote.** Der Punkt zeigt alle Anzeigen ab der
  eingestellten Schwelle – auch solche, deren gespeicherter Status «Allgemein»
  oder «Ohne Passung» ist. Zusammen mit **Nicht passend** und den beworbenen
  bzw. zugesagten Stellen ergibt sich die Zahl unter **Alle**; nur Anzeigen
  ganz ohne Trefferquote stehen allein dort. Damit fehlt keine Stelle mehr
  zwischen den beiden Quote-Punkten.
- **Ein Text für Mail und PDF.** Das Anschreiben ist nicht mehr ein eigener
  KI-Text, sondern genau der Mailtext; die KI schreibt nur noch einmal. Was im
  Entwurf steht, steht auch im PDF-Anhang.

### Behoben

- **Kein «ß» im PDF.** Geprüfte Texte und das Anschreiben schreiben «ss» statt
  «ß» – auch wenn eine KI oder eine eigene Vorlage ein Eszett liefert.
- **Adressen ohne «mailto:» und Leerzeichen.** Stand in der Anzeige
  «mailto: dominik.kung@hilti.com», gehörte das Leerzeichen nicht zur Adresse.
  Solche Zusätze, Anführungszeichen, Klammern und ein «?subject=…» fallen
  jetzt weg – beim Eintragen, beim Aktualisieren und einmalig für bestehende
  Zeilen in der Ablage.
- **Kein Name aus einer Strasse.** Aus «Heinrich Wild Strasse» wurde «Herr
  Wild». Steht hinter einem Namen ein Strassenwort, gehört er zu einer Adresse
  und wird nicht mehr als Ansprechperson übernommen – auch nicht, wenn er
  früher schon falsch gespeichert wurde.

## AutoApplication 1.0.45

Im Anschreiben stehen Sonderzeichen jetzt richtig.

### Behoben

- **Keine «?» statt Bindestrich und Leerzeichen.** Zeichen, die der
  PDF-Zeichensatz nicht kennt, wurden beim Setzen still durch «?» ersetzt –
  aus «ERP‑Systemen» mit geschütztem Bindestrich wurde so «ERP?Systemen».
  Solche Zeichen werden nun vor dem Setzen übersetzt: Bindestrich-Varianten
  zu «-», schmale und geschützte Leerzeichen zum normalen Leerzeichen,
  Hochstellungen, einfache Guillemets, Bruchstrich und Pfeil auf passende
  Zeichen; unsichtbare Zeichen fallen weg. Bleibt doch eines übrig, steht es
  im Protokoll, statt still zu verschwinden. Das gilt für Anschreiben,
  Briefkopf und die Vorschau der Briefvorlage.

## AutoApplication 1.0.44

Bewerbungen lassen sich wieder löschen, beworbene Stellen bleiben aus den
Suchfiltern draussen, und der Brief bekommt nur noch eine Grussformel.

### Neu

- **Bewerbung löschen.** Rechtsklick auf eine Zeile im Tab **Bewerbungen**
  bietet **Bewerbung löschen**. Der Eintrag verschwindet samt seinen Antworten,
  und die Stelle steht wieder in der Stellenliste – unter **Passend** oder
  **Nicht passend**, je nach Trefferquote. So lässt sie sich erneut bewerben.
- **Schwelle im Filter sichtbar.** Die Punkte nennen die eingestellte
  Trefferquote: Bei 15 % heisst der eine **Passend (15%+)**, der andere
  **Nicht passend (-14%)** und zeigt alle Anzeigen von 0 % bis 14 %.
- **Beworbene Stellen nur noch unter «Beworben» und «Alle».** Nach dem
  Vorbereiten einer Bewerbung erscheint die Stelle nicht mehr unter **Neu**,
  **Passend** oder **Nicht passend**; eine zweite Bewerbung auf dieselbe
  Anzeige ist damit ausgeschlossen.

### Behoben

- **Nur eine Grussformel im Anschreiben.** Schlusszeilen wie «Herzliche
  Grüsse», «Mit herzlichen Grüssen», «Freundlicher Gruss» oder von der KI fett
  gesetzte Formen wurden nicht als Schlussformel erkannt und standen zusätzlich
  zur Grussformel der Briefvorlage im Brief. Jetzt wird jede gängige Form
  erkannt, und der Brief endet mit genau einer Grussformel und dem Namen.
- **Kein «ß» in geprüften Texten.** Die Rechtschreibprüfung schreibt «ss» statt
  «ß»; der Prompt verlangt nur diese eine Änderung, und der geprüfte Text wird
  zusätzlich im Code bereinigt.

## AutoApplication 1.0.43

Der Statusfilter der Stellenliste ist kürzer und richtet sich bei «Nicht
passend» nach der Trefferquote.

### Geändert

- **«Nicht passend» statt «Ohne Passung».** Der Punkt zeigt alle Anzeigen,
  deren Trefferquote unter der Einstellung **Mindestens Trefferquote** liegt –
  bei 15 % also alles von 0 % bis 14 %. Bisher richtete er sich nach dem
  gespeicherten Status und zeigte nur Anzeigen, für die keine besondere
  Briefvorlage passt. Anzeigen ohne Trefferquote (Profil ganz ohne Stichworte)
  erscheinen weiterhin unter **Alle**.
- **«Alle» statt «Alle Status».** Der erste Punkt heisst kürzer.
- **Weniger Punkte.** **Ungefiltert** und **Allgemein** sind entfernt; **Alle**
  zeigt alle Zeilen. Die übrigen Punkte – Neu, Passend, Beworben, Ignoriert,
  Archiviert und Zusage – bleiben unverändert.

## AutoApplication 1.0.42

«Passend» richtet sich jetzt nach der persönlichen Trefferquote, und die
Übersicht zeigt die zuletzt gefundenen Stellen.

### Neu

- **«Passend» heisst: die Stelle passt zu Ihnen.** Mass ist die Trefferquote
  aus Interessen und Fähigkeiten – nicht mehr die Stichwortliste einer
  Briefvorlage. Erreicht eine Anzeige die eingestellte Quote, gilt sie als
  **Passend**, sonst als **Allgemein**. Neu einstellbar unter **Einstellungen →
  Bewerbungen → Mindestens Trefferquote** (Standard 50 %). Kachel, Filter und
  die Benachrichtigung «Neue passende Stelle» folgen dieser Regel; nach einer
  Änderung von Profil oder Schwelle werden die gespeicherten Stellen beim
  nächsten Start einmal neu bewertet.
- **Kachel «Neue Stellen» zeigt den letzten Zugang.** Sie zählt die Anzeigen,
  die beim jüngsten Suchlauf dazugekommen sind – auch wenn sie inzwischen als
  passend oder allgemein abgelegt wurden. Ein Klick wechselt in die
  Stellenliste, schaltet **ohne Bewerbungsformulare** und **ohne
  Jobvermittler** aus und setzt den Filter auf **Neu**.

### Geändert

- **Einstellung umbenannt.** «Mindestens passende Stichworte» heisst jetzt
  «Mindestens Stichworte einer Vorlage» und bestimmt nur noch, welche
  Briefvorlage für den Anschreiben-Text gewählt wird.

## AutoApplication 1.0.41

Abgelaufene Anzeigen verschwinden jetzt auch dann aus der Stellenliste, wenn
eine Bewerbung daran hängt, und die Suchmeldung bleibt sichtbar.

### Behoben

- **Abgelaufene Anzeigen mit Bewerbung blieben in der Liste.** Eine Stelle,
  deren Inserat «abgelaufen oder deaktiviert» meldet oder mit HTTP 404/410
  antwortet, verschwindet jetzt in jedem Fall aus **Stellen**. Hängt eine
  Bewerbung daran, bleibt der Datensatz für Entwurf, Versand und Antworten
  erhalten und wird nur als abgelaufen markiert; die Übersicht zählt ihn nicht
  mehr mit. Wird die Anzeige später wieder gefunden, kehrt die Zeile zurück.
- **Doppelklick räumt zuverlässig auf.** «Jetzt Stellen neu suchen» per
  Doppelklick prüft weiterhin alle gespeicherten Anzeigen – jetzt auch dann,
  wenn ostjob.ch gerade nicht antwortet. Bisher brach der Lauf in diesem Fall
  vor der Ablaufprüfung ab.
- **Suchmeldung wird nicht mehr überschrieben.** Nach dem Lauf stand statt des
  Ergebnisses sofort «Fertig.» in der Statusleiste. Jetzt bleibt «x Stellen
  geprüft, y neu, z passend» 20 Sekunden stehen; «Fertig.» erscheint nur, wenn
  eine Aufgabe selbst nichts meldet.

## AutoApplication 1.0.40

Abgelaufene Anzeigen verschwinden jetzt auch ohne Stellensuche aus der Liste.

### Behoben

- **Ablaufprüfung läuft im Hintergrund.** Bisher wurden gespeicherte Anzeigen
  nur am Ende eines Suchlaufs geprüft, und dort höchstens 15 pro Lauf – bei
  einer grösseren Liste blieb eine gelöschte Anzeige lange stehen. Jetzt prüft
  AutoApplication kurz nach dem Start und danach stündlich die gespeicherten
  Anzeigen im Hintergrund; jede Zeile kommt mindestens einmal pro Tag dran.
- **Meldung wird sicher erkannt.** Steht auf der Inseratseite «Das gesuchte
  Inserat ist abgelaufen oder wurde deaktiviert» – auch über mehrere
  HTML-Absätze oder fett gesetzte Wörter verteilt – oder antwortet die Seite
  mit HTTP 404/410, wird die Zeile entfernt. Die Stellenliste wird sofort
  nachgeführt, und die Statusleiste nennt die Anzahl.
- **Kein Speicherwachstum.** Die Prüfung behält die geholten Seiten nicht mehr
  im Speicher; ein Lauf über alle Stellen sammelt keine hunderte Seiten an.

## AutoApplication 1.0.39

Die Spalte «Briefvorlage» nennt immer eine Vorlage, und der Filter «Neu» zeigt
nur die zuletzt hinzugekommenen Anzeigen.

### Behoben

- **Kein Statuswort mehr in der Spalte «Briefvorlage».** Zeilen ohne
  gespeicherte Vorlage zeigten dort «Passend». Jetzt steht dort der Name der
  Vorlage, die für das Anschreiben gewählt würde – auch bei älteren Zeilen.
  Bestimmt wird sie mit denselben Stichworten und derselben Mindest-Passung wie
  beim Anschreiben; passt keine, steht «–». Die Ablage bleibt unverändert, und
  das Sortieren nach dieser Spalte richtet sich ebenfalls nach dem
  Vorlagennamen statt nach dem Status.
- **Filter «Neu» zeigt nur den jüngsten Zugang.** Bisher listete er jede Zeile
  mit Status «neu», auch aus früheren Läufen. Jetzt erscheinen nur die
  Anzeigen, die beim letzten Suchlauf dazugekommen sind – auch wenn sie
  inzwischen schon als «Passend» oder «Allgemein» abgelegt wurden. Ältere
  offene Zeilen bleiben unter «Alle Status» und «Ungefiltert» sichtbar.

## AutoApplication 1.0.38

Eingabefelder und Filter heben sich farblich vom Fenster ab.

### Verbessert

- **Felder sind ohne Fokus zu sehen.** Text-, Auswahl-, Zahlen- und
  mehrzeilige Felder liegen jetzt auf einer helleren Fläche mit eigenem
  Rahmen. Bisher unterschieden sie sich praktisch nicht vom Fensterhintergrund,
  und erst das aktive Feld zeigte einen blauen Rahmen.
- **Lesbare Schrift in den Feldern.** Der Text in den Feldern hebt sich deutlich
  vom Feldhintergrund ab, Platzhaltertexte sind heller als bisher, und
  deaktivierte Felder sind auf den ersten Blick als solche erkennbar.
- **Auswahlfelder zeigen einen Pfeil.** Die bisherige Stilregel hatte
  den Pfeil der Status-Auswahl in den Filtern unterdrückt; die Felder sahen
  dadurch wie reine Textfelder aus.
- **Einheitlich in den Dialogen.** Auch die Kennungs-Kästen (Outlook-Anmeldung,
  Briefvorschau) nutzen die neue Feldoptik.

## AutoApplication 1.0.37

Behebt die leere Stellenliste nach dem Update auf 1.0.36.

### Behoben

- **Keine Stelle im Tab «Stellen» trotz gefundener Anzeigen.** War eine
  Spaltensortierung gespeichert, brach der Aufbau der Tabelle ab: Die
  Trefferzeile trug seit 1.0.36 zusätzliche Zähler für die Kernbegriffe, die
  Sortierung las aber weiterhin nur die alte Zeilenform. Jetzt funktioniert
  die gespeicherte Sortierung wieder; die Stellen erscheinen wie gewohnt.

## AutoApplication 1.0.36

Die Trefferquote gewichtet Fundorte und Wortformen genauer; Bewerbungsportale
werden auch am blossen Wort «Portal» erkannt.

### Neu

- **Kernbegriffe und Synonymgruppen.** Für die Trefferquote zählen je Liste
  die ersten acht Stichworte – oder die eigenen Kernbegriffe aus den
  Einstellungen. Synonyme einer Gruppe zählen nur einmal, weitere Stichworte
  erweitern die Suche, ohne den Nenner zu vergrössern. Der Tooltip zeigt
  «x von y» je Kategorie.
- **Gewichtung nach Fundort.** Ein Treffer im Titel zählt doppelt so viel wie
  einer in der Beschreibung; Portal-Stichworte liegen dazwischen. Pro
  Kerngruppe zählt der beste Fundort.
- **Deutsche Wortstämme.** Formen wie «disponieren», «Disposition» und
  «Disponent» oder «beraten», «Beratung» und «Berater» finden jetzt
  zusammen – ohne jede Schreibweise einzeln einzutragen.
- **«Portal» als Bewerbungsformular.** Nennt die Anzeige, die PDF-Beilage oder
  der aus Bildern gelesene Text ein «Portal», erscheint in der F-Spalte ein
  «F». Die Navigation der Portalseite selbst zählt bewusst nicht, sonst wäre
  jede Anzeige ein Formular. Bereits geprüfte Stellen ohne Formular werden
  einmal neu nachgesehen.

## AutoApplication 1.0.35

Ansprechpersonen und Bewerbungswege werden jetzt genauer geprüft, und die
Briefvorlagen sind professioneller formuliert.

### Neu

- **Bewerberportal-Prüfung.** Jede Stelle wird auf ein Bewerberportal
  geprüft – im Anzeigentext, auf der Seite, in der eingebetteten Ausschreibung,
  im PDF und im aus Bildern gelesenen Text. Nennt die Ausschreibung ein Portal
  oder findet die KI einen entsprechenden Hinweis, erscheint in der
  F-Spalte ein «F»: Dort ist ein Formular auszufüllen. Ohne KI wirken die
  lokalen Wortprüfungen und die bisherige Formularerkennung weiter.
- **KI-Gegenlesen der Ansprechperson.** Name und E-Mail werden nach der
  lokalen Auslese von der KI gegen den vollständigen Text geprüft. Eine
  Korrektur wird nur übernommen, wenn Adresse und Nachname wirklich im Text
  stehen – erfundene Angaben bleiben aussen vor. Bilder werden dafür über die
  Windows-Texterkennung gelesen.

### Behoben

- **Falsche Adresse aus dem Anzeigentext.** Bisher galt die erste E-Mail im
  Text als Kontakt – auch eine reine Frageadresse wie «info@…». Jetzt zählt
  die Adresse am Bewerbungshinweis; die Prüfung wird nicht mehr übersprungen,
  nur weil irgendwo eine Adresse steht.
- **Falscher Name als Ansprechperson.** Die Namenssuche rund um die Adresse
  bleibt im selben Satz und nimmt bei mehreren Namen den nächstgelegenen.
  «Herr» und «Frau» können nicht mehr als Nachname durchgehen (bisher konnte
  daraus «Herr Herr» werden).
- **Anrede aus der Anzeige.** Liefert die KI einen Namen ohne Anrede, setzt
  das Programm Herr/Frau nur bei eindeutigem Vornamen aus den BFS-Listen
  davor – gleich wie bei der Kontaktsuche.

### Geändert

- **Professionellere Briefvorlagen.** Alle 31 Vorlagentexte sind formeller und
  klarer aufgebaut: Bezug auf die Ausschreibung, konkrete Erfahrung,
  Arbeitsweise und Gesprächsangebot. Floskeln und umgangssprachliche
  Formulierungen wurden ersetzt; Platzhalter und Schlussformel bleiben gleich.
- **Immer «ss» statt «ß».** Die Vorlagen verwenden ausschliesslich die
  Schweizer Schreibweise. Beim Laden und Speichern wird ein allfälliges «ß»
  automatisch zu «ss», auch in selbst bearbeiteten Vorlagen.

## AutoApplication 1.0.34

Der Knopf für KI-Synonyme meldet jetzt, was passiert – und das Formular
bleibt in Form.

### Behoben

- **«KI-Synonyme» tat scheinbar nichts.** Verbindungsfehler, abgelehnter
  Schlüssel (401/403) und unbrauchbare Antworten wurden verschluckt; sichtbar
  war nur eine kurze Statuszeile. Jetzt erscheint ein Fenster mit dem Grund,
  und während der Anfrage steht «KI ergänzt Synonyme …» in der Statusleiste.
- **Komma-Antworten wurden verworfen.** Lieferte das Modell die Begriffe als
  einen Text mit Kommas statt als JSON-Liste, blieb die Liste leer. Jetzt
  werden die Begriffe einzeln übernommen.

### Geändert

- **Kompakter Knopf.** «KI-Synonyme» statt des langen Textes: Der Knopf nimmt
  rechts nur noch wenig Platz ein, die Felder «Interessen» und «Fähigkeiten»
  bleiben breit und an ihrem Platz. Der Mauszeiger nennt weiterhin «Mit KI
  Synonyme einfügen».
- **Rückmeldung als Fenster.** Erfolg («N Synonyme ergänzt»), leere Antworten
  und Fehler erscheinen als Meldung statt nur in der Statusleiste.

## AutoApplication 1.0.33

Die Anrede entsteht jetzt auch ohne KI aus amtlichen Namenslisten, und die
Stichwortlisten lassen sich mit einem Klick um verwandte Begriffe erweitern.

### Neu

- **Anrede aus dem Namen.** Nennt die Anzeige nur «Steven Müller» ohne
  Herr/Frau, leitet AutoApplication daraus «Sehr geehrter Herr Müller» ab –
  auch ohne eingerichtete KI. Die mitgelieferten Listen des Bundesamts für
  Statistik (BFS) ordnen Vor- und Nachnamen und kennen die Verteilung der
  Vornamen nach Geschlecht. Eine Anrede entsteht nur, wenn mindestens 95 % der
  Namensträger eines Geschlechts sind; gemischt gebrauchte Namen wie Andrea
  oder Simone bleiben bei «Sehr geehrte Damen und Herren». Namen mit
  ausdrücklicher Anrede bleiben unverändert. Quellen: «Vornamen der
  Bevölkerung nach Geschlecht» und «Nachnamen der ständigen Wohnbevölkerung»,
  Schweiz 2025 (OPEN-BY, Quellenangabe Pflicht); neu erzeugen mit
  `python packaging/make_names.py`.
- **Mit KI Synonyme einfügen.** Neben den Feldern «Interessen» und
  «Fähigkeiten» steht je ein Knopf. Er lässt die eingerichtete KI verwandte
  Begriffe ergänzen, die in Anzeigen dasselbe meinen (etwa Lager →
  Kommissionierung, Warenannahme), damit Stellen mit anderer Wortwahl als
  Treffer zählen. Vorhandene Stichworte bleiben stehen, Doppelte werden
  übersprungen; die Ergänzung wird erst mit «Speichern» übernommen. Ohne
  API-Schlüssel erscheint ein Hinweis, Fehler nennen den Grund.

## AutoApplication 1.0.32

Die Stellenliste zeigt die Trefferquote auf einen Blick: der beste Wert grün,
der schwächste rot.

### Neu

- **Trefferquote farbig.** In der Spalte «Treffer» ist der höchste Prozentwert
  der angezeigten Liste grün, der tiefste rot; dazwischen verläuft die Farbe
  über Gelb. So ist die Rangfolge ohne Lesen der Zahlen erkennbar. Sind alle
  Werte gleich, richtet sich die Farbe nach dem Wert selbst (100 % grün, 0 %
  rot). Zellen mit «–» bleiben neutral.

### Geaendert

- **Zeilen nicht mehr nach Vorlage eingefärbt.** Die frühere Zeilenfarbe
  richtete sich nach der Passung der Briefvorlage und war neben der
  Trefferquote missverständlich. Jetzt tragen nur noch die Prozentwerte eine
  Farbe.

## AutoApplication 1.0.31

Die Statusleiste zeigt, wann der nächste Postfach-Abruf ansteht.

### Neu

- **Countdown in der Statusleiste.** In der Mitte steht zum Beispiel
  «Postfach-Abruf in 10 Std. 52 Min.» und zaehlt bis zum naechsten
  automatischen Lauf herunter, der das Postfach prueft. Unter einer Stunde
  zeigt die Anzeige Minuten, kurz vor dem Lauf «Postfach-Abruf in Kürze».
  Der Mauszeiger nennt Datum und Uhrzeit sowie den Ort der Einstellung. Ist
  die E-Mail-Anbindung nicht eingerichtet oder «Posteingang regelmässig
  prüfen» ausgeschaltet, bleibt die Anzeige weg.

## AutoApplication 1.0.30

Die Trefferquote in der Stellenliste versteht verwandte Begriffe, gewichtet
Interessen und Faehigkeiten, und ein Filter zeigt alle offenen Stellen.

### Neu

- **Synonyme beim Treffer.** Ein Stichwort trifft jetzt auch verwandte
  Begriffe: «Lager» findet «Kommissionierung» und «Warenannahme», «IT» findet
  «Helpdesk» und «Anwenderbetreuung», «Büro» findet «Sachbearbeitung» und
  «Backoffice». So genuegen wenige Stichworte im Profil, statt jede
  Schreibweise einzeln aufzuzaehlen. Kurze Stichworte wie «IT», «HR» oder «QS»
  werden nur ueber ihre Begriffgruppe gesucht und treffen deshalb nicht
  zufaellige Wortteile.
- **Gewichtung der Trefferquote.** Interessen zaehlen 60 %, Faehigkeiten 40 %.
  Ist nur eine der beiden Listen im Profil gefuellt, zaehlt sie allein. Der
  Mauszeiger ueber der Zelle nennt die Gewichtung und die gefundenen
  Stichworte.
- **Filter «Ungefiltert».** In der Stellenliste fasst ein Punkt im
  Statusfilter Neu, Ohne Passung, Passend und Allgemein zusammen - so sind
  auch die Stellen sichtbar, fuer die nur die Allgemeine Vorlage passt. Die
  uebrigen Status bleiben einzeln waehlbar.

### Geaendert

- **Spalte «Vorlage» entfernt.** Sie zeigte nur bei allgemeinen Stellen
  «allgemein» und stand neben der Spalte «Briefvorlage», die den Namen der
  Vorlage nennt. Die Kennzeichnung ist damit an einer Stelle.

## AutoApplication 1.0.29

Mehr Vorlagen fuer fast jede Branche, und die Stellenliste zeigt, welche Vorlage
gilt und wie gut eine Stelle zum eigenen Profil passt.

### Neu

- **Bewerbungsvorlagen fuer viele Berufe.** Statt sieben sind jetzt 29
  Bewerbungsvorlagen dabei: Produktion und Fertigung, Montage, Maschinen- und
  Anlagenbedienung, Qualitaetssicherung, Einkauf, Buchhaltung, Personal,
  Empfang, Kundenservice am Telefon, Fahrdienst, Handwerk und Gebaeudetechnik,
  Bau, Reinigung, Sicherheit, Gastronomie, Hotel, Landwirtschaft, Gesundheit,
  Soziales, Bildung, Ausbildung und Lehrstelle, Marketing und Kommunikation.
  Die Texte sind hoeflich und sachlich, nennen konkrete Aufgaben und bieten an,
  eine geforderte Ausbildung zu machen - ohne Abschluesse zu erfinden.
- **Allgemeine Vorlage als Auffangnetz.** Passt keine oder passen zu wenige
  Stichworte, entsteht das Anschreiben mit der Allgemeinen Vorlage. Sie hat
  keine Stichworte, verfaelscht die uebrige Zuordnung also nicht. Beim Update
  kommen die neuen Vorlagen dazu; eigene und bearbeitete bleiben unveraendert.
- **Eigener Status «Allgemein».** Stellen, die nur mit der Allgemeinen Vorlage
  passen, heissen nicht mehr «Passend». Der Filter «Passend» zeigt damit wieder
  nur echte Treffer; «Allgemein» oder «Alle Status» zeigen die uebrigen.
  Bereits gespeicherte Stellen werden beim Start einmal nachgezogen.
- **Spalte «Treffer».** Sie zeigt in Prozent, wie viele der hinterlegten
  Interessen und Faehigkeiten in der Anzeige vorkommen: 100 % heisst, dass
  jedes Stichwort vorkommt, 0 %, dass keines passt. Ohne Eintraege im Profil
  steht dort ein Strich. Der Mauszeiger nennt die gefundenen Stichworte.
- **Spalte «Briefvorlage».** Statt des Status steht dort der Name der Vorlage,
  die fuer das Anschreiben verwendet wird, zum Beispiel «Spedition und
  Logistik» oder «Allgemeine Bewerbung». Der Mauszeiger nennt zusaetzlich den
  Status. In der Spalte «Vorlage» bleibt «allgemein» markiert, wenn keine
  besondere Vorlage passt.

## AutoApplication 1.0.28

Abgelaufene Anzeigen raeumen sich beim Suchlauf selbst aus, und ein Doppelklick
auf «Jetzt Stellen neu suchen» prueft alle gespeicherten Stellen.

### Behoben

- **HTTP 410 galt nicht als «abgelaufen».** Antwortet die Anzeige nicht mehr
  mit der Meldung des Portals, sondern mit HTTP 404/410, verwarf die Pruefung
  die Antwort - die Stelle blieb in der Liste. Jetzt zaehlt beides als
  abgelaufen, und der Datensatz verschwindet.

### Neu

- **Ablaufpruefung im Suchlauf.** Jeder Lauf sieht sich bis zu 15 gespeicherte
  Stellen an und entfernt die, deren Seite abgelaufen ist oder 404/410
  liefert. Datensaetze mit Bewerbung bleiben wie bisher erhalten; eine nicht
  erreichbare Seite wird beim naechsten Lauf nochmals versucht. Geprueft wird
  nach Datum - die aeltesten Anzeigen zuerst; bereits gepruefte wandern nach
  hinten, damit jede Zeile einmal dran kommt.
- **Klick auf «Stelle oeffnen» prueft sofort.** Ist die Anzeige abgelaufen,
  verschwindet die Zeile gleich und die Statusleiste meldet es.
- **Doppelklick auf «Jetzt Stellen neu suchen» prueft alles.** Dann gelten
  keine Grenzen: Kontaktdaten nachziehen, Bewerbungsformular bestimmen (auch
  bei bereits geprueften Stellen) und abgelaufene Anzeigen entfernen - alles
  fuer den ganzen Bestand. Ein Einzelklick verhaelt sich wie bisher und wartet
  nur die Doppelklick-Zeit ab, damit nicht zwei Laeufe starten. Je nach Anzahl
  gespeicherter Stellen dauert der volle Lauf entsprechend laenger.

## AutoApplication 1.0.27

Stellen mit Bewerbungsformular lassen sich ausblenden, Bewerberportale zaehlen
als Formular, und Ort und Datum duerfen auf einer Zeile stehen.

### Neu

- **Checkbox «ohne Bewerbungsformulare».** In der Stellenuebersicht steht sie
  zwischen Suchfeld und «ohne Jobvermittler». Ist sie angehakt, verschwinden
  alle Zeilen mit **F** in der Spalte F; der Zustand wird sofort gespeichert
  und gilt beim naechsten Start wieder.
- **Bewerberportal gilt als Formular.** Nennt die Ausschreibung ein
  «Bewerberportal» oder «Bewerbungsportal» (auch «Bewerber-Portal»), erhaelt
  die Stelle ein **F**, ohne dass eine Seite geholt werden muss. Bereits
  geprueften Stellen ohne Formular werden dafuer einmal neu nachgesehen.
- **`{rechts}` mitten in der Zeile.** In der Anschreiben-Vorlage darf der
  Marker jetzt auch innerhalb einer Zeile stehen: `{firma_plz_ort} {rechts}
  {ort_datum}` setzt PLZ und Ort links und Ort und Datum rechts auf dieselbe
  Zeile. Am Zeilenanfang wirkt `{rechts}` wie bisher auf die ganze Zeile.

## AutoApplication 1.0.26

Zwei Korrekturen: Formulare in eingebetteten Bewerbungsseiten werden erkannt,
und die Statusleiste sagt beim Postfach-Pruefen, welcher Schritt gerade laeuft.

### Behoben

- **Kein F bei eingebettetem Bewerbungsformular.** Bei ostjob.ch steht das
  Formular oft nicht auf der Anzeige selbst: Die Seite bettet die Anzeige des
  Arbeitgebers in einem iframe ein, und erst der Knopf «Jetzt bewerben» fuehrt
  zum Bewerbungsformular (etwa im Bewerbungssystem des Arbeitgebers). Die
  Pruefung sah nur die Anzeige und die hinterlegte Bewerbungsadresse an und
  setzte deshalb kein F. Jetzt folgt sie eingebetteten Seiten und
  Bewerben-Verweisen - hoechstens vier Seiten je Stelle und zwei Schritte
  tief, damit fremde Seiten den Lauf nicht aufhalten. Werbe-, Zaehler- und
  Teilen-Verweise sowie Ratgeberseiten bleiben aussen vor.
- **Alte Fehlschlaege werden nachgeholt.** Stellen, bei denen die fruehere
  Pruefung kein Formular fand, werden nach dem Update einmal neu geprueft -
  je Suchlauf 15 Stueck, bis alle durch sind.

### Neu

- **Statusleiste nennt die Schritte.** Statt «Postfach wird geprueft …» steht
  dort jetzt nacheinander «Pruefe gesendete E-Mails …», «Pruefe Entwuerfe …»
  und «Pruefe Posteingang …». Die Reihenfolge entspricht der Arbeit: zuerst
  der Ordner «Gesendet», dann der Abgleich der offenen Entwuerfe, zuletzt der
  Posteingang. Der Ordner «Entwuerfe» selbst wird weiterhin nicht gelesen, ein
  Entwurf gilt erst als verschickt, wenn seine Kennung in «Gesendet» steht.

## AutoApplication 1.0.25

Jobvermittler lassen sich ausblenden, und Stellen mit Bewerbungsformular sind
auf einen Blick markiert.

### Neu

- **Jobvermittler-Liste.** Unter **Einstellungen → Ostjob** lassen sich Firmen
  sammeln, die nur vermitteln. In der Stellenuebersicht nimmt der Knopf
  «Als Jobvermittler eintragen» die Firma der markierten Zeile oder aller
  angehakten Zeilen auf; doppelte Eintraege werden uebersprungen. Die Checkbox
  «ohne Jobvermittler» zwischen Suchfeld und Statusfilter blendet diese Firmen
  aus. Ihr Zustand wird sofort gespeichert und gilt beim naechsten Start
  wieder.
- **Bewerbungsformular markiert.** Prueft das Programm die Bewerbungsseite
  einer Stelle und findet dort Eingabefelder, Auswahlfelder oder Uploads, steht
  in der Stellenuebersicht vorne ein **F**; der Mauszeiger darueber nennt
  «Bewerbungsformular». Das Ergebnis bleibt je Stelle gespeichert und steht
  auch nach einem Neustart. Eine Bewerbung per E-Mail gilt nicht als Formular.
  Die Pruefung laeuft waehrend der Stellensuche und ist je Lauf begrenzt, damit
  viele fremde Seiten den Lauf nicht aufhalten; weitere Zeilen folgen in den
  naechsten Laeufen.

## AutoApplication 1.0.24

Die KI-Pruefung sagt jetzt, was wirklich los ist - und die Anfragen an Groq
werden nicht mehr vorab abgewiesen.

### Behoben

- **403 trotz gueltigem Schluessel.** Die Anfragen gingen ohne Programmnamen
  (`Python-urllib`) hinaus; Cloudflare, das vor Groq sitzt, weist solche
  Anfragen mit 403 ab. Alle Anfragen an die KI nennen jetzt
  `AutoApplication/<Version>` als Programm und verlangen JSON. Das betrifft
  auch die normalen Textaufrufe, nicht nur die Pruefung.
- **Fehlermeldung ohne Grund.** Bei 403 stand nur «Schluessel hat keinen
  Zugriff». Jetzt wird die Antwort des Anbieters mitgelesen (z. B.
  `error code: 1010` fuer einen Filter, `Forbidden` fuer Rechte), und die
  Meldung nennt die moeglichen Ursachen: Rechte des Schluessels, im Konto
  gesperrte Modelle oder ein Filter dazwischen (Firmennetz, VPN, Cloudflare).

### Neu

- **Die Pruefung fragt das Modell selbst an.** «Verbindung pruefen» schickt
  neben der Modellliste eine winzige Anfrage an das eingestellte Modell. Damit
  ist belegt, ob die KI mit genau diesem Modell antwortet. Die Statuszeile
  unterscheidet drei Faelle: Modell antwortet und steht in der Liste, Modell
  antwortet aber fehlt in der Liste, Modell antwortet nicht (dann nennt die
  Meldung den Grund, etwa «Das Modell gibt es bei diesem Anbieter nicht» fuer
  das bei Groq abgeschaltete `llama-3.3-70b-versatile`). Laesst sich nur die
  Modellliste nicht abrufen, gilt die Verbindung trotzdem als in Ordnung.

## AutoApplication 1.0.23

Das Sprachmodell laesst sich aus dem waehlen, was der eigene Schluessel kann -
und die Verbindung zur KI zeigt sich auf einen Klick.

### Neu

- **«Verbindung prüfen» neben dem Modell.** Der Knopf fragt mit Adresse und
  Schluessel aus den Feldern beim Anbieter nach und traegt die Modelle in die
  Auswahlliste ein, die dieser Schluessel wirklich nutzen kann. Das gewuenschte
  Modell wird dort ausgewaehlt; ein eigener Name laesst sich weiterhin
  eintippen. Die Statuszeile nennt das Ergebnis und sagt es deutlich, wenn das
  bisherige Modell nicht dabei ist - die Einstellung wird dabei nicht
  ueberschrieben. Abgelehnter Schluessel (401), fehlender Zugriff (403) und
  falsche Adresse (404) erscheinen als Klartext.
- **Modell als Auswahlliste.** Statt Freitext steht ein Feld mit den Modellen
  des Anbieters bereit; Einbettungs-, Bild- und Sprachmodelle sind
  ausgefiltert, das eingestellte Modell steht oben. Ein Wechsel des Anbieters
  leert die Liste des anderen.

### Behoben

- **Groq-Vorschlag war abgeschaltet.** `llama-3.3-70b-versatile` hat Groq am
  16. August 2026 fuer Free- und Developer-Konten abgeschaltet. Vorschlag ist
  jetzt `openai/gpt-oss-120b`.
- **Modelle mit festem Reasoning.** Diese lehnen die Angabe `temperature` mit
  einem Fehler ab. Der Aufruf wird in diesem Fall einmal ohne die Angabe
  wiederholt, statt abzubrechen.

## AutoApplication 1.0.22

Ansprechperson und E-Mail werden zuverlaessiger gelesen - notfalls liest die
KI den Seitentext mit.

### Neu

- **KI liest mit, wenn lokal nichts Zuverlaessiges steht.** Bleiben Ansprechperson
  oder E-Mail nach Anzeigetext, eingebetteter Seite und PDF-Beilage offen, liest
  die eingerichtete KI den bereits geholten Seitentext und nennt Person und
  Bewerbungsadresse. Sie darf nur uebernehmen, was ausdruecklich dasteht; das
  Programm prueft danach Adresse (keine Portaladresse, keine technische
  Kennung) und Namen. Ohne eingerichtete KI entfaellt der Schritt. Firmenadressen
  liest die KI weiterhin nicht.
- **Ansprechperson ohne Anrede.** Namen gelten jetzt auch ohne "Herr/Frau",
  wenn sie nach einer klaren Angabe stehen: nach "Deine Ansprechperson" (auch
  ohne Doppelpunkt), nach "Kontakt:" oder nach einer Rolle wie "Personalleiter,
  Steven Mueller". Uebernommen wird der Name wie geschrieben, eine Anrede wird
  nicht erfunden.

### Behoben

- **"Frau Divers" statt des echten Namens.** Die Optionen einer Anrede-Auswahl
  im HTML ("Herr", "Frau", "Divers") klebten zu einem Namen zusammen. Auswahl-
  listen werden jetzt verworfen; Platzhalter wie "Divers" gelten nie als Person.
- **"wir freuen uns" als Ansprechperson.** Das Kontaktmuster war versehentlich
  fuer den ganzen Ausdruck gross-/kleinschreibunempfindlich. Jetzt muss der Name
  gross geschrieben sein; Fuellwoerter wie "wir", "uns" oder "gerne" werden
  verworfen.
- **Lange Portalseiten.** Fuer die KI wird der Text so gekuerzt, dass Anfang und
  die Stellen um "Ansprechperson", "Kontakt" und "E-Mail" erhalten bleiben.

## AutoApplication 1.0.21

Abgelaufene oder deaktivierte Anzeigen verschwinden aus der Stellenliste.

### Neu

- **Abgelaufene Anzeigen werden entfernt.** Meldet die Inseratseite «Das
  gesuchte Inserat ist abgelaufen oder wurde deaktiviert», loescht
  AutoApplication die Stelle aus der internen Datenbank. Der Seitentext wird
  dabei verworfen, damit nicht Ansprechperson oder Adresse aus den darunter
  vorgeschlagenen aehnlichen Jobs gelesen wird.
- **Bewerbungen bleiben erhalten.** Haengt an der Stelle eine Bewerbung, bleibt
  der Datensatz bestehen - dort haengen Entwurf, Versand und Antworten dran.
  Das Protokoll vermerkt den Fall.

## AutoApplication 1.0.20

Ansprechperson, E-Mail und Adresse kommen jetzt auch aus PDF-Beilaugen und
eingebetteten Ausschreibungen; unvollstaendige Zeilen werden bei jeder Suche
neu geprueft.

### Neu

- **PDF-Beilage der Anzeige wird gelesen.** Viele Anzeigen verlinken die
  Ausschreibung als PDF. AutoApplication findet den Verweis, laedt die Datei
  (hoechstens 8 MB, erste drei Seiten) und liest Ansprechperson, E-Mail und
  Firmenadresse im Klartext. Qt bringt die PDF-Lesefunktion mit, es kommt keine
  neue Abhaengigkeit dazu; die Windows-Fassung liefert `PySide6.QtPdf` mit.
- **Eingebettete Ausschreibungen werden gelesen.** Steckt die Anzeige in einem
  iframe (z. B. bei umantis), wird dieser Rahmen geholt und ausgewertet - dort
  stehen die Kontakte der Firma, waehrend die Portalseite nur eigene Adressen
  nennt. Werbe-, Karten- und Video-Rahmen bleiben aussen vor; hoechstens drei
  Rahmen je Anzeige.
- **Ansprechperson auch ohne Anrede.** Nennt die Anzeige den Namen nach einer
  klaren Kontaktangabe («Weitere Auskuenfte unter: Claudio Zai, Teamleiter»),
  wird er so uebernommen, wie er dasteht - eine Anrede wird nicht erfunden.
  Abteilungen wie «RAV Heerbrugg» gelten nicht als Person.

### Geaendert

- **Uebersprungen wird nur noch, was vollstaendig ist.** Fehlt in der Zeile
  Titel, Ansprechperson, E-Mail, Firma, Ort, Adresse oder PLZ, wird die Stelle
  bei der naechsten Suche erneut abgerufen; ein frueherer Fehlversuch blockiert
  nicht mehr. Vollstaendige Zeilen kosten keinen Netzzugriff.
- **Leere Felder werden aus der Portalantwort ergaenzt.** Liefert das Portal
  Titel, Firma, Ort oder Kontakt nach, werden leere Felder gefuellt;
  vorhandene Angaben bleiben stehen.
- **Ausgeblendete Angaben zaehlen nicht.** Text in HTML-Kommentaren
  (`<!-- ... -->`) wird nicht als Kontakt verwendet, weil er auf der Seite
  nicht steht.

## AutoApplication 1.0.19

Stellensuche direkt aus der Stellenliste, und erfolglose Kontaktsuchen bremsen
den Abruf nicht mehr.

### Neu

- **«Jetzt Stellen neu suchen» im Tab Stellen.** Der Knopf steht neben dem
  Statusfilter und startet denselben Ablauf wie in der Übersicht: neue Anzeigen
  von ostjob.ch holen, auswerten und die Liste auffüllen. Bekannte Stellen
  bleiben erhalten; ist die Stellen-API ausgeschaltet, führt der Weg wie
  gewohnt zu den Einstellungen.

### Geändert

- **Fehlversuche werden gemerkt.** Findet AutoApplication für eine Stelle weder
  Ansprechperson noch E-Mail oder Adresse, wird das mit Zeitpunkt und den
  offenen Angaben vermerkt. Beim nächsten Lauf entfällt dafür der Netzzugriff,
  statt dieselbe hoffnungslose Stelle erneut Homepage, Impressum und
  Kontaktseite abfragen zu lassen. Die 15 Nachzieh-Plätze je Lauf gehen so an
  Datensätze, bei denen noch etwas zu holen ist.
- Teilweise ergänzte Datensätze behalten die gefundenen Werte; nur die
  verbliebenen Lücken gelten als versucht. Ein ausdrücklicher neuer Versuch
  (`retry`) ist weiterhin möglich, wenn eine Firma ihre Seite später ergänzt.

## AutoApplication 1.0.18

Antworten lassen sich von Hand einteilen, mehrere Stellen auf einmal ignorieren,
und die Stellentabelle merkt sich Breiten und Sortierung.

### Neu

- **Antwort im Fenster einteilen.** Im Antwortfenster stehen die Knöpfe
  **Zusage**, **Einladung** und **Absage**. Ein Klick ordnet die neueste Antwort
  ein, übernimmt Status und Farbe der Bewerbung sowie den Stellenstatus und
  schreibt den Schritt ins Protokoll («… – von Hand eingeordnet»). Eine falsche
  Absage lässt sich mit «Zusage» oder «Einladung» korrigieren; die Bewerbung
  kommt dabei aus dem Archiv zurück.
- **Mehrere Stellen zusammen ignorieren.** Jede Zeile im Tab **Stellen** hat
  vorne ein Häkchen. Alle angehakten Stellen verschwinden mit einem Klick auf
  «Ignorieren» – nach einer Rückfrage, die die Anzahl nennt. Ohne Häkchen gilt
  wie bisher die ausgewählte Zeile.
- **Kontaktdaten beim Abruf ergänzt.** Beim Einlesen einer Anzeige sucht
  AutoApplication sofort nach Ansprechperson, E-Mail-Adresse und Firmenadresse
  und trägt Fehlendes nach – auch bei Stellen ohne passende Vorlage. Bei jedem
  Lauf werden zusätzlich bis zu 15 ältere, unvollständige Datensätze
  nachgezogen. Geraten wird nichts: nur Portalangaben und klar gelesener Text;
  bleibt etwas unklar, bleibt das Feld leer.

### Geändert

- **Briefsymbol blinkt nur bei unklaren Antworten.** Es blinkt, wenn eine
  Antwort weder Zusage, Einladung noch Absage ist. Sobald das Antwortfenster
  geöffnet wird, hört das Blinken auf und der Zähler zieht sofort nach.
  Erkannte Antworten zeigen den ruhigen Umschlag.
- **Übersicht aufgeräumt.** Die vier grossen Knöpfe unter den Kennzahlen sind
  entfernt; die Kacheln führen weiterhin per Klick in die passende Ansicht.
- **Stellentabelle nach Wunsch.** Spaltenbreiten lassen sich am Kopf ziehen,
  ein Klick auf den Spaltenkopf sortiert nach dieser Spalte (erneut: umgekehrt).
  Breiten und Sortierung bleiben für den nächsten Start erhalten.

## AutoApplication 1.0.17

Eigene Anschreiben-Vorlage, eine Stellenliste mit Ansprechperson und Adresse,
übersichtlichere Einstellungen und ein Zähler für ungelesene Antworten.

### Neu

- **Eigene Anschreiben-Vorlage.** Das Anschreiben entsteht aus einer
  Textvorlage im Ordner `briefvorlagen`. Platzhalter wie `{firma}`, `{titel}`,
  `{ansprechperson}` oder `{firma_strasse}` werden beim Erstellen ersetzt;
  geschweifte Marker `{fett}` und `{rechts}` setzen Fettdruck und Ausrichtung.
  Die Vorlage lässt sich frei bearbeiten und mit Platzhaltern als PDF
  ansehen. Liegen mehrere Vorlagen im Ordner, wählt man die gewünschte unter
  **Einstellungen → E-Mail und Anhänge** aus. Fehlt in der Vorlage ein
  Adress-Platzhalter, warnt die Mail-Vorschau, bevor der Entwurf entsteht.
- **Stellenliste mit Ansprechperson, Adresse und PLZ.** Der Tab **Stellen**
  zeigt Datum, Titel, Ansprechperson (mit Anrede), E-Mail, Firma, Ort, Adresse
  und Postleitzahl sowie Pensum, Weg, Interesse, Fähigkeit und Status. Die
  Suche findet auch Adresse und Postleitzahl.
- **Einstellungen in vier Reitern.** Persönliches, Ostjob, E-Mail und Anhänge
  (Unterlagen) sowie KI & Automatisierung – jeder Reiter scrollt für sich,
  statt alles in einer langen Liste zu stapeln.
- **Ungelesene Antworten im Blick.** Die Übersicht zeigt eine Kachel und einen
  grossen Knopf «Ungelesene Antworten: N». Gezählt wird nur, was noch nicht
  geöffnet wurde; eine gelesene Antwort fällt sofort aus der Zahl.

### Geändert

- **Adresse in der Mail-Vorschau.** Das Prüffenster zeigt die
  Empfängeranschrift, damit vor dem Entwurf sichtbar ist, was im Brief steht.
  Eine Stadt erscheint dabei nie doppelt, auch wenn die Vorlage Ort und
  Postleitzahl getrennt aufführt.
- **Firmenadressen ohne KI.** Strasse und Postleitzahl stammen nur noch aus
  den Portalangaben oder aus klar gelesenem Text von Homepage, Impressum und
  Kontaktseite. Die KI ist daran nicht mehr beteiligt; findet sich nichts,
  bleibt das Feld leer, statt eine Adresse zu erfinden.

## AutoApplication 1.0.16

Das Fenster öffnet auf Windows 10 zuverlässig, und der Versand folgt nur noch
einer Regel: einer Mail im Ordner «Gesendet».

### Behoben

- **Fenster blieb nach der Installation zu.** Die Prüfung der
  Windows-Texterkennung lief vor dem Fensteraufbau und konnte dort hängen. Sie
  läuft jetzt erst nach dem Fensterstart im Hintergrund. Das Protokoll nennt
  jeden Start, und ein Fehler beim Fensteraufbau erscheint als Meldung statt
  als stummer Abbruch.

### Geändert

- **Eine Versandregel.** Nur die Prüfung der letzten 100 Mails aus «Gesendet»
  entscheidet über den Versand – für Bewerbung und Nachfrage mit derselben
  Karenz und derselben Grenze. Der zweite Weg über einen Einzelabruf ist
  entfernt; ein verschwundener Entwurf allein genügt weiterhin nicht.
- **Leichter Sent-Abruf bei Gmail.** Statt 100 vollständiger Mails werden nur
  Kopfzeilen gelesen; der Textteil wird nur nachgeladen, wenn dort keine
  Kennung steht. Anhänge werden nie geladen.

### Neu

- **Versanddatum mit Uhrzeit.** Die Spalte «Gesendet» und der
  Nachfrage-Vermerk zeigen Datum und Uhrzeit (z. B. «19.11.2026 08:36»).

## AutoApplication 1.0.15

Kontakt aus der Anzeige selbst und eine Bildauslese, die nur nutzbare Bilder
liest.

### Neu

- **Adresse und Ansprechperson aus dem Anzeigetext.** Steht im Kontaktfeld nur
  ein Bewerbungslink, liest AutoApplication den Fliesstext der Anzeige und die
  verlinkte Anzeigenseite und sucht dort nach E-Mail-Adresse und
  Ansprechperson – erst danach wird von Hand gefragt. Portaladressen wie
  `info@ostjob.ch` und technische Kennungen (z. B. Sentry-IDs) werden dabei
  übersprungen; die Arbeitgeberdomain hat Vorrang.

### Geändert

- **Bildauslese überspringt Unnützes.** SVG-Dateien, Icons, Logos, Favicons und
  Social-Media-Symbole werden nicht mehr durch die Texterkennung geschickt.
  Hinweise aus `alt`, `title` und `class` genügen, um ein Bild als Icon zu
  erkennen.
- **Alle Bilder einer Anzeige.** Statt der ersten drei werden bis zu 60 Bilder
  geprüft, damit ein Kontakt in einem späteren Bild nicht verloren geht.

## AutoApplication 1.0.14

Übersicht im Tab Bewerbungen: Posteingang auf Klick prüfen, Kennungen
nachschauen und eine Statuszeile, die bei schmalem Fenster umbricht.

### Neu

- **„E-Mail-Eingang jetzt prüfen“ im Tab Bewerbungen.** Der Knopf gleicht
  gesendete Bewerbungen und eingegangene Antworten sofort ab – ohne Umweg über
  die Übersicht.
- **Kennung im Dialog „Anschreiben anzeigen“.** Über dem Brieftext steht die
  Kennung der Bewerbung (z. B. `AA-7K4P-Q9XM-3TRZ`) zum Markieren und Kopieren.
  Damit lässt sich bei einer falsch zugeordneten Antwort nachsehen, welche
  Kennung die Bewerbung trägt.
- **Protokoll zeigt den Weg der Zuordnung.** Jede verbuchte Antwort nennt im
  Protokoll, wodurch sie zugeordnet wurde: «zugeordnet über Kennung …»,
  «Unterhaltung», «Absenderdomain …», «Firmenname» oder «Stellentitel». So ist
  erkennbar, ob die Kennung greift oder nur ein Rückfall.

### Geändert

- **Status-Häkchen brechen um.** Die Zeile mit den acht Häkchen und dem Zähler
  setzt bei schmalem Fenster oder grösserer Schrift in die nächste Zeile um,
  statt rechts abgeschnitten zu werden (neu dafür: ein umbrechendes Layout).
  Geprüft bei 420–1200 px Fensterbreite mit 9 pt und 13 pt Schrift: alle acht
  Häkchen und der Zähler bleiben vollständig sichtbar, die Tabelle beginnt
  jeweils unter der letzten Zeile.

## AutoApplication 1.0.13

Die Bewerbungsmail geht an die richtige Adresse und spricht die richtige Person
an – notfalls nach einer kurzen Rückfrage.

### Neu

- **Kontaktdaten stehen im Entwurf.** E-Mail-Adresse und Ansprechperson werden
  aus der Anzeige gelesen und beim Vorbereiten in den Entwurf übernommen; die
  Adresse steht bereits im Feld «An» des Entwurfs.
- **Texterkennung für Bilder.** Nennen Anzeigen den Kontakt nur in einem Bild,
  liest die unter Windows eingebaute Texterkennung den Text aus den Bildern der
  Anzeige und sucht darin nach Adresse und Ansprechperson.
- **Rückfrage vor dem Entwurf.** Fehlt die Adresse oder die Ansprechperson auch
  danach, erscheint vor dem Erzeugen der Mail ein Fenster: E-Mail-Adresse und
  Ansprechperson («Herr …» oder «Frau …») eingeben, danach entsteht der Entwurf.
  Die Angaben bleiben bei der Stelle gespeichert.

### Geändert

- Verschleierte Adressen wie `personal [at] firma [dot] ch` werden erkannt.
- «Herrn Müller» wird als «Herr Müller» übernommen; Titel wie «Dr.» fallen bei
  der Anrede weg.

## AutoApplication 1.0.12

Die Vorlagen nennen jetzt die echten Stationen; die Erfahrungsjahre haben einen
sinnvollen Standard.

### Geändert

- **Erfahrung stimmt mit dem Lebenslauf.** Statt «zuletzt als Shipping Officer»
  stehen die tatsächlichen Stationen: Shipping Officer bei der Escatec
  Switzerland AG (über elf Jahre), davor Emons Transporte und Schenker Schweiz
  (Luftfracht), seit Juli 2026 Techniker bei der Keller & Dürr Kassensysteme AG.
  Ausbildung als Informatiker (Leica) und Spediteur, User Help Desk bei Hilti
  sowie die Sprachkenntnisse bleiben wie im Lebenslauf.
- **Neuer Standard für die Erfahrungsjahre:** «über zwanzig» statt «acht» – die
  Berufserfahrung reicht von 2003 bis heute. Der alte Vorgabewert «acht» wird
  beim Start ersetzt; ein selbst gesetzter Wert bleibt unverändert.
- Bestehende `vorlagen.json` wird auf Revision 3 gehoben; eigene Vorlagen und
  selbst bearbeitete Standardvorlagen bleiben unangetastet.

## AutoApplication 1.0.11

Das Anschreiben sieht aus wie ein normaler Brief und passt ins Fenstercouvert.

### Geändert

- **Empfängeradresse im Couvertfenster.** Der Empfängerblock beginnt 2,2 cm vom
  linken Rand und 4,6 cm unter dem oberen Rand – dort, wo das Fenster eines
  Fenstercouverts sitzt (Fenster links).
- **Absenderadresse oben links in Textgrösse.** Name, Strasse, Ort und Kontakt
  stehen in derselben Schriftgrösse und Farbe (schwarz) wie der Brieftext.
- **Ohne Linien und ohne Fusszeile.** Die Trennstriche über und unter dem Brief
  sowie die Fusszeile mit Seitenzahl sind entfernt.

## AutoApplication 1.0.10

Jede Bewerbung trägt eine einmalige, unsichtbare Kennung – Antworten werden
damit sicher zugeordnet.

### Neu

- **Einmalige Kennung je Bewerbung.** Beim Vorbereiten entsteht eine zufällige
  Kombination aus Buchstaben, Ziffern und Bindestrichen, z. B.
  `AA-7K4P-Q9XM-3TRZ`. Sie wird in der Ablage gespeichert und reist in jeder
  Mail mit – auch in der Nachfrage.
- **Unsichtbar in der Mail.** Die Kennung steht im HTML-Teil ganz unten als
  weisser Text in Schriftgrösse 0, zusätzlich als HTML-Kommentar und im
  Mailkopf `X-AutoApplication-Ref`. Der reine Text-Teil bleibt frei davon; der
  Empfänger sieht nichts.
- **Sichere Zuordnung.** Beim Prüfen des Posteingangs liest AutoApplication die
  Kennung aus den Kopfzeilen (`References`, `In-Reply-To`), aus dem zitierten
  HTML-Teil oder aus dem Mailtext und ordnet die Antwort der richtigen
  Bewerbung zu – auch wenn Betreff, Absender und Unterhaltung nicht passen.
  Unterhaltung, Absenderdomain, Firmenname und Stellentitel bleiben als
  Rückfall erhalten.

## AutoApplication 1.0.9

Statusfilter im Tab Bewerbungen als Häkchen – einzeln und kombiniert.

### Neu

- **Filter per Häkchen.** Statt der Auswahlliste stehen im Tab „Bewerbungen“
  alle möglichen Status als Kontrollkästchen: Entwurf, Gesendet, Nachgefragt,
  Einladung, Zusage, Absage, Archiviert und Antwort. Jedes Häkchen lässt sich
  allein setzen, mehrere zusammen zeigen die Bewerbungen aller gewählten
  Status. Ohne Häkchen bleibt die ganze Liste sichtbar; der Zähler nennt
  zusätzlich, wenn gefiltert wird.
- Die Ablage fragt die Status jetzt mit einer einzigen Abfrage ab
  (`IN (...)`), damit die Kombination auch bei vielen Bewerbungen schnell bleibt.

## AutoApplication 1.0.8

Mehr Vorlagen aus dem Lebenslauf und ein einheitliches Anschreiben im
Geschäftsbrief-Layout.

### Neu

- **Sieben Vorlagen statt drei.** Neu sind „Export, Zoll und Aussenhandel“,
  „Technischer Kundendienst und Kassensysteme“, „IT-Support und
  Anwenderbetreuung“ sowie „Kundenberatung und Verkaufsinnendienst“;
  „Spedition und Logistik“, „Lager und Kommissionierung“ und „Administration und
  Sachbearbeitung“ (früher „Tapetenwechsel“) sind überarbeitet. Die Stichworte
  decken die bisherigen Tätigkeiten ab: Disposition, Exportkontrolle,
  Zolldokumente, ERP (Infor Cloud Suite), Kommissionierung, Kassensysteme/POS,
  Helpdesk, Kundenberatung und Büroorganisation.
- **Texte mit Substanz.** Die Vorlagen nennen, was tatsächlich gemacht wurde –
  Shipping Officer bei Escatec, Export- und Zolldokumente, Installation und
  Fernwartung von Kassensystemen, Schulungen, Sprachkenntnisse – statt
  allgemeiner Sätze. Die strenge Passungsregel bleibt.
- **Anschreiben im Geschäftsbrief-Layout.** Briefkopf mit Name und Kontaktdaten,
  Trennlinie, Ort und Datum rechts, Empfängerblock, fetter Betreff, saubere
  Absätze, Grussformel mit Namen sowie Fusszeile mit Seitenzahl. Die
  Schlussformel aus Vorlage oder KI wird nicht doppelt gesetzt.
- **Bestehende `vorlagen.json`** wird beim Start auf die neue Fassung gehoben:
  mitgelieferte Vorlagen werden ersetzt, neue ergänzt; eigene Vorlagen und
  bearbeitete Standardvorlagen bleiben unangetastet.

## AutoApplication 1.0.7

Anreden mit Namen, Entwürfe nur auf Klick und strengere Stellenpassung.

### Neu

- **Anrede mit Ansprechperson.** Nennt die Anzeige „Herr …“ oder „Frau …“,
  beginnt Mail und Anschreiben mit „Sehr geehrter Herr Müller“ bzw.
  „Sehr geehrte Frau Meier“. Ohne klare Angabe bleibt es bei „Sehr geehrte
  Damen und Herren“ – geraten wird nicht. Der neue Platzhalter `{anrede}`
  steht in allen Vorlagen, `{ansprechperson}` liefert den Namen.
- **Keine automatischen Entwürfe mehr.** Der Tageslauf merkt passende Stellen
  nur vor; Betreff, Mailtext und Anschreiben entstehen erst mit
  „E-Mail vorbereiten“ in der Stellenliste. Auch Nachfragen werden nur noch
  auf Klick erzeugt.
- **Strengere Passung.** Eine Stelle gilt nur als passend, wenn ein
  Vorlagen-Stichwort im Titel steht oder deutlich mehr Stichworte in der
  Anzeige vorkommen. Die Vorlage „Lager und Produktion“ enthält keine
  allgemeinen Industriebegriffe (Produktion, Montage, Maschinenbedienung)
  mehr – damit fallen branchenfremde Anzeigen (z. B. Metallverarbeitung)
  heraus.
- Bestehende `vorlagen.json` wird beim Start automatisch nachgezogen
  (Anrede-Platzhalter, bereinigte Stichworte).

## AutoApplication 1.0.6

Gmail ohne Microsoft-Konto: neue Anbindung über IMAP und SMTP mit App-Passwort.

### Neu

- **Gmail (IMAP/SMTP, App-Passwort)** als E-Mail-Anbindung. Unter Einstellungen
  → Gmail werden Adresse und das 16-stellige App-Passwort eingetragen; mit
  „Verbindung testen“ lassen sich IMAP- und SMTP-Anmeldung prüfen.
- **Entwürfe landen direkt in Gmail** (Ordner „Entwürfe“, per IMAP APPEND) und
  erscheinen damit auch in Outlook, das das Konto abruft. Gesendet wird über
  `smtp.gmail.com:587`.
- **Versand und Antworten** werden über den Ordner „Gesendet“ und den
  Posteingang verfolgt – gleiche Abläufe wie bei Outlook.
- Kein Google-Cloud-Projekt, keine Client-ID, kein Client-Geheimnis; das
  App-Passwort bleibt lokal in `einstellungen.json`.

### Hinweise

- App-Passwörter setzen eine aktive 2-Faktor-Authentifizierung voraus
  (Google-Konto → Sicherheit → App-Passwörter). Bei Advanced Protection oder
  einer Workspace-Sperre sind sie nicht verfügbar.
- Microsoft Graph bleibt für Outlook zuständig; ein in Outlook hinzugefügtes
  Gmail-Konto ist für Graph weiterhin nicht erreichbar.

## AutoApplication 1.0.5

Google-Anbindung entfernt – AutoApplication nutzt Outlook (Microsoft Graph).

### Geändert

- **Google (Gmail) ist aus den E-Mail-Optionen entfernt.** Unter Einstellungen →
  E-Mail-Anbindung stehen nur noch „Outlook (Microsoft Graph)“ und „Keine – nur
  im Programm“. Die Felder Client-ID und Client-Geheimnis für Google sind weg,
  ebenso `google_token.json` und die Google-Anmeldung.
- Bestehende Einstellungen bleiben gültig; ein früher gewähltes Google-Konto
  wird auf „Outlook“ zurückgesetzt.
- README und Anmeldedialog beschreiben nur noch Outlook.

### Hinweis

- Microsoft Graph greift ausschliesslich auf Microsoft-Postfächer zu. Ein in
  Outlook hinzugefügtes Gmail-Konto ist für AutoApplication nicht erreichbar:
  Entwürfe, Versand und Antwortprüfung laufen über das angemeldete
  Microsoft-Konto. Für Gmail wäre die Google-Anbindung nötig.

## AutoApplication 1.0.4

Google-Anmeldung läuft jetzt vollständig durch.

### Neu

- **Client-Geheimnis wieder eintragbar.** Google verlangt beim Desktop-Client
  das Client-Geheimnis beim Token-Tausch – auch mit PKCE (geprüft: ohne Secret
  antwortet der Token-Endpunkt mit „client_secret is missing“). Das Feld steht
  unter Einstellungen → Google, wird lokal in `einstellungen.json` gespeichert
  und nur an Google gesendet. Ins Repository gehört es nicht.
- **Anmeldung und Erneuerung** senden das Geheimnis mit, sodass der
  Browser-Login und die automatische Token-Erneuerung funktionieren.
- Hinweis zur Google-Konsole: Desktop-Client, Gmail API aktiv, Berechtigung
  `gmail.modify` unter Data Access, bei externer Zielgruppe Testnutzer
  eintragen. Im Testing-Modus laufen Google-Freigaben nach sieben Tagen ab.

## AutoApplication 1.0.3

Die KI schreibt die Bewerbung und liest die Anzeige aus.

### Neu

- **Anzeige auslesen.** Titel, Beschreibung und Bewerbungsadresse kommen aus der
  KI. Zusätze ohne Bezug zur Stelle – `(m/w/d)`, `(gn*)`, `(all genders)`,
  Inserats-, Referenz- und Job-IDs – werden entfernt; Berufsbezeichnungen stehen
  immer in der männlichen Form. Ohne KI erledigt das eine lokale Bereinigung.
- **Mailtext von der KI.** Betreff und Text des Entwurfs werden pro Stelle
  geschrieben, mit Bezug auf Anforderungen, Fähigkeiten und Interessen. Die
  Vorlage dient als Stilvorgabe und bleibt der Rückfall.
- **Anschreiben als PDF.** Die KI schreibt ein Anschreiben; es wird als PDF im
  Ordner `anschreiben` abgelegt und als erster Anhang mitgeschickt. Abschaltbar
  unter Einstellungen → Unterlagen.
- **Empfängeradresse.** Die Bewerbungsadresse wird aus der Anzeige gelesen und
  für den Entwurf verwendet.

## AutoApplication 1.0.2

Google-Anmeldung ohne Client-Geheimnis.

### Neu

- **Google-Login im Browser.** „Google-Konto verbinden“ öffnet die normale
  Google-Anmeldung; nach der Freigabe kommt die Antwort über einen lokalen
  Rückkanal zurück (OAuth 2.0 mit PKCE und `http://127.0.0.1`). Ein
  Client-Geheimnis wird weder eingetragen noch gespeichert – der OAuth-Client
  ist vom Typ „Desktop app“.
- Das Feld „Client-Geheimnis“ ist aus den Einstellungen entfernt; es genügt die
  Client-ID des Desktop-Clients.

## AutoApplication 1.0.1

Mehr Kontrolle über Abruf und Anbindungen.

### Neu

- **Stellen-API ein- und ausschaltbar.** Unter **Einstellungen → Suche** lässt
  sich der Abruf bei ostjob.ch abschalten – standardmässig ist er **aus**. Ohne
  Häkchen fragt AutoApplication die API weder beim Start noch im Tageslauf noch
  über „Jetzt Stellen suchen“ ab; ein Hinweis führt direkt zu den Einstellungen.
- **Google-Konto verbinden.** Unter **Einstellungen → Google** lässt sich ein
  Google-Konto per Gerätecode anmelden. Bewerbungen landen dann als Entwurf in
  Gmail, Versand und Antworten werden wie bei Outlook verfolgt. Die
  E-Mail-Anbindung (Outlook, Google oder keine) wird daneben gewählt.
- **Groq als KI.** Unter **Einstellungen → KI** ist Groq als Anbieter wählbar;
  Adresse und Modell werden vorgeschlagen, der Schlüssel kommt aus dem Feld oder
  aus `GROQ_API_KEY`.
- **Interessen und Fähigkeiten.** Zwei getrennte Stichwortfelder im Profil. Sie
  müssen sich nicht decken und stehen der KI-Auswertung sowie den Vorlagen als
  `{interessen}` und `{faehigkeiten}` zur Verfügung.
- **Klickbare Übersicht.** Die Kennzahl-Kacheln führen direkt in die passende
  Ansicht: neue und passende Stellen zu den Stellen, Entwürfe, offene Antworten
  und eingegangene Antworten zu den Bewerbungen.

## AutoApplication 1.0.0

Stellen von ostjob.ch suchen, Bewerbungen als Outlook-Entwurf vorbereiten und
Antworten bis zur Zusage verfolgen.

### Funktionen

- **Täglicher Lauf:** Holt die neuesten Stellen von ostjob.ch, filtert nach
  Suchbegriffen, Ort samt Umkreis, Pensum, Arbeitsweg, Kanton, Alter der Anzeige
  und Ausschluss-Stichworten. Bekannte Stellen werden nicht doppelt bearbeitet.
- **Stichworte und Vorlage:** Jede Anzeige wird in Stichworte zerlegt – per
  KI (OpenAI-kompatible Schnittstelle) oder lokal aus den Portalangaben. Passt
  eine Stelle auf mindestens zwei Stichworte einer Vorlage, entsteht daraus das
  Anschreiben. Vorlagen: Spedition und Logistik, Tapetenwechsel, Lager und
  Produktion sowie eine Nachfrage-Vorlage; alle im Programm bearbeitbar.
- **Entwurf statt Versand:** Die Bewerbung landet samt Anhängen (Lebenslauf,
  Zeugnisse, Diplome) im Ordner „Entwürfe“ von Outlook. Geprüft und gesendet
  wird von Hand.
- **Versand erkannt:** Verschwindet der Entwurf aus den Entwürfen und taucht in
  „Gesendete Elemente“ auf, trägt AutoApplication das Datum in die
  Bewerbungstabelle ein.
- **Antworten ausgewertet:** Das Postfach wird auf Antworten der Firma geprüft –
  über die Unterhaltung, die Absenderdomain, den Firmennamen oder den
  Stellentitel. Absagen archivieren die Bewerbung, Zusagen und Einladungen
  erscheinen als Hinweis.
- **Nachfragen:** Ohne Antwort nach 14 Tagen legt AutoApplication eine
  Nachfrage nach Vorlage als Entwurf bereit – einmal je Bewerbung.
- **Stilles Update:** Beim Start prüft AutoApplication die GitHub-Releases, lädt
  den Installer im Hintergrund und ersetzt die Installation ohne Assistent.
  Abschaltbar über `--no-update` oder `AUTOAPPLICATION_NO_UPDATE=1`.

### Installation

`AutoApplication-1.0.0-Setup.exe` herunterladen und ausführen. Windows 10 und 11,
kein Administrator- und kein Python-Zubehör nötig.

### Einrichtung

- Unter **Einstellungen → Suche** Suchbegriffe, Ort, Umkreis, Pensum und
  Arbeitsweg eintragen.
- Für Outlook eine App-Registrierung bei Microsoft Entra anlegen (öffentlicher
  Client, Delegierte Berechtigungen Mail.ReadWrite, Mail.Send, User.Read) und
  die Client-ID unter **Einstellungen → Outlook** eintragen, dann „Anmelden“.
- Die KI ist optional. Ohne Schlüssel arbeitet AutoApplication mit den
  Stichworten des Portals und der Vorlagen weiter.

### Geprüft

- 73 automatisierte Tests für Portalabruf und Filter, Vorlagenauswahl und
  Platzhalter, Stichworte und Antwortauswertung, Ablage und Statuswechsel,
  Nachfrist, Outlook-Aufrufe (mit Attrappe), Unterlagen und Update-Vergleich.
- Selbsttest der gepackten Anwendung (`AutoApplication --self-test`) im
  Windows-Build.

### Hinweis

Die Stellensuche nutzt die JSON-Schnittstelle von ostjob.ch. Ändert das Portal
Adresse oder Format, meldet AutoApplication das im Protokoll, statt still
nichts zu tun. Bewerbungen an Portale ohne E-Mail-Adresse bleiben als Entwurf
ohne Empfänger stehen; die Adresse wird dann von Hand ergänzt.
