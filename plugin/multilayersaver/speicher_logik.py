"""MultiLayerSaver - Kernlogik.

Speichert Vektorlayer (temporare Memory-Layer UND dateibasierte Layer)
als Shapefiles (Standard, mit QML-Stildatei inklusive Labeling) oder
als GeoPackage (Stile werden IN die .gpkg geschrieben, Tabelle
layer_styles) und ersetzt die Quell-Layer an derselben Stelle im
Layerstack.

Fehler werden pro Layer sauber diagnostiziert: Datei existiert?
Layer ladet und ist valide? Die Meldung nennt Pfad und Ursache.
"""

import os
import re

from qgis.PyQt.QtWidgets import QMessageBox
from qgis.PyQt.QtXml import QDomDocument
from qgis.core import (
    QgsProject,
    QgsSettings,
    QgsVectorFileWriter,
    QgsVectorLayer,
    QgsRasterLayer,
    QgsLayerTreeLayer,
    QgsMapLayerStyle
)

SHP_ERWEITERUNGEN = (".shp", ".shx", ".dbf", ".prj", ".qml", ".cpg")


def alle_layer_sammeln():
    """Alle Layer des Projekts samt Layer-Tree-Knoten.

    Rueckgabe: Liste von (knoten, layer, ist_temporaer, ist_raster).
    Vektorlayer: temporär = Memory-Layer (providerType "memory").
    Raster (z. B. Orthobild-VRT) werden nur im GeoPackage-Modus
    gespeichert (als Raster-Tiles in derselben .gpkg).
    """

    ergebnis = []
    root = QgsProject.instance().layerTreeRoot()

    for knoten in root.findLayers():
        layer = knoten.layer()
        if isinstance(layer, QgsRasterLayer):
            ergebnis.append((knoten, layer, False, True))
        elif isinstance(layer, QgsVectorLayer):
            ergebnis.append(
                (knoten, layer, layer.providerType() == "memory", False)
            )

    return ergebnis


def dateiname_bereinigen(name):
    """Layername als dateisystemtauglichen Basisnamen wandeln."""

    bereinigt = re.sub(r"[^\w .-]", "_", name, flags=re.UNICODE).strip()
    return bereinigt or "layer"


def _shapefile_pfade(ordner, layer_name):
    basis = os.path.join(ordner, dateiname_bereinigen(layer_name))
    return basis, basis + ".shp"


def _gpkg_layername(name):
    """Layername fuer GeoPackage (Leerzeichen sind unproblematisch)."""

    return re.sub(r"[^\w .-]", "_", name, flags=re.UNICODE) or "layer"


def _schreiboptionen(format_, ziel, index, layer_name):
    """SaveVectorOptions je Format und Position."""

    optionen = QgsVectorFileWriter.SaveVectorOptions()
    optionen.fileEncoding = "UTF-8"

    if format_ == "geopackage":
        optionen.driverName = "GPKG"
        optionen.layerName = _gpkg_layername(layer_name)
        if index == 0:
            optionen.actionOnExistingFile = (
                QgsVectorFileWriter.CreateOrOverwriteFile
            )
        else:
            optionen.actionOnExistingFile = (
                QgsVectorFileWriter.CreateOrOverwriteLayer
            )
    else:
        optionen.driverName = "ESRI Shapefile"

    return optionen


def _vektor_schreiben(layer, pfad, optionen):
    """Schreibt den Layer; robust gegen QGIS-API-Varianten.

    Rueckgabe (erfolg: bool, fehlermeldung: str oder None).
    """

    try:
        fehler, meldung, _, _ = QgsVectorFileWriter.writeAsVectorFormatV3(
            layer, pfad,
            QgsProject.instance().transformContext(),
            optionen
        )
    except TypeError:
        try:
            fehler, meldung, _, _ = (
                QgsVectorFileWriter.writeAsVectorFormatV3(
                    layer, pfad, optionen
                )
                )
        except TypeError:
            return False, (
                "QGIS-API nicht kompatibel "
                "(writeAsVectorFormatV3 nicht aufrufbar). "
                "Bitte QGIS-Version melden."
            )

    if fehler != QgsVectorFileWriter.NoError:
        return False, str(meldung or "unbekannter Schreibfehler")

    return True, None


