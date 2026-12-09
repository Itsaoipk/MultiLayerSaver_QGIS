# Archäologischer SFM/Photogrammetrie-Workflow mit QGIS

> Gedächtnis-Dokument für den kompletten Arbeitsablauf rund um die drei QGIS-Plugins.
> Plugin-Details und Bug-Historie: siehe `KONTEXT.md` im selben Repo.

## 1. Beteiligte Werkzeuge

| Werkzeug | Zweck | Repo |
|---|---|---|
| **Profil-Koordinatenraster** (QGIS-Plugin) | Legt Koordinatenraster über Profil-Pseudo-Koordinaten im Kartenbild | `Itsaoipk/profil-koordinatenraster-qgis` |
| **Asbuilt-Orthobild-Import** (QGIS-Plugin, RcProfilImporter v2.31.1) | Importiert RealityCapture-Orthobilder als GeoTIFF + verankert sie an Vermessungs-/Passpunkten | `Itsaoipk/asbuilt-orthobild-import-qgis` |
| **MultiLayerSaver** (QGIS-Plugin) | Speichert mehrere temporäre Memory-Layer gleichzeitig inkl. **Styling und Beschriftung** (Shapefile+QML oder GeoPackage) | `Itsaoipk/MultiLayerSaver_QGIS` |

## 2. Etablierter Gesamtworkflow (getestet und bestätigt)

1. **Vermessungsdaten**: Aufmessung als Punkt-Shapefile mit Feldern `Punkt_ID`
   (Muster `PR_<Profil>_<Gruppe>_<Nr>`), `Rechts`, `Hoch`, `oHoehe` plus
   RC-internen Feldern (`Use`, `Pr_Nr`, `View`, `X`, `Y`, `Z`).
   Gruppen-Präfixe: `GR` = Profilpunkte, **`PP` = Passpunkte**, `B<n>` = Befund n.
   Alle Punkte liegen in EINEM Layer.
2. **Passpunkte trennen** in QGIS: Layer-Filter `"Punkt_ID" LIKE '%_PP_%'`
   → Rechtsklick → Export → Features speichern unter → `Passpunkte_<Profil>.shp`
   → Filter am Originallayer zurücksetzen. (Analog für GR/B-Gruppen.)
3. **Georeferenzierung in RealityCapture**: Kontrollpunkte (PP) anlegen/importieren,
   den Bildern zuordnen, Koordinatensystem einstellen (UTM 32N / EPSG:25832),
   Registration prüfen (Fehler sollte im Zentimeterbereich liegen).
4. **Orthobild-Export** aus RC als GeoTIFF (schreibt Georeferenzierung automatisch ins Bild).
5. **Orthobild-Import in QGIS** via RcProfilImporter: Orthobild laden,
   Passpunkt-Shapefile als Punktquelle, **Anker-Modus** (mind. 3–4 PP direkt im
   Ortho anklicken). Das Plugin berechnet Rotation + Maßstab aus den Klicks.
6. **Qualitätskontrolle**: Anker-Restfehler (RMS) prüfen – referenzierter Testlauf:
   Rotation +1,27°, Maßstab 0,9911, **RMS 0,4 cm** = sehr gut (Klickgenauigkeitsgrenze).
   Wichtig: auch die **nicht** als Anker angeklickten Passpunkte auf den sichtbaren
   Markern kontrollieren – wenn alle 9 sitzen, ist die Verankerung über die
   komplette Profillänge bestätigt.
7. **Speichern** der temporären Layer ('Passpunkte', 'Aufmass Profil') mit dem
   **MultiLayerSaver**.

## 3. Format- und Abgabekonvention

- **GeoPackage = Arbeitsformat** im laufenden Projekt (eine Datei, viele Layer,
  Stile im `styles/`-Unterordner als QML).
- **Shapefile+QML = Abgabeformat** an die Landesdenkmalpflege (Branchenstandard,
  QML neben der .shp mit gleichem Basisnamen).
- **Testdaten vs. Abgabe**: Zum Testen der Pipeline dürfen modifizierte
  Vermessungsdaten verwendet werden; für die finale Abgabe immer die
  Original-Aufmessung.

## 4. Bekannte Stolperfallen (aus MultiLayerSaver-Entwicklung)

1. **QGIS-Bug #54515**: Bei GeoPackage/DB-Layern lädt `loadNamedStyle(pfad)` den
   Default-Stil aus der Stildatenbank statt aus der Datei → immer
   `loadNamedStyle(pfad, True)` aufrufen (True erzwingt Datei-Ladung), danach
   `setLabelsEnabled()` + `triggerRepaint()`.
2. **Use-after-free**: Nach `removeMapLayer()` ist das C++-Objekt weg – nie danach
   auf das Layer-Objekt zugreifen; Layer-Namen und `knoten.layerId()` vorher cachen.
3. **`saveNamedStyle`-Rückgabe**: Gibt Tupel zurück, Erfolg steht im letzten Element
   (`ergebnis[-1]`) – nicht den Rückgabewert selbst als Fehler werten.
4. **Shapefile-Grenzen**: Feldnamen max. 10 Zeichen, bereinigte Tabellennamen –
   QML-Dateinamen vom ORIGINALEN Layernamen ableiten.

## 5. Offene Projekte

1. **.bat-Ordnerstruktur-Tool** (beschlossen, wartet auf Nutzereingabe):
   Windows-Batch, die per Doppelklick/SendTo standardisierte
   Profil-Projektordner anlegt (Schema `2026_0391_PR5_5_AB`).
   **Benötigt**: (a) Ordnerliste aus echtem Projekt, (b) Details Namensschema,
   (c) Entscheidung Speicherort (`shell:sendto` vs. Doppelklick).
2. **MultiLayerSaver-Ideen** (in KONTEXT.md dokumentiert, nicht entschieden):
   Alle/keine-Buttons im Dialog, Temp-Layer optional nur ausblenden statt
   ersetzen. (Erledigt: Zielordner-Default = Orthobild-Verzeichnis auf V:\,
   PR #4; Plugin-Icon, v0.2.0 / PR #1.)
