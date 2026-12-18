"""MultiLayerSaver - Dialog zur Auswahl der zu speichernden Layer.

Zeigt alle Vektorlayer des Projekts (temporäre Memory-Layer UND
dateibasierte Layer) mit Checkboxen, laesst Zielordner und Format
waehlen und gibt die Auswahl zurueck.
"""

import os

from qgis.core import QgsMapLayerType, QgsProject, QgsSettings
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout
)


class LayerAuswahlDialog:
    """Statischer Dialog: Layer-Auswahl, Zielordner, Format."""

    FORMAT_SHAPEFILE = "shapefile"
    FORMAT_GEOPACKAGE = "geopackage"

    SETTINGS_ORDNER = "MultiLayerSaver/zielOrdner"
    SETTINGS_GPKG = "MultiLayerSaver/gpkgDatei"

    @staticmethod
    def _ortho_verzeichnis():
        """Verzeichnis des ersten dateibasierten Rasterlayers (Orthobild)."""

        for layer in QgsProject.instance().mapLayers().values():
            if layer.type() != QgsMapLayerType.RasterLayer:
                continue
            quelle = layer.source().split("|")[0]
            if os.path.isfile(quelle):
                return os.path.dirname(quelle)
        return None

    @staticmethod
    def _ordner_vorschlag():
        """Orthobild-Verzeichnis, sonst gemerkter Ordner, sonst Home."""

        ortho = LayerAuswahlDialog._ortho_verzeichnis()
        if ortho:
            return ortho
        return QgsSettings().value(
            LayerAuswahlDialog.SETTINGS_ORDNER, os.path.expanduser("~")
        )

    @staticmethod
    def _gpkg_vorschlag():
        """Gemerkte GeoPackage-Datei, sonst layers.gpkg im Ortho-Verz."""

        gemerkt = QgsSettings().value(
            LayerAuswahlDialog.SETTINGS_GPKG, ""
        )
        if gemerkt:
            return gemerkt
        ortho = LayerAuswahlDialog._ortho_verzeichnis()
        if ortho:
            return os.path.join(ortho, "layers.gpkg")
        return os.path.join(os.path.expanduser("~"), "layers.gpkg")

    @staticmethod
    def _einstellungen_speichern(ziel, format_):
        einstellungen = QgsSettings()
        if format_ == LayerAuswahlDialog.FORMAT_SHAPEFILE:
            einstellungen.setValue(
                LayerAuswahlDialog.SETTINGS_ORDNER, ziel
            )
        else:
            einstellungen.setValue(LayerAuswahlDialog.SETTINGS_GPKG, ziel)

    @staticmethod
    def _layer_info(layer, ist_temporaer, ist_raster):
        """Kurzinfo je Layer: Typ + Featurezahl/Quelldatei."""

        if ist_raster:
            quelle = layer.source().split("|")[0]
            basis = os.path.basename(quelle) if quelle else ""
            return "Raster · " + basis
        zahl = "{} Features".format(layer.featureCount())
        if ist_temporaer:
            return zahl + " · temporär"
        quelle = layer.source().split("|")[0]
        if os.path.isfile(quelle):
            return zahl + " · " + os.path.basename(quelle)
        return zahl + " · " + layer.providerType()

    @staticmethod
    def abfragen(layer_tripel):
        """Liefert (auswahl, ziel, format) oder wirft Exception bei Abbruch.

        layer_tripel: Liste von (layer_tree_node, layer, ist_temporaer,
        ist_raster) fuer ALLE Layer (Vektor + Raster) im Projekt.
        """

        dialog = QDialog(None)
        dialog.setWindowTitle("MultiLayerSaver - Layer speichern")

        layout = QVBoxLayout(dialog)

        if not layer_tripel:
            layout.addWidget(QLabel(
                "Keine Layer im Projekt gefunden."
            ))
            button = QDialogButtonBox(
                QDialogButtonBox.Close,
                parent=dialog
            )
            button.accepted.connect(dialog.accept)
            button.rejected.connect(dialog.reject)
            layout.addWidget(button)
            dialog.exec_()
            raise Exception("Keine Layer vorhanden.")

        layer_box = QGroupBox(
            "Layer im Projekt (Vektor + Raster, temporär und dateibasiert):"
        )
        layer_layout = QGridLayout(layer_box)

        checkboxen = []
        for zeile, (knoten, layer, ist_temp, ist_raster) in enumerate(layer_tripel):
            box = QCheckBox(layer.name())
            box.setChecked(True)
            layer_layout.addWidget(box, zeile, 0)
            info = QLabel(LayerAuswahlDialog._layer_info(layer, ist_temp, ist_raster))
            layer_layout.addWidget(info, zeile, 1)
            checkboxen.append((box, knoten, layer, ist_temp, ist_raster))

        auswahl_layout = QHBoxLayout()
        alle_button = QPushButton("Alle auswählen")
        keine_button = QPushButton("Keine auswählen")
        alle_button.clicked.connect(
            lambda: [b.setChecked(True) for b, *_ in checkboxen]
        )
        keine_button.clicked.connect(
            lambda: [b.setChecked(False) for b, *_ in checkboxen]
        )
        auswahl_layout.addWidget(alle_button)
        auswahl_layout.addWidget(keine_button)
        auswahl_layout.addStretch(1)
        layer_layout.addLayout(auswahl_layout, len(checkboxen), 0, 1, 2)

        layout.addWidget(layer_box)

        ziel_box = QGroupBox("Ziel:")
        ziel_layout = QGridLayout(ziel_box)

        ziel_layout.addWidget(QLabel("Ordner (Shapefiles):"), 0, 0)
        ordner_feld = QLineEdit(LayerAuswahlDialog._ordner_vorschlag())
        ziel_layout.addWidget(ordner_feld, 0, 1)
        ordner_button = QPushButton("...")
        ordner_button.clicked.connect(
            lambda: LayerAuswahlDialog._ordner_waehlen(ordner_feld)
        )
        ziel_layout.addWidget(ordner_button, 0, 2)

        ziel_layout.addWidget(QLabel("GeoPackage-Datei:"), 1, 0)
        gpkg_feld = QLineEdit(LayerAuswahlDialog._gpkg_vorschlag())
        ziel_layout.addWidget(gpkg_feld, 1, 1)
        gpkg_button = QPushButton("...")
        gpkg_button.clicked.connect(
            lambda: LayerAuswahlDialog._datei_waehlen(gpkg_feld)
        )
        ziel_layout.addWidget(gpkg_button, 1, 2)

        layout.addWidget(ziel_box)

        format_box = QGroupBox("Format:")
        format_layout = QVBoxLayout(format_box)

        shape_radio = QRadioButton(
            "Shapefiles + QML-Stildateien (Standard; .shp pro Layer, "
            "Styling und Beschriftung liegen als .qml daneben)"
        )
        shape_radio.setChecked(True)
        format_layout.addWidget(shape_radio)

        gpkg_radio = QRadioButton(
            "GeoPackage (alle Layer in einer Datei: Vektor inkl. Stile/"
            "Labeling IN der .gpkg, Raster/Orthobilder als Kacheln)"
        )
        format_layout.addWidget(gpkg_radio)

        layout.addWidget(format_box)

        button = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel,
            parent=dialog
        )
        button.accepted.connect(dialog.accept)
        button.rejected.connect(dialog.reject)
        layout.addWidget(button)

        dialog.resize(560, 520)

        if dialog.exec_() != QDialog.Accepted:
            raise Exception("Abbruch")

        auswahl = [
            (knoten, layer, ist_temp, ist_raster)
            for box, knoten, layer, ist_temp, ist_raster in checkboxen
            if box.isChecked()
        ]
        if not auswahl:
            raise Exception("Kein Layer ausgewählt.")

        if shape_radio.isChecked():
            format_ = LayerAuswahlDialog.FORMAT_SHAPEFILE
            ziel = ordner_feld.text().strip()
            if not ziel:
                raise Exception("Kein Zielordner gewählt.")
            if not os.path.isdir(ziel):
                raise Exception(
                    "Zielordner existiert nicht:\n{}".format(ziel)
                )
        else:
            format_ = LayerAuswahlDialog.FORMAT_GEOPACKAGE
            ziel = gpkg_feld.text().strip()
            if not ziel:
                raise Exception("Keine GeoPackage-Datei gewählt.")
            if not ziel.lower().endswith(".gpkg"):
                ziel += ".gpkg"

        LayerAuswahlDialog._einstellungen_speichern(ziel, format_)

        return auswahl, ziel, format_

    @staticmethod
    def _ordner_waehlen(feld):
        ordner = QFileDialog.getExistingDirectory(
            None,
            "Zielordner für Shapefiles wählen",
            feld.text().strip() or ""
        )
        if ordner:
            feld.setText(ordner)

    @staticmethod
    def _datei_waehlen(feld):
        pfad, _ = QFileDialog.getSaveFileName(
            None,
            "GeoPackage-Datei wählen",
            feld.text().strip() or "",
            "GeoPackage (*.gpkg)"
        )
        if pfad:
            feld.setText(pfad)