def _shapefiles_loeschen(ordner, layer_name):
    """Alte Dateien eines Layers entfernen (fuer saubere Ueberschreibung).

    Rueckgabe: None bei Erfolg, sonst Fehlermeldung. Ein Löschfehler
    (z. B. Datei von QGIS gesperrt, weil der gespeicherte Layer im
    Projekt geladen ist) wird NICHT verschwiegen - sonst meldet OGR
    nur die irreführende Folgefehlermeldung "... is not a directory".
    """

    basis, _ = _shapefile_pfade(ordner, layer_name)
    for endung in SHP_ERWEITERUNGEN:
        pfad = basis + endung
        if os.path.exists(pfad):
            try:
                os.remove(pfad)
            except OSError as ausnahme:
                return (
                    "Bestehende Datei konnte nicht gelöscht werden: "
                    "{} ({}). Die Datei ist evtl. gesperrt, weil der "
                    "gespeicherte Layer noch im Projekt geladen ist - "
                    "Layer entfernen oder anderen Zielordner wählen.".format(
                        pfad, ausnahme
                    )
                )
    return None


def _blockierenden_layer_finden(ziel_pfad):
    """Projekt-Layer, dessen Quelldatei ziel_pfad ist, sonst None."""

    ziel_norm = os.path.normcase(os.path.abspath(ziel_pfad))
    for layer in QgsProject.instance().mapLayers().values():
        quelle = layer.source().split("|")[0]
        if (
            quelle
            and os.path.isfile(quelle)
            and os.path.normcase(os.path.abspath(quelle)) == ziel_norm
        ):
            return layer
    return None


def _shapefile_speichern(layer, ordner, hinweise=None, basis_name=None):
    """Layer als Shapefile schreiben; Rueckgabe (pfad, fehlermeldung).

    Blockiert ein bereits geladener Layer die Zieldatei (alte
    gespeicherte Version, unter Windows gesperrt), wird dieser Layer
    vor dem Löschen automatisch aus dem Projekt entfernt und in
    `hinweise` vermerkt. basis_name: bereits eindeutiger Dateibasisname
    (bei doppelten Layernamen im selben Lauf ..._2, ..._3).
    """

    basis, shp_pfad = _shapefile_pfade(ordner, basis_name or layer.name())

    blocker = _blockierenden_layer_finden(shp_pfad)
    if blocker is not None and blocker.id() != layer.id():
        blocker_name = blocker.name()
        QgsProject.instance().removeMapLayer(blocker.id())
        if hinweise is not None:
            hinweise.append(
                "Alter Layer '{}' wurde aus dem Projekt entfernt "
                "(Zieldatei {} war von ihm belegt).".format(
                    blocker_name, shp_pfad
                )
            )

    loesch_fehler = _shapefiles_loeschen(
        ordner, basis_name or layer.name()
    )
    if loesch_fehler:
        return None, loesch_fehler

    optionen = _schreiboptionen("shapefile", ordner, 0, layer.name())
    erfolg, meldung = _vektor_schreiben(layer, shp_pfad, optionen)

    if not erfolg:
        return None, meldung

    if not os.path.exists(shp_pfad):
        return None, (
            "Datei wurde nicht erzeugt: {}".format(shp_pfad)
        )

    return shp_pfad, None


def _gpkg_speichern(layer, gpkg_pfad, index, gpkg_layername=None):
    """Layer ins GeoPackage schreiben; Rueckgabe (fehlermeldung).

    gpkg_layername: bereits eindeutig gemachter Tabellenname (Sanitizing
    ist idempotent, daher direkt durchreichbar).
    """

    name = gpkg_layername or layer.name()
    optionen = _schreiboptionen("geopackage", gpkg_pfad, index, name)
    erfolg, meldung = _vektor_schreiben(layer, gpkg_pfad, optionen)
    if not erfolg:
        return meldung
    if not os.path.exists(gpkg_pfad):
        return "Datei wurde nicht erzeugt: {}".format(gpkg_pfad)
    return None


