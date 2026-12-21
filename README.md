# MultiLayerSaver (QGIS-Plugin)

Speichert mehrere Vektorlayer **gleichzeitig und inklusive Styling und
Beschriftung** dauerhaft ab und ersetzt sie an derselben Stelle im
Layerstack. Alle Vektorlayer des Projekts stehen zur Auswahl –
**temporäre (Memory-)Layer ebenso wie dateibasierte Layer** (Shapefile,
GeoPackage, PostGIS …). Entwickelt für die Layer der Plugins
[ProfilKoordinatensystem](https://github.com/Itsaoipk/profil-koordinatenraster-qgis)
und [Profil_Ortho_Import](https://github.com/Itsaoipk/asbuilt-orthobild-import-qgis),
funktioniert aber mit allen Vektorlayern im Projekt.

## Problem, das das Plugin löst

- QGIS-eigene/andere Batch-Saver speichern nur die Daten, aber **nie
  Renderer und Labeling** – Beschriftungen gehen verloren.
- Gespeicherte Layer tauchen nicht im Layerstack auf, die temporären
  Layer bleiben stehen.

MultiLayerSaver schreibt pro Layer zusätzlich eine **QML-Stildatei**
und wendet sie sofort wieder an: Die Karte sieht nach dem Speichern
exakt identisch aus.

## Formate

| Format | Standard | Beschreibung |
|---|---|---|
| **Shapefiles + QML** | ✅ | `.shp` pro Layer, Styling + Labeling als `.qml` daneben. Weitergabe-freundlich (z. B. Landesdenkmalpflege). |
| GeoPackage | optional | Alle Layer in einer `.gpkg`, **Stile inklusive Labeling direkt in der Datei** (Tabelle `layer_styles`) – QGIS lädt sie automatisch, die eine Datei ist komplett portabel. |

## Bekannte QGIS-Fallen (beim GPKG-Stil-Speichern)

- **qgis/QGIS#42988:** `saveStyleToDatabase()` schreibt bei mehreren Layern in eine GPKG einen falschen `f_table_name` in `layer_styles` → Drag&Drop lädt „wirre“ Stile. Lösung: Stil per `importNamedStyle` in den gespeicherten Layer importieren, dann `saveStyleToDatabaseV2` mit dem echten Tabellennamen (so macht es der QGIS-Kern in `native:package`).
- **qgis/QGIS#54515:** Bei DB-Layern lädt `loadNamedStyle(pfad)` ohne `True`-Flag den Stil aus der Stildatenbank statt aus der Datei → immer `loadNamedStyle(pfad, True)`.
- `saveStyleToDatabase` liefert je nach QGIS-Version einen String (`''` = Erfolg) oder ein Tupel – defensiv auswerten.
- `loadNamedStyle` kann ohne Exception `False` liefern → Rückgabewert prüfen.
- OGR-Meldung „X.shp is not a directory“ bedeutet: Zieldatei existiert bereits und ist gesperrt (von geladenem Layer) – nicht wörtlich nehmen.
- Wiederholtes Speichern in dieselbe .gpkg akkumuliert `layer_styles`-Einträge → vor dem Schreiben vorhandene DB-Stile des Layers löschen.
- Vorbild-Plugins: [save_all_to_gpkg](https://github.com/gorniakgrzegorz/save_all_to_gpkg) (eine .gpkg mit eingebetteten Default-Stilen), [SaveAllScript](https://github.com/CaptainDang/save_all) (nutzt `native:package` mit `SAVE_STYLES=True`).

## Versionshistorie

- **v0.4.11** – **Subdataset-Prüfung direkt per `GPKG:<pfad>:<tabelle>`:** `GetSubDatasets()` lieferte nach dem Warp teils `(keine)`, weil GDAL den gecachten Handle der vorherigen Öffnung zurückgab. Jetzt wird das Subdataset direkt geöffnet und auf Rasterbänder geprüft.
- **v0.4.10** – **Fehlalarm bei Subdataset-Prüfung gefixt:** GDAL liefert Subdataset-URIs unter Windows mit Backslashes (`GPKG:P:\…:tabelle`), der Vergleich lief über den vollen URI mit Forward-Slashes → „nicht gefunden“, obwohl die Kacheln korrekt in der GPKG lagen. Vergleich jetzt über den Tabellennamen (nach dem letzten Doppelpunkt, case-insensitiv).
- **v0.4.9** – **Diagnose bei fehlenden Raster-Kacheln:** VRT-Quellen werden vor dem Warp auf Existenz geprüft (fehlende TIFFs liefern sonst ein „leeres“ Raster ohne Subdataset); bei fehlendem Subdataset werden die vorhandenen in der Fehlermeldung aufgelistet.
- **v0.4.8** – **Kachel-Tabelle via `RASTER_TABLE` statt Temp-Datei:** Die dokumentierte GDAL-Creation-Option `RASTER_TABLE=<ortho>` (+ `APPEND_SUBDATASET=YES`) benennt die Kachel-Tabelle direkt eindeutig – einfacher und battle-tested (GDAL-Doku, GIS StackExchange). Warp direkt in die Ziel-GPKG, Subdataset `GPKG:<pfad>:<ortho>` wird verifiziert.
- **v0.4.7** – **Eindeutige Kachel-Tabellen pro Ortho:** `gdal.Warp` schrieb die Kacheln als Tabelle nach dem *GPKG-Dateinamen* (Kollision „table already exists“ beim 2. Ortho). Jetzt: Warp in Temp-GPKG mit eindeutigem Namen, dann `Translate` mit `APPEND_SUBDATASET` in die Ziel-GPKG; Warp-Rückgabewert wird geprüft.
- **v0.4.6** – **Gedrehte VRTs (Layout-Orthos) landen doch in der GPKG:** GPKG-Kacheln unterstützen nur north-up-Raster („missing call to SetGeoTransform()“). Statt `gdal.Translate` wird `gdal.Warp` verwendet – rechnet das rotierte VRT vor dem Schreiben in ein nord-up-Raster um (CRS und Auflösung bleiben erhalten).
- **v0.4.5** – **VRT-Portabilitäts-Hinweis:** Beim Einbetten einer VRT werden absolute `SourceFilename`-Abhängigkeiten (`relativeToVRT="0"`, typisch für Layout-VRTs) als Hinweis in der Abschlussmeldung ausgegeben. Die GPKG-Kacheln selbst sind self-contained.
- **v0.4.4** – **Raster-Einbettung ohne Layer-Umbiegung:** Raster (VRT/Ortho) werden als Kacheln in die .gpkg geschrieben, der Original-Layer bleibt im Projekt (Hinweis in der Abschlussmeldung). Hintergrund: QGIS speichert GPKG-Raster-Subdatasets teils in der Vektor-URI-Form (`"pfad"|layername=tabelle`) – das führte zu „Datenquelle reparieren“ mit Ausrufezeichen. Jetzt kann kein kaputter Layer mehr entstehen.
- **v0.4.3** – Raster-URI robuster: Subdataset-URI wird explizit als `GPKG:<pfad>:<tabelle>` gebaut (Tabellenname per `rsplit`, wegen Laufwerks-Doppelpunkt unter Windows), per GDAL gegengeprüft (Rasterbänder vorhanden) und das QgsRasterLayer auf `isValid()` geprüft – bei Fehler bleibt der Original-Layer erhalten und die genaue URI landet in der Fehlermeldung (vorher: kaputter Layer mit Vektor-URI `|layername=…` im Projekt).
- **v0.4.2** – **Raster/Orthobilder (VRT, GeoTIFF) landen mit in der GeoPackage:** Der Dialog listet jetzt alle Layer inkl. Raster (Kennzeichnung „Raster“). Im GPKG-Modus werden Raster via GDAL (`gdal.Translate`, `format=GPKG`, `APPEND_SUBDATASET=YES`, `TILED=YES`) als Kacheln in dieselbe .gpkg geschrieben und im Layerstack ersetzt. Im Shapefile-Modus werden Raster mit Hinweis übersprungen.
- **v0.4.1** – Aufräumen nach erfolgreichem Owner-Test: unbenutzte Funktion `temporaere_layer_sammeln()` entfernt, redundantes Labeling/Repaint in `_layer_speichern` gestrichen, Doku vervollständigt (Fehlerrunden in KONTEXT.md).
- **v0.4.0** – **Stil-Einbettung wie im QGIS-Kern (`native:package`):** Vor `saveStyleToDatabase` wird der Stil per `importNamedStyle(QDomDocument)` in den gespeicherten GPKG-Layer importiert, `qgis/overwriteStyle=true` unterdrückt die Rückfrage, und `saveStyleToDatabaseV2(< Tabellenname >, …, useAsDefault=true)` schreibt den Default-Stil mit korrektem `f_table_name`. Damit ist qgis/QGIS#42988 umgangen (mehrere Layer → falscher f_table_name → wirre Stile beim Drag&Drop). Referenz: `qgsalgorithmpackage.cpp` (SAVE_STYLES) und Plugin „save_all_to_gpkg“ (gorniakgrzegorz).
- **v0.3.9** – **Keine wirren Stile mehr in der GPKG:** Vor dem Schreiben werden vorhandene DB-Stile des Layers aus `layer_styles` gelöscht (`listStylesInDatabase` + `deleteStyleFromDatabase`). Sonst akkumulieren sich bei wiederholtem Speichern in dieselbe .gpkg mehrere Einträge/Defaults – QGIS lädt dann falsche oder chaotische Stile.
- **v0.3.8** – **Stil doppelt in der GPKG verankern:** Nach dem Anwenden des Stils auf den Ziel-Layer wird zusätzlich `saveDefaultStyle()` aufgerufen – damit liegt der Stil mit `useAsDefault = 1` in `layer_styles`, und QGIS wendet ihn beim Hinzufügen der .gpkg (z. B. Drag&Drop) automatisch an. (Neben `saveStyleToDatabase` und der QML im `styles/`-Ordner.)
- **v0.3.7** – **Doppelte Layernamen auch im Shapefile-Modus verlustfrei:** Zwei Layer mit gleichem Namen im selben Lauf bekommen eindeutige Zieldateien (`Aufmaß Profil_2.shp` …) mit Hinweis – vorher schrieb der zweite auf die Datei des ersten und warf diesen aus dem Projekt („die Hälfte fehlt“).
- **v0.3.6** – **saveStyleToDatabase-Rückgabe korrekt interpretiert + eindeutige QML-Namen:** QGIS 3.44 liefert einen einfachen String zurück (`''` = leere Fehlermeldung = Erfolg) – wird jetzt als Erfolg gewertet, statt als Fehlermeldung. Doppelte Layernamen (z. B. mehrere Profile mit „Aufmaß Profil“) erzeugen eindeutige QML-Dateinamen im `styles/`-Ordner (`Aufmaß Profil_2.qml`), passend zum GPKG-Tabellennamen.
- **v0.3.5** – **Stil-Anwendung auf GPKG-Layer abgesichert:** Die QML wird immer in den `styles/`-Ordner neben die .gpkg geschrieben; der Stil wird zusätzlich per `QgsMapLayerStyle` direkt auf den geladenen Layer kopiert und per `loadNamedStyle(..., True)` aus der Datei geladen – mit Prüfung des Rückgabewerts (QGIS meldet Fehlschlag sonst nicht). Schlägt das Anwenden fehl, erscheint ein Hinweis in der Abschlussmeldung (Layer wird trotzdem ersetzt). `saveStyleToDatabase` in die `layer_styles`-Tabelle bleibt zusätzlich aktiv.
- **v0.3.4** – **Alle Layer landen in der GPKG + Stile sofort sichtbar:** Doppelte Layernamen (z. B. Memory-Layer + gleichnamiger dateibasierter Layer) bekommen eindeutige GPKG-Tabellennamen (`name_2`, …) mit Hinweis, statt sich gegenseitig zu überschreiben. Der Stil wird zusätzlich per `QgsMapLayerStyle` direkt auf den neu geladenen Layer kopiert – die ersetzten Layer zeigen im Projekt sofort wieder Styling und Beschriftung (in der .gpkg liegen sie ohnehin in `layer_styles`).
- **v0.3.3** – **Robuster GeoPackage-Stil-Export:** `saveStyleToDatabase()` wird defensiv aufgerufen (ältere QGIS-Versionen liefern abweichende Rückgaben – der Fehler „not enough values to unpack (expected 2, got 0)“ ist damit behoben). Schlägt das Schreiben in die `layer_styles`-Tabelle fehl, Fallback auf QML-Datei im `styles/`-Ordner neben der .gpkg. Jeder Layer wird außerdem in try/except gekapselt – ein Layerfehler bricht nicht mehr die restlichen Layer ab.
- **v0.3.2** – **Vor dem Überschreiben wird gefragt:** Existiert eine Zieldatei im gewählten Zielordner bereits (ggf. belegt von einem geladenen alten Layer), erscheint eine Ja/Nein-Abfrage (Default: Nein). Bei „Ja“ wird überschrieben und der alte Layer ersetzt, bei „Nein“ werden die betroffenen Layer übersprungen und in den Hinweisen aufgeführt.
- **v0.3.1** – **Überschreiben blockierter Zieldateien wieder möglich:** Blockiert ein bereits geladener (alter) Layer die Zieldatei, wird er jetzt automatisch aus dem Projekt entfernt und die Datei überschrieben (mit Hinweis in der Abschlussmeldung) – statt der irreführenden OGR-Meldung „is not a directory“. Löschfehler werden mit Dateipfad gemeldet, `.cpg` wird mitgelöscht.
- **v0.3.0** – **Alle Vektorlayer speicherbar + GeoPackage mit eingebetteten Stilen:** Der Dialog listet jetzt alle Vektorlayer des Projekts (temporäre Memory-Layer *und* dateibasierte Layer, mit Kennzeichnung und „Alle/Keine auswählen“-Buttons). GeoPackage speichert Styling und Labeling direkt **in der .gpkg** (`saveStyleToDatabase`, als Default-Stil) statt nur als externe QML im `styles/`-Ordner. Schutz gegen Selbstüberschreiben (Layer auf eigene Quelldatei speichern) mit klarer Fehlermeldung.

- **v0.2.0** – **Toolbar-Button mit eigenem SVG-Icon:** "Temporäre Layer speichern" zeigt in der QGIS-Werkzeugleiste jetzt ein eigenes Icon (drei gestapelte Layer-Rauten – der Layerstack – mit grüner Diskette als Speichern-Symbol, `icon.svg`); gilt via `metadata.txt` auch als Plugin-Symbol im Erweiterungs-Dialog. Tooltip beim Hovern. Der Toolbar-Button war bereits vorhanden, hatte bisher aber nur ein Text-Label. Menüeintrag bleibt parallel bestehen.

## Bedienung

1. **Erweiterungen → MultiLayerSaver → „Layer speichern"**
2. Im Dialog: Layer per Checkbox abwählen (alle Vektorlayer vorausgewählt), Zielordner bzw. GeoPackage-Datei wählen, Format belassen (Shapefile) oder umschalten
3. Speichern – die ausgewählten Layer werden im Layerstack durch die gespeicherten ersetzt

## Fehlerdiagnose

Jeder Layer wird einzeln geprüft: Wurde die Datei erzeugt? Lässt sich
der gespeicherte Layer laden und ist er valide? Bei Problemen erscheint
eine Meldung mit **Dateipfad und Ursache** pro Layer – der Rest wird
trotzdem gespeichert.

## Installation

Ordner `plugin/multilayersaver` nach
`<QGIS-Profil>/python/plugins/multilayersaver` kopieren und in QGIS
aktivieren.

## Struktur

```
plugin/multilayersaver/
├── __init__.py                 # classFactory
├── metadata.txt
├── auswahl_dialog.py            # Layer-Auswahl, Ziel, Format
├── speicher_logik.py            # Schreiben, QML, Layerstack-Ersetzung
└── multilayer_saver_plugin.py   # Menü + Ablauf
```

## Grenzen von Shapefiles (bekannt und unkritisch hier)

- Feldnamen max. 10 Zeichen (ggf. Kürzung durch QGIS/GDAL)
- ein Geometrietyp pro Layer
- Umlaute in Feldnamen werden beim Export ggf. angepasst
