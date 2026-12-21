# MultiLayerSaver_QGIS – Projektkontext

**Stand: v0.4.1 – GPKG-Stile funktionieren (Owner-Test bestanden), Code aufgeräumt, Fehlerrunden dokumentiert**

## Fehlerrunden 17.12.2026 (v0.3.x → v0.4.0, PRs #5–#14) – alles gelernte

1. **„IReadBlock failed at X offset 5, Y offset 0“** – korruptes Ortho-TIFF (abgebrochener Kopiervorgang auf Netzlaufwerk). Neu aus RealityCapture exportiert.
2. **„…​.shp is not a directory“** – irreführender OGR-Text: Zieldatei existiert bereits UND ist von geladenem Layer gesperrt (Windows). Plugin löscht Dateien vor dem Schreiben; Löschfehler wurden still geschluckt → Fix: Fehler melden + blockierenden alten Layer automatisch entfernen (v0.3.1).
3. **„not enough values to unpack (expected 2, got 0)“** – `saveStyleToDatabase()` liefert in QGIS 3.44 ein leeres Tupel/leeren String. Fix: defensiv auswerten (v0.3.3, v0.3.6: `''` = Erfolg).
4. **„Nicht alle Layer in der GPKG“** – doppelte Layernamen (Memory- + dateibasierter Layer) kollidierten als GPKG-Tabellennamen → eindeutige Namen `..._2` (v0.3.4); im Shapefile-Modus löschte der zweite Duplikat den ersten als „Blocker“ → eindeutige Dateinamen `..._2.shp` (v0.3.7).
5. **„Keine Stile im Projekt nach GPKG-Save“** – Stil wurde in DB geschrieben, aber nicht auf den geladenen Layer angewendet; `loadNamedStyle` kann ohne Exception `False` liefern → Rückgabewert prüfen, QgsMapLayerStyle + loadNamedStyle(pfad, True) (v0.3.5, qgis/QGIS#54515).
6. **„Beim Drag&Drop der .gpkg keine Stile“** – QGIS lädt DB-Stile nur mit `useAsDefault=1` + korrektem `f_table_name`. Fix: `saveDefaultStyle()` (v0.3.8).
7. **„Stile durcheinander/wirr“** – **qgis/QGIS#42988**: `saveStyleToDatabase` schreibt bei mehreren Layern falschen `f_table_name`; außerdem akkumulieren sich `layer_styles`-Einträge bei Mehrfach-Speichern. Fix (v0.3.9 + v0.4.0): DB-Stile vorher löschen + exaktes Kern-Rezept: `exportNamedStyle` → `importNamedStyle` in den gespeicherten Layer → `qgis/overwriteStyle=true` → `saveStyleToDatabaseV2(tablenname, useAsDefault=true)` (aus `qgsalgorithmpackage.cpp`/`native:package SAVE_STYLES`; Vorbild: Plugins save_all_to_gpkg, CaptainDang/save_all). **Owner-Test v0.4.0: bestanden.**

## v0.4.11: Subdataset direkt per GPKG:pfad:tabelle oeffnen
- Owner-Test: PR_3_AB meldete „Subdatasets: (keine)“, obwohl alles ok – GDAL lieferte
  den gecachten Dataset-Handle (alte gdal.Open) ohne die neue Tabelle.
- Fix: gdal.Open("GPKG:<pfad>:<basis>") direkt, RasterCount>0 als Kriterium.

## v0.4.10: Subdataset-Vergleich per Tabellenname
- Owner-Test: PR_3_AB-Kacheln WAREN in der GPKG (Drag&Drop zeigte das Ortho), Fehlermeldung „kein Subdataset“ war ein Fehlalarm: GDAL-Subdataset-URIs unter Windows mit Backslashes vs. unserem Forward-Slash-Vergleich.
- Fix: Vergleich über tabellenname = uri.rsplit(":", 1)[-1].lower().

## v0.4.9: VRT-Quellen vorab prüfen
- Owner-Test PR #19: PR_3_BA ok (Kacheln drin), PR_3_AB: „Kein Raster-Subdataset“ – vermutlich fehlende VRT-Quelldatei (TIFF verschoben/korrupt): GDAL schreibt dann ein leeres Raster (keine Kacheln, kein Subdataset).
- Fix: _vrt_abhaengigkeiten() vor dem Warp auf os.path.exists prüfen, Fehlermeldung listet fehlende Dateien; Subdataset-Fehler nennt vorhandene Subdatasets.

## v0.4.8: RASTER_TABLE statt Temp-GPKG
- Forum-Recherche: „Only north-up non rotated geotransform supported"/„missing SetGeoTransform" = bekannte GDAL-GPKG-Limitation (north-up only, gdal-dev 2018); „table already exists" bei APPEND_SUBDATASET loest die Creation-Option RASTER_TABLE=<name> (GDAL-Doku, GIS SE).
- Umsetzung: gdal.Warp direkt in Ziel-GPKG mit RASTER_TABLE=<ortho>, Subdataset GPKG:pfad:ortho wird verifiziert.

## v0.4.7: Eindeutige Kachel-Tabellen pro Ortho
- Problem: gdal.Warp/Translate nannte die Kachel-Tabelle nach dem Ziel-Dateinamen ("PR_3_gesamt_layers") -> 2. Ortho: "table already exists"; Warp-Rueckgabe wurde nicht geprueft.
- Fix: Warp in Temp-GPKG <ortho>_tmp_mls.gpkg, dann Translate mit APPEND_SUBDATASET in Ziel-GPKG; Warp-Result auf RasterCount geprueft.

## v0.4.6: Gedrehte Layout-VRTs in GPKG
- Fehlerbild: „Raster table ... not correctly initialized ... Only north-up non rotated geotransform supported" – GPKG-Kacheln verweigern gedrehte Raster (Layout-VRTs tragen die Rotation aus dem Anker-Fit im Geotransform).
- Fix: gdal.Warp statt gdal.Translate (nord-up, CRS/Aufloesung via width/height/dstSRS erhalten).

## VRT-Kette (TIFF -> Profil-VRT -> Layout-VRT) – Befund 17.12.
- Layout-Plugin (profil-layout-qgis, tafel_logik.py) schreibt `*_layout.vrt` mit **absoluten** SourceFilename (`relativeToVRT="0"`, relative gegen Quell-VRT aufgeloest). Folge: Verschieben des Ordners -> VRT kaputt ("Datenquelle reparieren" am VRT-Layer).
- **Nicht** die Ursache des GPKG-Reparaturfehlers (der kam von der Subdataset-URI, gefixt in v0.4.4).
- gdal.Translate loest die VRT-Kette beim Einbetten auf -> GPKG-Kacheln sind self-contained/portabel.
- MultiLayerSaver meldet ab v0.4.5 absolute VRT-Abhaengigkeiten als Hinweis. Offener Punkt fürs Layout-Plugin: `relativeToVRT="1"`.

## v0.4.2: Raster (Orthobild-VRT) mit in die GPKG
- `alle_layer_sammeln()` liefert jetzt (knoten, layer, ist_temporaer, ist_raster); Dialog zeigt Raster mit „Raster · datei.vrt“.
- GPKG-Modus: `gdal.Translate(gpkg, quelle, format="GPKG", creationOptions=["TILED=YES","BLOCKSIZE=512","APPEND_SUBDATASET=YES"])`; Subdataset wird über `GetSubDatasets()` ermittelt und als `QgsRasterLayer("GPKG:pfad:tabelle", name, "gdal")` im Layerstack ersetzt.
- Shapefile-Modus: Raster werden mit Hinweis übersprungen.
- `alle_vektorlayer_sammeln()` entfernt (nach Umstellung unbenutzt).

## Code-Aufräumung v0.4.1
- Entfernt: `temporaere_layer_sammeln()` (nie aufgerufen), redundantes setLabelsEnabled/triggerRepaint in `_layer_speichern`.
- Verifiziert: keine unbenutzten Importe, alle Hilfsfunktionen haben Aufrufer, `py_compile` OK.

## Stand davor: v0.3.0 – alle Vektorlayer speicherbar, GeoPackage-Stile eingebettet

## v0.3.0 (neu)

- **Alle Vektorlayer, nicht nur Memory-Layer:** `alle_vektorlayer_sammeln()`
  liefert (knoten, layer, ist_temporaer) für ALLE Vektorlayer;
  `temporaere_layer_sammeln()` bleibt als abwärtskompatible Hülle.
  Dialog zeigt alle Layer mit Kennzeichnung (temporär / Quelldatei) +
  "Alle/Keine auswählen"-Buttons. Menü heißt jetzt "Layer speichern".
- **GeoPackage speichert Stile IN der Datei:** `_stil_in_gpkg_speichern()`
  exportiert den Stil via `exportNamedStyle(QDomDocument)` und schreibt
  ihn mit `saveStyleToDatabase(name, qml, True, "")` als Default-Stil in
  die layer_styles-Tabelle der .gpkg. Externe `styles/`-QMLs entfallen
  im GPKG-Modus (eine Datei ist portabel). Shapefile-Modus bleibt .qml
  neben der .shp. **Hinweis:** Der alte Vermerk "saveStyleToDatabase =
  projektgebunden, nicht portabel" bezog sich auf die persönliche
  Stildatenbank (qgis.db) – in der .gpkg landet der Stil IN der Datei.
- **Selbstüberschreibungs-Schutz:** `_quell_datei()` vergleicht die
  Quelldatei mit Ziel (.shp bzw. .gpkg); identisch → Fehlermeldung statt
  Speichern auf sich selbst.

**Stand davor: 28.09.2026 – v0.1.0 funktioniert im Test (Owner-bestätigt)**

> ~~**OFFENER PUNKT: Bug GeoPackage-Modus**~~ → **ERLEDIGT 29.09.2026**
> (Commit `04d7f52`, siehe "ERLEDIGT: GeoPackage-Stil-Fix")

Dieses Dokument sichert den Projektverlauf aus dem Entwicklungs-Chat,
damit die Arbeit angesetzt werden kann, wenn der Chat verloren geht.

## ERLEDIGT: GeoPackage-Stil-Fix (29.09.2026, Commit 04d7f52)

**Fix umgesetzt wie geplant:** Neue Funktion `_qml_pfad_fuer(format_, ziel,
shp_pfad, name)` bestimmt den QML-Pfad je Format: Shapefile → neben der
.shp; GeoPackage → Unterordner `styles/` neben der .gpkg, Dateiname vom
ORIGINALEN Layernamen (nicht Tabellenname). `_stil_speichern` und
`_stil_laden` arbeiten generisch auf dem QML-Pfad und laufen jetzt in
BEIDEN Formaten. Dialog-Beschreibung erweitert.
**Status: wartet auf Owner-Test in QGIS.**

**Gemeldet von Owner (28.09.2026):** Wählt man im Dialog **GeoPackage**
als Format, werden Stile und Beschriftungen NICHT auf die gespeicherten
Layer übernommen. (Shapefile+QML-Modus funktioniert seit Fix `3771bd4`
sauber – Owner bestätigt.)

**Ursache (per Code-Analyse gefunden, in `speicher_logik.py`):**
Die Stil-Funktionen laufen nur im Shapefile-Pfad:

```python
if shp_pfad is not None:            # nur bei Shapefile gesetzt!
    qml_meldung = _stil_speichern(layer, shp_pfad)   # Zeile ~277
...
if shp_pfad is not None:
    _stil_laden(ziel_layer, shp_pfad)                # Zeile ~296
```

Im GeoPackage-Modus ist `shp_pfad` immer `None` → QML wird weder
fuer den Quell-Layer geschrieben noch auf den geladenen Ziel-Layer
angewendet. GeoPackage selbst speichert die Stile NICHT im File,
QGIS liest sie auch nicht automatisch → alle Layer erscheinen im
Default-Stil ohne Labeling.

**Ursprünglicher Fixplan (der Umsetzung zugrunde gelegen):**
1. QML-Datei je Layer schreiben – im GeoPackage-Modus Unterordner
   `styles/` neben der .gpkg → umgesetzt via `_qml_pfad_fuer()`
2. `_gespeicherten_laden()` – QML-Pfad zentral in `speichern()`
   bestimmen → umgesetzt
3. `_stil_laden(ziel_layer, qml_pfad)` in beiden Modi aufrufen →
   umgesetzt (`if qml_pfad is not None`-Logik, kein `shp_pfad`-Check
   mehr fürs Styling)
4. QML-Dateiname vom ORIGINAL-Layernamen ableiten → umgesetzt
   (`dateiname_bereinigen(name)` im styles/-Ordner)
5. Test beider Formate → **offen, Owner testet**

**Alternative (verworfen):** `saveStyleToDatabase()` – projektgebunden,
nicht portabel. QML-Dateien sind die bessere Lösung (mit .gpkg
zusammen weitergebbar).

**Zusätzlich gemeldet/geplant (siehe unten 'Offene Ideen'):**
- Zielordner in QGIS-Einstellungen merken
- „Alle auswählen/keine"-Buttons
- Temp-Layer optional ausblenden
- Plugin-Icon

## ERLEDIGT: Zielordner-Default = Orthobild-Verzeichnis (Dez 2026, PR #4)

**Umgesetzt in `auswahl_dialog.py`:** Der Zielordner wird nicht mehr hart auf
`C:\Users\...` (`os.path.expanduser("~")`) vorbelegt, sondern:
1. **Verzeichnis des geladenen Orthobilds** – erstes dateibasiertes
   Rasterlayer (GeoTIFF) im Projekt (`_ortho_verzeichnis()`, Quelle ueber
   `layer.source()`, `|`-Optionen abgeschnitten, Existenz per `os.path.isfile`)
   → beim Owner das V:\-Laufwerk
2. Fallback: **zuletzt verwendeter Ordner** aus QgsSettings
   (`MultiLayerSaver/zielOrdner`), dann Home
3. GeoPackage-Datei analog: gemerkter Pfad (`MultiLayerSaver/gpkgDatei`),
   sonst `layers.gpkg` im Orthobild-Verzeichnis, sonst Home

Nach OK wird das gewaehlte Ziel in QgsSettings gemerkt
(`_einstellungen_speichern`). **Status: wartet auf Owner-Test in QGIS.**

## Zweck des Plugins

Speichert **mehrere temporäre (Memory-)Layer gleichzeitig und inklusive
Styling und Beschriftung** dauerhaft ab und ersetzt sie an derselben
Stelle im Layerstack. Entwickelt für die Layer der Plugins:

- **ProfilKoordinatensystem** –
  https://github.com/Itsaoipk/profil-koordinatenraster-qgis
- **Profil_Ortho_Import** –
  https://github.com/Itsaoipk/asbuilt-orthobild-import-qgis

Funktioniert aber mit allen Memory-Layern im QGIS-Projekt.

## Warum dieses Plugin existiert (Problemgeschichte)

1. Die beiden Import-Plugins erzeugen viele temporäre Layer
   (Achsen, Ticks, Kreuze, X_/Y_Beschriftung, Passpunkte, Aufmaß Profil …).
2. QGIS-Batch-Saver (z. B. VectorBatchSaver) speichern nur die **Daten**,
   nie Renderer und Labeling → Beschriftungen gehen verloren; gespeicherte
   Layer tauchen nicht im Layerstack auf.
3. Erster Versuch: Speicherfunktion **in** die Plugins einbauen
   (PR #33 im Raster-Repo, PR #37 im Ortho-Repo). Scheiterte in QGIS mit
   „Gespeicherter Layer konnte nicht geladen werden" (GeoPackage-Layer
   luden nicht).
4. **Entscheidung des Owners:** Plugins schlank halten, Speichern als
   **eigenständiges Plugin**. Die eingebauten Funktionen wurden reverted:
   - Raster-Repo: PR #34 (Revert, gemerged)
   - Ortho-Repo: PR #38 (Revert, gemerged)
5. Neues Repo angelegt (dieses), Plugin von Grund auf gebaut – getestet
   und funktionsfähig.

## Architektur

```
plugin/multilayersaver/
├── __init__.py                 # classFactory
├── metadata.txt                # v0.1.0, QGIS ≥ 3.16
├── auswahl_dialog.py           # Dialog: Checkboxen je Layer,
│                               #   Zielordner, Formatwahl
├── speicher_logik.py          # Kern (siehe unten)
└── multilayer_saver_plugin.py  # Menüeintrag + Ablauf + Ergebnismeldung
```

### Bedienung
Erweiterungen → MultiLayerSaver → „Temporäre Layer speichern" →
Layer (alle vorausgewählt) prüfen, Zielordner wählen, Format belassen
(Shapefile+QML) oder GeoPackage wählen → OK.

### Formate
- **Shapefiles + QML (Standard):** `.shp` pro Layer, Styling + komplettes
  Labeling als `.qml` daneben. Weitergabe-freundlich (Owner übergibt
  Shapefiles ggf. an die Landesdenkmalpflege; GeoPackage macht bei ihm
  öfter Probleme).
- **GeoPackage (optional):** alle Layer in einer `.gpkg`.

## Kernlogik (speicher_logik.py) – Ablauf pro Layer

1. Memory-Layer sammeln (Layer-Tree-Knoten + Layer je `findLayers()`,
   Filter `providerType() == "memory"`)
2. Shapefile schreiben (`writeAsVectorFormatV3`, mit Fallback für
   QGIS-API-Varianten)
3. QML-Stil schreiben: `layer.saveNamedStyle(qml_pfad)`
4. Gespeicherten Layer laden (`QgsVectorLayer(..., "ogr")`),
   `isValid()` prüfen
5. QML auf geladenen Layer anwenden (`loadNamedStyle`)
6. Im Layerstack ersetzen: neue Layer-Tree-Node an derselben Position
   in dieselbe Gruppe, danach `removeMapLayer(alte_id)`

## Behobene Bugs (wichtig fürs Verständnis des Codes!)

1. **Erfolgsmeldung als Fehler gewertet:**
   `saveNamedStyle()` liefert `(meldung, erfolg)`. Der Meldungstext
   („Vorgabestildatei als … gespeichert") wurde fälschlich als Fehler
   interpretiert → Abbruch vor der Layerstack-Ersetzung.
   Fix: Erfolg-Flag (`ergebnis[-1]`) auswerten + QML auf Existenz prüfen.
2. **Use-after-free beim Ersetzen:**
   Nach `removeMapLayer()` löscht QGIS sofort das C++-Objekt des
   Memory-Layers. Ein Zugriff auf `layer.name()` danach crashte mit
   „wrapped C/C++ object of type QgsVectorLayer has been deleted".
   Fix (3 Änderungen):
   - `name = layer.name()` einmal am Schleifenanfang cachen
   - `erfolgte.append(name)` VOR der Layerstack-Ersetzung
   - In `_im_layerstack_ersetzen`: `knoten.layerId()` statt
     `knoten.layer().id()` (kein Zugriff auf das Layer-Objekt)

## Commits (main)

- `d5a7a4e` – Plugin-Grundstruktur v0.1.0
- `7104f15` – Fix: Erfolgsmeldung von saveNamedStyle nicht als Fehler
- `3771bd4` – Fix: Use-after-free beim Layerstack-Ersetzen

## Sandbox-/GitHub-Besonderheiten (falls Agent wieder ansetzt)

- Git-HTTPS-Push und REST-API für **neue/gelegentliche Repos** schlagen
  in der Sandbox fehl (401/„Repository not found"), obwohl `gh repo list`
  die Repos zeigt und GET auf `/user/repos` volle Rechte meldet.
- **Zuverlässiger Weg: GraphQL-API** mit `createCommitOnBranch`
  (Dateien base64-kodiert als `fileChanges.additions`):
  1. HEAD-OID holen: `repository.defaultBranchRef.target.oid`
  2. Mutation `createCommitOnBranch` mit `branch.repositoryNameWithOwner`
     + `branchName`, `expectedHeadOid` = HEAD-OID
- **Bei leeren Repos** funktioniert das nicht → Owner muss zuerst per
  Web-UI eine README.md anlegen („Add a README file"), dann klappt es.
- Revert-PRs: Raster-Repo #34 gemerged; Ortho-Repo PR #38: Branch
  `vibe/revert-speichern-07e5df` wurde ebenfalls via GraphQL-Commit
  erstellt und gemerged.

## Offene Ideen (Owner hat noch nicht entschieden)

- ~~Zielordner in QGIS-Einstellungen merken~~ → **ERLEDIGT Dez 2026 (PR #4),
  Default = Verzeichnis des Orthobilds, siehe "ERLEDIGT: Zielordner-Default"**
- „Alle auswählen/keine"-Buttons im Dialog
- Temp-Layer optional nur ausblenden statt ersetzen
- Plugin-Icon für die Toolbar

## Grenzen von Shapefiles (Dokumentation für Nutzer)

- Feldnamen max. 10 Zeichen
- ein Geometrietyp pro Layer
- Umlaute in Feldnamen werden ggf. angepasst

## Workflow-Empfehlung (Owner-abgesegnet)

**GeoPackage als Arbeitsformat, Shapefile als Abgabeformat:**

- **Tägliche Arbeit / Archiv / eigener Datenbestand → GeoPackage:**
  eine Datei pro Datensatz statt 40+ Einzeldateien, keine verlorenen
  .dbf/.prj beim Kopieren, lange Feldnamen + Umlute ok, beliebig viele
  Layer in einer .gpkg (perfekt für Profil-Aufmaße).
- **Weitergabe nach außen (Landesdenkmalpflege, Behörden, ArcGIS-
  Häuser) → Shapefile:** Ur-Standard, jede Software liest es,
  10-Zeichen-Feldnamen-Limits sind bei den Plugin-Layern unkritisch.

**Praktischer Ablauf mit MultiLayerSaver:**
1. Bearbeitung: GeoPackage-Modus → ein File, alles drin, archivierbar
2. Abgabe: Shapefile-Modus → Ordner mit .shp+.qml pro Layer, zippen,
   wegschicken

**Einschränkungen GeoPackage-Weg:**
- Stil liegt NEBEN der .gpkg im styles/-Ordner → beim Weitergeben
  den Ordner mitgeben (Empfänger mit QGIS). Für Fremd-Abgabe eh
  Shapefile+QML nehmen.
- Fallback bei zickenden Tools bleibt Shapefile (Owner hatte früher
  „immer wieder Probleme mit GeoPackage" – jetzt stiltechnisch gelöst).

**Kurzfazit: Daten bleiben bei Dir → GeoPackage. Daten reisen raus →
Shapefile. Beides per Mausklick im Plugin, keine Festlegung nötig.**

## FAQ: "Hey, wie war das nochmal mit QML, Shapefile und dem Kram?"

**Für alle, die es kurz brauchen (Dummies-Erklärung, bitte erhalten!):**

### Was ist ein Shapefile?
Keine einzelne Datei, sondern ein Satz von mindestens 4 Dateien,
die zusammengehören (QGIS zeigt sie als eine an):
```
Achsen.shp  -> Geometrie (WO ist die Linie)
Achsen.shx  -> Index (wo steht was in der .shp)
Achsen.dbf  -> Attributtabelle (WAS ist es: Typ, Laenge)
Achsen.prj  -> Koordinatensystem
```
Vorteile: Ur-Standard, JEDE Software liest es (ArcGIS, CAD,
Landesdenkmalpflege...). Nachteile: 4+ Dateien, Feldnamen max.
10 Zeichen, Umlaute boesen, nur ein Geometrietyp pro Layer.

### Was ist ein GeoPackage?
EINE einzige .gpkg-Datei (= kleine SQLite-Datenbank), in der alle
Layer stecken. Vorteile: eine Datei fuer alles, laengere Feldnamen,
mehrere Layer. Nachteile: juengeres Format, aeltere Systeme koennen
es evtl. nicht lesen (und Owner hatte schon Probleme damit).
Merksatz: Shapefile = Mappe mit losen Blaettern (jeder kann lesen,
Blaetter koennen fehlen). GeoPackage = Schnellhefter mit allem
zusammen.

### Was ist QML?
Die "Frisier-Anweisung" fuer einen Layer: Farbe, Linienbreite,
Schriftgroesse, wo die Beschriftungen sitzen. Die .shp sagt WO etwas
ist - die QML sagt, WIE es aussieht.
WICHTIG: Shapefiles koennen KEIN Styling speichern (1980er-Format).
Deshalb liegt die QML NEBEN den Daten (gleicher Basisname):
```
Achsen.shp   <- Daten
Achsen.qml   <- Stil/Labeling-Anweisung
```
(Fussnote: QML heisst hier "QGIS Markup Language" - hat NICHTS mit
der Qt-Programmiersprache QML zu tun.)

### Woher weiss ein Shapefile, wie es aussieht?
Es WEISS ES NICHT. QGIS muss sich den Stil woanders holen:
1. aus dem Projekt-Protokoll (.qgz/.qgs) - Normalfall
2. aus einer QML-Datei neben den Daten
3. aus der persoenlichen Stildatenbank (qgis.db im Profil)
4. sonst: Zufalls-Default-Stil (bunt, ohne Labeling)

### Wie macht QGIS das ohne unser Plugin?
Ueber das PROJEKT: Die .qgs/.qgz speichert fuer jeden Layer die
komplette Stil-Anweisung. Deshalb sieht gespeichertes Projekt immer
gleich aus. ABER: Projekt weg = Stil weg. Fuer Weitergabe
(Landesdenkmalpflege, Kollegen, Archiv) braucht es die QML neben
den Daten - genau das schreibt unser Plugin automatisch.

### Warum ging GeoPackage-Stil verloren (der Bug von 29.09.)?
Eine .gpkg IST eine Datenbank. QGIS behandelt sie wie eine DB-
Verbindung: loadNamedStyle(pfad) suchte zuerst einen Stil IN der
Datenbank statt die QML-Datei zu lesen -> Layer kamen im Default-
Stil ohne Labeling. Fix laut qgis/QGIS#54515:
`loadNamedStyle(qml_pfad, True)` - das True erzwingt das Laden aus
der DATEI. Zusaetzlich setLabelsEnabled(quelle.labelsEnabled())
und triggerRepaint().

### WTF ist ein AST-Check?
Der Computer "liest" den Code vor dem Upload und prueft seine
Struktur (z.B.: wird die neue Funktion ueberall mit 4 Argumenten
aufgerufen?). py_compile = Rechtschreibpruefung (Klammern...),
AST = Logik-Trockentest. QGIS laeuft in der Sandbox nicht, deshalb
ist der Owner-Test in QGIS der wahre Pruefstand.

## SESSION-REGEL (Dez 2026)
- **Bei 404/Flag (z. B. GitHub-Repo/API ploetzlich 404 trotz PAT):** SESSION-HANDOVER in der KONTEXT.md DES JEWEILS ARBEITENDEN REPOS aktualisieren (Stand, offene Punkte, naechste Schritte) und eine NEUE Sitzung starten - nicht in der kaputten Sitzung weiterdebuggen. (Regel eingefuehrt in profil-tafellayout-qgis- via PR #29; hier in allen Repos gespiegelt, damit die neue Sitzung sie findet, egal in welchem Repo gearbeitet wird.)