def _vrt_abhaengigkeiten(quelle):
    """Absolute SourceFilename-Eintraege einer VRT auslesen (Portabilitäts-Check).

    Layout-VRTs verweisen mit relativeToVRT="0" auf absolute Pfade
    (TIFF/Profil-VRT) - bricht beim Verschieben des Ordners.
    """

    try:
        with open(quelle, "r", encoding="utf-8", errors="replace") as f:
            xml = f.read()
    except OSError:
        return []
    return re.findall(
        r'<SourceFilename relativeToVRT="0">([^<]+)</SourceFilename>', xml
    )


def _raster_in_gpkg_speichern(layer, gpkg_pfad, index, hinweise=None):
    """Raster (z. B. Orthobild-VRT/-TIF) als Tiles in die GeoPackage schreiben.

    Via GDAL (format=GPKG, APPEND_SUBDATASET bei weiteren Rastern).
    Bei VRT-Quellen werden absolute SourceFilename-Abhaengigkeiten als
    Hinweis gemeldet. Rueckgabe (subdataset, fehlermeldung).
    """

    try:
        from osgeo import gdal
    except ImportError:
        return None, "GDAL (osgeo) nicht verfügbar - Raster-Export nicht möglich."

    quelle = layer.source().split("|")[0]
    if not os.path.isfile(quelle):
        return None, "Raster-Quelle ist keine Datei: {}".format(quelle)

    # VRT-Quellen vorab pruefen: fehlt eine Datei (z. B. verschobenes TIFF),
    # schreibt GDAL zwar "erfolgreich" ein leeres Raster, aber keine Kacheln
    # -> spaeter "kein Subdataset". Lieber sofort klar melden.
    if quelle.lower().endswith(".vrt"):
        fehlend = [
            d for d in _vrt_abhaengigkeiten(quelle)
            if not os.path.exists(d)
        ]
        if fehlend:
            return None, (
                "VRT '{}' verweist auf fehlende Datei(en): {}".format(
                    quelle, "; ".join(fehlend[:3])
                )
            )

    vorher = set()
    try:
        ds = gdal.Open(gpkg_pfad)
        if ds is not None:
            vorher = {sd[0] for sd in ds.GetSubDatasets()}
    except Exception:
        pass

    # Kachel-Tabelle eindeutig nach dem Ortho benennen (nicht nach der
    # Ziel-GPKG): dokumentierte GDAL-Creation-Option RASTER_TABLE + APPEND_SUBDATASET.
    basis = dateiname_bereinigen(layer.name())
    if not basis or basis == "layer":
        basis = dateiname_bereinigen(
            os.path.splitext(os.path.basename(quelle))[0]
        )

    creation_options = [
        "TILED=YES", "BLOCKSIZE=512", "RASTER_TABLE=" + basis
    ]
    if index > 0 or os.path.exists(gpkg_pfad):
        creation_options.append("APPEND_SUBDATASET=YES")

    # GPKG-Kacheln unterstuetzen nur north-up (nicht gedrehte) Raster.
    # Layout-VRTs sind aber rotiert (Anker-Fit mit Rotation) -> gdal.Warp
    # rechnet vor dem Schreiben in ein nord-up-Raster um (CRS/Aufloesung bleiben).
    try:
        src = gdal.Open(quelle)
        warp_kwargs = dict(format="GPKG", creationOptions=creation_options)
        if src is not None:
            warp_kwargs["width"] = src.RasterXSize
            warp_kwargs["height"] = src.RasterYSize
            if src.GetProjection():
                warp_kwargs["dstSRS"] = src.GetProjection()
        warped = gdal.Warp(gpkg_pfad, quelle, **warp_kwargs)
        if warped is None or warped.RasterCount == 0:
            return None, (
                "GDAL-Warp lieferte kein Raster (Ursache oft: gedrehtes VRT "
                "ohne north-up-Geotransform): {}".format(quelle)
            )
        warped = None
    except Exception as ausnahme:
        return None, "GDAL-Warp fehlgeschlagen: {}".format(ausnahme)

    # Direkt per Subdataset-URI pruefen (zuverlaessiger als GetSubDatasets,
    # das bei gecachtem GDAL-Handle die neue Tabelle nicht sieht):
    sub_direkt = "GPKG:{}:{}".format(gpkg_pfad, basis)
    pruef = gdal.Open(sub_direkt)
    if pruef is not None and pruef.RasterCount > 0:
        sub = sub_direkt
        pruef = None
    else:
        ds = gdal.Open(gpkg_pfad)
        if ds is None:
            return None, "Geschriebene GPKG nicht lesbar: {}".format(gpkg_pfad)
        subs = [sd[0] for sd in ds.GetSubDatasets()]
        tabellen = {s.rsplit(":", 1)[-1].lower(): s for s in subs}
        if basis.lower() in tabellen:
            sub = tabellen[basis.lower()]
        else:
            neue = [s for s in subs if s not in vorher]
            if not neue and subs:
                neue = subs[-1:]
            if not neue:
                return None, (
                    "Kein Raster-Subdataset '{}' in der GPKG gefunden. "
                    "Vorhandene Subdatasets: {}".format(
                        basis, ", ".join(subs) if subs else "(keine)"
                    )
                )
            sub = neue[-1]
        pruef = gdal.Open(sub)
        if pruef is None or pruef.RasterCount == 0:
            return None, "Raster-Subdataset '{}' hat keine Rasterbänder.".format(sub)

    if hinweise is not None and quelle.lower().endswith(".vrt"):
        deps = _vrt_abhaengigkeiten(quelle)
        if deps:
            hinweise.append(
                "{}: VRT verweist absolut auf {} Datei(en) (z. B. {}). "
                "Die GPKG-Kacheln sind davon unabhängig, aber die VRT "
                "selbst bricht, wenn der Ordner verschoben wird.".format(
                    layer.name(), len(deps), deps[0]
                )
            )

    return sub, None


