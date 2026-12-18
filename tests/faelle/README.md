# Fälle A und B des Datenraums (Testdaten)

Zwei Datengraphen in CSP-O-Begriffen, auf denen [`../test_cq.py`](../test_cq.py) die Datenraum-CQs
in [`../../cq/`](../../cq/) und [`../test_rules.py`](../test_rules.py) die Regeln in
[`../../rules/`](../../rules/) prüfen:
- `hamburg.ttl`: Fall A, Hafenregion Hamburg (3 510 Tripel);
- `rhein.ttl`: Fall B, Rheinschiene mit einem Pegel unter mittlerem Niedrigwasser (3 891 Tripel).

**Herkunft:** Exporte des CritSupPort-Datenraums, erzeugt von dessen SQL-Abfragen auf einem
Warehouse im Speicher, einmal in CSP-O-Begriffe übertragen.
- Öffentlich und unverändert: die Kritikalitätslisten (BfArM-Dringlichkeitsliste nach ALBVVG,
  EMA/HMA Union List of Critical Medicines, WHO Model List of Essential Medicines) mit ihren
  ATC-Gruppen, die Klassifikationen (ATC, HS, CPA, NST 2007) und Umsteigeschlüssel, Regionen
  (NUTS), Häfen, Terminals und Pegel.
- Pseudonymisiert: die Bedarfsorte. Fünf Kliniken heißen „Klinikum A“ bis „Klinikum E“, zwei
  Dialysezentren „Dialysezentrum A“ und „B“; ihre Koordinaten sind auf eine Nachkommastelle
  (etwa 10 km) gerundet, die Region (NUTS-3) bleibt. Ihr Bedarf an kritischen ATC-Gruppen ist
  keine Angabe der Einrichtungen, sondern eine Annahme des Datenraums: Jeder klinische Bedarfsort
  fragt die Kritikalitätsliste nach.
- Erfunden: Ströme, Ereignisse, Firmen und Sanktionseinträge. Die Firmennamen sind fiktiv.
- Echte Daten (EM-DAT und andere) sind nicht enthalten.
- Szenarien (angenommene Störungen und ihre Folgen) sind entfernt; sie gehören nicht zu
  Release 1.0.0.

**Sollantworten:** [`erwartet.json`](erwartet.json) hält je Fall und CQ die Parameter und die
erwarteten Zeilen fest, dazu die erwarteten Expositionen und `cspo:considersExposure` der Regeln.
Es sind die Antworten der ursprünglichen Abfragen und Regeln des Datenraums auf denselben
Exporten; die CQs und Regeln von CSP-O gaben dieselben Zeilen. Die Pseudonyme sind danach in
Daten und Sollantworten gleich eingesetzt.