def _quell_datei(layer):
    """Normierter absoluter Pfad der Quelldatei (None bei Memory-Layern)."""

    quelle = layer.source().split("|")[0]
    if os.path.isfile(quelle):
        return os.path.normcase(os.path.abspath(quelle))
    return None


def _stil_auf_ziel_uebertragen(quelle, ziel_layer):
    """Aktuellen Stil (inkl. Labeling) direkt im Speicher auf ziel_layer.

    Rueckgabe True bei Erfolg.
    """

    try:
        stil = QgsMapLayerStyle()
        stil.readFromLayer(quelle)
        stil.writeToLayer(ziel_layer)
        ziel_layer.setLabelsEnabled(quelle.labelsEnabled())
        ziel_layer.triggerRepaint()
        return True
    except Exception:
        return False


def _db_stile_bereinigen(ziel_layer):
    """Alle vorhandenen DB-Stile des Layers löschen.

    Sonst akkumulieren sich in layer_styles bei wiederholtem Speichern
    mehrere Einträge (ggf. mehrere useAsDefault) - QGIS lädt dann
    chaotische/falsche Stile („durcheinander“).
    """

    try:
        ret = ziel_layer.listStylesInDatabase()
    except Exception:
        return

    ids = []
    if isinstance(ret, (tuple, list)):
        for element in ret:
            if isinstance(element, list):
                ids.extend(i for i in element if isinstance(i, int))
    for sid in ids:
        try:
            ziel_layer.deleteStyleFromDatabase(str(sid))
        except Exception:
            pass


def _stil_in_gpkg_speichern(quelle, ziel_layer, gpkg_pfad, hinweise=None,
                            qml_name=None):
    """Stil (alle Kategorien inkl. Labeling) zur GeoPackage speichern.

    1. QML-Datei wird IMMER in den Unterordner 'styles' neben die
       .gpkg geschrieben (portabel, zum manuellen Nachladen).
    2. Stil wird IN die .gpkg eingebettet (layer_styles, useAsDefault)
       nach dem Rezept des QGIS-Kerns (native:package): importNamedStyle
       in den gespeicherten Layer, qgis/overwriteStyle=true, dann
       saveStyleToDatabaseV2 mit dem echten Tabellennamen - umgeht
       qgis/QGIS#42988.
    3. Auf den geladenen Ziel-Layer wird der Stil direkt angewendet
       (importNamedStyle/QgsMapLayerStyle, loadNamedStyle aus der
       QML-Datei mit True-Flag, vgl. qgis/QGIS#54515).

    Rueckgabe: None bei Erfolg (Stil-Probleme landen als Hinweis in
    `hinweise`, damit der Layer trotzdem ersetzt wird), sonst
    Fehlermeldung.
    """

    doc = QDomDocument()
    try:
        export_ret = quelle.exportNamedStyle(doc)
    except Exception as ausnahme:
        return "Stil konnte nicht exportiert werden: {}".format(ausnahme)

    if isinstance(export_ret, (tuple, list)):
        export_fehler = str(export_ret[0]) if export_ret else ""
    else:
        export_fehler = str(export_ret or "")
    if export_fehler:
        return "Stil konnte nicht exportiert werden: {}".format(
            export_fehler
        )

    qml = doc.toString()
    if not qml:
        return "Stil-Export lieferte ein leeres QML."

    _db_stile_bereinigen(ziel_layer)

    ordner = os.path.join(os.path.dirname(gpkg_pfad) or ".", "styles")
    qml_pfad = os.path.join(
        ordner, dateiname_bereinigen(qml_name or quelle.name()) + ".qml"
    )
    qml_fehler = None
    try:
        os.makedirs(ordner, exist_ok=True)
        with open(qml_pfad, "w", encoding="utf-8") as datei:
            datei.write(qml)
    except OSError as ausnahme:
        qml_fehler = str(ausnahme)

    # Rezept aus dem QGIS-Kern (native:package, qgsalgorithmpackage.cpp):
    # Stil per importNamedStyle in den gespeicherten Layer uebernehmen und
    # erst dann als Default in die DB schreiben - umgeht qgis/QGIS#42988
    # (falscher f_table_name bei mehreren Layern -> wirre Stile).
    try:
        doc2 = QDomDocument()
        doc2.setContent(qml)
        ziel_layer.importNamedStyle(doc2)
    except Exception:
        pass

    style_name = qml_name or quelle.name()
    db_fehler = None
    settings = QgsSettings()
    prev_overwrite = settings.value("qgis/overwriteStyle")
    try:
        settings.setValue("qgis/overwriteStyle", True)
        if hasattr(ziel_layer, "saveStyleToDatabaseV2"):
            try:
                ziel_layer.saveStyleToDatabaseV2(style_name, "", True, "")
            except TypeError:
                ziel_layer.saveStyleToDatabase(style_name, qml, True, "")
        else:
            db_ret = ziel_layer.saveStyleToDatabase(
                style_name, qml, True, ""
            )
            if isinstance(db_ret, str):
                db_fehler = db_ret
            elif isinstance(db_ret, (tuple, list)) and len(db_ret) > 1:
                db_fehler = str(db_ret[1] or "")
    except Exception as ausnahme:
        db_fehler = str(ausnahme)
    finally:
        settings.setValue("qgis/overwriteStyle", prev_overwrite)

    angewendet = _stil_auf_ziel_uebertragen(quelle, ziel_layer)
    if not angewendet and qml_fehler is None:
        angewendet = _stil_laden(ziel_layer, qml_pfad, quelle)

    if angewendet:
        try:
            ziel_layer.saveDefaultStyle()
        except Exception:
            pass

    if hinweise is not None:
        if db_fehler:
            hinweise.append(
                "{}: Stil nicht in die GeoPackage geschrieben ({}); "
                "QML liegt in {}.".format(quelle.name(), db_fehler, qml_pfad)
            )
        if qml_fehler:
            hinweise.append(
                "{}: QML-Datei konnte nicht geschrieben werden: {}".format(
                    quelle.name(), qml_fehler
                )
            )
        if not angewendet:
            hinweise.append(
                "{}: Stil konnte nicht auf den geladenen Layer angewendet "
                "werden - bitte Stil manuell aus {} laden.".format(
                    quelle.name(), qml_pfad
                )
            )

    if db_fehler and qml_fehler:
        return (
            "Stil konnte weder in die GeoPackage geschrieben werden "
            "({}) noch als QML-Datei gesichert werden: {}".format(
                db_fehler, qml_fehler
            )
        )

    return None


def _stil_speichern(layer, qml_pfad):
    """QML-Stildatei schreiben (inkl. Labeling)."""

    try:
        ergebnis = layer.saveNamedStyle(qml_pfad)
    except Exception as ausnahme:
        return "Stil konnte nicht gespeichert werden: {}".format(
            ausnahme
        )

    erfolg = False
    if isinstance(ergebnis, (tuple, list)):
        erfolg = bool(ergebnis[-1]) if len(ergebnis) > 1 else False
    else:
        erfolg = bool(ergebnis)

    if not erfolg:
        detail = ergebnis if isinstance(ergebnis, str) else str(ergebnis)
        return "Stil konnte nicht gespeichert werden: {}".format(
            detail
        )

    if not os.path.exists(qml_pfad):
        return "QML-Stildatei fehlt: {}".format(qml_pfad)

    return None


def _gespeicherten_laden(shp_pfad, gpkg_pfad, gpkg_layername, name):
    """Gespeicherten Layer laden; Rueckgabe (layer, fehlermeldung)."""

    if shp_pfad is not None:
        ziel = QgsVectorLayer(shp_pfad, name, "ogr")
    else:
        uri = "{}|layername={}".format(gpkg_pfad, gpkg_layername)
        ziel = QgsVectorLayer(uri, name, "ogr")

    if not ziel.isValid():
        detail = shp_pfad or "{} (Layer: {})".format(
            gpkg_pfad, gpkg_layername
        )
        return None, "Gespeicherter Layer ist ungültig: {}".format(detail)

    return ziel, None


def _stil_laden(ziel, qml_pfad, quelle):
    """QML-Stil auf den geladenen Layer anwenden; Rueckgabe True bei Erfolg.

    Wichtig (vgl. qgis/QGIS#54515): Bei Datenbank-Layern (GeoPackage!)
    laedt loadNamedStyle(pfad) ohne zusaetzliches True-Flag NICHT die
    QML-Datei, sondern einen vorhandenen Default-Stil aus der
    Stildatenbank. Das True-Flag erzwingt das Laden aus der Datei.
    Der Rückgabewert wird geprüft - loadNamedStyle kann auch ohne
    Exception false liefern.
    """

    if qml_pfad is None:
        return False
    if not os.path.exists(qml_pfad):
        return False

    ok = False
    try:
        ret = ziel.loadNamedStyle(qml_pfad, True)
        if isinstance(ret, (tuple, list)):
            ok = bool(ret[-1]) if ret else False
        else:
            ok = bool(ret)
    except TypeError:
        try:
            ret = ziel.loadNamedStyle(qml_pfad)
            if isinstance(ret, (tuple, list)):
                ok = bool(ret[-1]) if ret else False
            else:
                ok = bool(ret)
        except Exception:
            ok = False
    except Exception:
        ok = False

    if not ok:
        return False

    try:
        ziel.setLabelsEnabled(quelle.labelsEnabled())
    except Exception:
        pass

    try:
        ziel.triggerRepaint()
    except Exception:
        pass

    return True


def _im_layerstack_ersetzen(knoten, ziel):
    """Temporaeren Layer im Layerstack durch den gespeicherten ersetzen.

    Der neue Layer erhaelt Position und Gruppe des alten Layers.
    """

    parent = knoten.parent()
    if parent is None:
        QgsProject.instance().addMapLayer(ziel)
        return

    alte_id = knoten.layerId()

    position = 0
    kinder = parent.children()
    for index, kind in enumerate(kinder):
        if kind is knoten:
            position = index
            break
    else:
        position = len(kinder)

    QgsProject.instance().addMapLayer(ziel, False)
    parent.insertChildNode(position, QgsLayerTreeLayer(ziel))

    QgsProject.instance().removeMapLayer(alte_id)


def _konflikte_finden(auswahl, ziel, format_):
    """Layer, deren Zieldatei im Zielordner bereits existiert.

    Rueckgabe: Liste von (layer_name, ziel_pfad, blocker_name oder None).
    Nur Shapefile-Modus (GeoPackage überschreibt Layer in der Datei
    kontrolliert via CreateOrOverwriteLayer).
    """

    konflikte = []
    if format_ != "shapefile":
        return konflikte

    for _knoten, layer, _ist_temp, ist_raster in auswahl:
        if ist_raster:
            continue
        _basis, shp_pfad = _shapefile_pfade(ziel, layer.name())
        if not os.path.exists(shp_pfad):
            continue
        blocker = _blockierenden_layer_finden(shp_pfad)
        if blocker is not None and blocker.id() != layer.id():
            konflikte.append((layer.name(), shp_pfad, blocker.name()))
        else:
            konflikte.append((layer.name(), shp_pfad, None))

    return konflikte


def _ueberschreiben_erlaubt(konflikte):
    """Fragt vor dem Überschreiben bestehender Zieldateien nach (Ja/Nein)."""

    if not konflikte:
        return True

    namen = "\n - ".join(
        "{} (belegt von Layer '{}')".format(n, b) if b else n
        for n, _pfad, b in konflikte
    )
    antwort = QMessageBox.question(
        None,
        "MultiLayerSaver",
        "Folgende Zieldateien existieren bereits im Zielordner:\n"
        " - {}\n\n"
        "Überschreiben? (Bereits geladene alte Layer werden dabei "
        "aus dem Projekt ersetzt.)".format(namen),
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.No
    )
    return antwort == QMessageBox.Yes


def _raster_in_gpkg_einbetten(layer, gpkg_pfad, gpkg_index, hinweise=None):
    """Raster als Tiles in die GPKG schreiben.

    Der Original-Layer im Projekt wird NICHT umgebogen: QGIS speichert
    GPKG-Raster-Subdatasets teils in der Vektor-URI-Form
    ("pfad"|layername=tabelle), was beim Neuladen zu „Datenquelle
    reparieren“ führt. Rueckgabe (subdataset, fehlermeldung, index+1).
    """

    sub, meldung = _raster_in_gpkg_speichern(
        layer, gpkg_pfad, gpkg_index, hinweise
    )
    if meldung:
        return None, meldung, gpkg_index
    return sub, None, gpkg_index + 1


def _layer_speichern(knoten, layer, ziel, format_, gpkg_index, ziel_norm,
                     hinweise, gpkg_namen, shp_namen):
    """Einzelnen Layer speichern und im Layerstack ersetzen.

    Rueckgabe (fehlermeldung oder None, neuer gpkg_index).
    gpkg_namen / shp_namen: Sets der bereits vergebenen GPKG-Tabellen-
    bzw. Shapefile-Dateinamen (doppelte Layernamen würden sich sonst
    gegenseitig überschreiben bzw. im selben Lauf aus dem Projekt werfen).
    """

    name = layer.name()
    quell_datei = _quell_datei(layer)

    shp_pfad = None
    gpkg_layername = None
    meldung = None

    if format_ == "shapefile":
        basis = dateiname_bereinigen(name)
        shp_basis = basis
        zaehler = 2
        while shp_basis in shp_namen:
            shp_basis = "{}_{}".format(basis, zaehler)
            zaehler += 1
        if shp_basis != basis:
            hinweise.append(
                "{}: Zieldatei '{}.shp' war in diesem Lauf bereits "
                "vergeben - gespeichert als '{}.shp'.".format(
                    name, basis, shp_basis
                )
            )
        shp_namen.add(shp_basis)
        _basis, shp_pfad = _shapefile_pfade(ziel, shp_basis)
        if quell_datei == os.path.normcase(os.path.abspath(shp_pfad)):
            return (
                "Quell- und Zieldatei sind identisch ({}) - "
                "Layer wird nicht auf sich selbst gespeichert.".format(
                    shp_pfad
                ),
                gpkg_index,
            )
        shp_pfad, meldung = _shapefile_speichern(
            layer, ziel, hinweise, shp_basis
        )
    else:
        if quell_datei == ziel_norm:
            return (
                "Layer stammt bereits aus dieser GeoPackage "
                "({}) - Speichern auf sich selbst nicht sinnvoll.".format(
                    ziel
                ),
                gpkg_index,
            )
        basis = _gpkg_layername(name)
        gpkg_layername = basis
        zaehler = 2
        while gpkg_layername in gpkg_namen:
            gpkg_layername = "{}_{}".format(basis, zaehler)
            zaehler += 1
        if gpkg_layername != basis:
            hinweise.append(
                "{}: GPKG-Tabelle '{}' war bereits vergeben - "
                "gespeichert als '{}'.".format(name, basis, gpkg_layername)
            )
        gpkg_namen.add(gpkg_layername)
        meldung = _gpkg_speichern(layer, ziel, gpkg_index, gpkg_layername)
        gpkg_index += 1

    if meldung:
        return meldung, gpkg_index

    ziel_layer, meldung = _gespeicherten_laden(
        shp_pfad, ziel, gpkg_layername, name
    )
    if meldung:
        return meldung, gpkg_index

    if format_ == "shapefile":
        qml_pfad = os.path.splitext(shp_pfad)[0] + ".qml"
        qml_meldung = _stil_speichern(layer, qml_pfad)
        if qml_meldung:
            return qml_meldung, gpkg_index
        _stil_laden(ziel_layer, qml_pfad, layer)
    else:
        db_meldung = _stil_in_gpkg_speichern(
            layer, ziel_layer, ziel, hinweise, gpkg_layername
        )
        if db_meldung:
            return db_meldung, gpkg_index

    _im_layerstack_ersetzen(knoten, ziel_layer)
    return None, gpkg_index


def speichern(auswahl, ziel, format_):
    """Haupteinstieg: Auswahl speichern und Layerstack aktualisieren.

    auswahl: Liste von (knoten, layer, ist_temporaer, ist_raster) - alle
    Layer des Projekts (Vektor + Raster). Raster nur im GPKG-Modus.
    Rueckgabe (erfolgte: list[str], fehler: list[str], hinweise: list[str]).
    """

    erfolgte = []
    fehler = []
    hinweise = []

    gpkg_index = 0
    ziel_norm = os.path.normcase(os.path.abspath(ziel))
    gpkg_namen = set()
    shp_namen = set()

    konflikte = _konflikte_finden(auswahl, ziel, format_)
    ueberschreiben = _ueberschreiben_erlaubt(konflikte)
    konflikt_namen = {n for n, _pfad, _b in konflikte}

    for knoten, layer, _ist_temp, ist_raster in auswahl:

        name = layer.name()

        if ist_raster:
            if format_ != "geopackage":
                hinweise.append(
                    "{}: Raster werden nur im GeoPackage-Modus "
                    "gespeichert - übersprungen.".format(name)
                )
                continue
            try:
                sub, meldung, gpkg_index = _raster_in_gpkg_einbetten(
                    layer, ziel, gpkg_index, hinweise
                )
            except Exception as ausnahme:
                fehler.append(
                    "{}: Unerwarteter Fehler: {}".format(name, ausnahme)
                )
                continue
            if meldung:
                fehler.append("{}: {}".format(name, meldung))
                continue
            erfolgte.append(name)
            hinweise.append(
                "{}: als Kacheln in die GeoPackage eingebettet ({}); "
                "Original-Layer bleibt im Projekt.".format(name, sub)
            )
            continue

        if name in konflikt_namen and not ueberschreiben:
            hinweise.append(
                "{}: nicht gespeichert - Zieldatei existiert bereits "
                "und Überschreiben wurde abgelehnt.".format(name)
            )
            continue

        try:
            meldung, gpkg_index = _layer_speichern(
                knoten, layer, ziel, format_, gpkg_index, ziel_norm,
                hinweise, gpkg_namen, shp_namen
            )
        except Exception as ausnahme:
            fehler.append(
                "{}: Unerwarteter Fehler: {}".format(name, ausnahme)
            )
            continue

        if meldung:
            fehler.append("{}: {}".format(name, meldung))
            continue

        erfolgte.append(name)

    return erfolgte, fehler, hinweise
