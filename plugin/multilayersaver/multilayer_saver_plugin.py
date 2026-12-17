"""MultiLayerSaver - Plugin-Einstiegspunkt.

Menueeintrag unter Erweiterungen -> MultiLayerSaver ->
"Layer speichern".

Ablauf: Alle Vektorlayer des Projekts anzeigen (temporäre Memory-Layer
UND dateibasierte Layer) -> Auswahl per Checkbox -> Format waehlen
(Shapefiles + QML Standard, GeoPackage mit Stilen in der Datei
optional) -> speichern und im Layerstack ersetzen.
"""

import os

from qgis.PyQt.QtWidgets import QAction, QMessageBox
from qgis.PyQt.QtGui import QIcon

from .auswahl_dialog import LayerAuswahlDialog
from .speicher_logik import alle_vektorlayer_sammeln, speichern


class MultiLayerSaverPlugin:

    def __init__(self, iface):
        self.iface = iface
        self.aktion = None

    def initGui(self):
        icon_pfad = os.path.join(
            os.path.dirname(__file__), "icon.svg"
        )
        self.aktion = QAction(
            QIcon(icon_pfad),
            "Layer speichern",
            self.iface.mainWindow()
        )
        self.aktion.setToolTip(
            "Alle Vektorlayer speichern - temporär und dateibasiert "
            "(inkl. Styling und Beschriftung)"
        )
        self.aktion.triggered.connect(self.starten)

        self.iface.addPluginToMenu("MultiLayerSaver", self.aktion)
        self.iface.addToolBarIcon(self.aktion)

    def unload(self):
        if self.aktion:
            self.iface.removePluginMenu("MultiLayerSaver", self.aktion)
            self.iface.removeToolBarIcon(self.aktion)
            self.aktion = None

    def starten(self):

        try:
            vektor_tripel = alle_vektorlayer_sammeln()

            auswahl, ziel, format_ = LayerAuswahlDialog.abfragen(
                vektor_tripel
            )

            erfolgte, fehler, hinweise = speichern(auswahl, ziel, format_)

        except Exception as abbruch:
            text = str(abbruch)
            if text not in ("Abbruch", "Keine Vektorlayer vorhanden."):
                QMessageBox.critical(
                    None,
                    "MultiLayerSaver",
                    text
                )
            return

        self._ergebnis_zeigen(erfolgte, fehler, hinweise, ziel, format_)

    def _ergebnis_zeigen(self, erfolgte, fehler, hinweise, ziel, format_):

        if not erfolgte and not fehler:
            return

        if format_ == "shapefile":
            ziel_text = "Zielordner:\n{}".format(ziel)
        else:
            ziel_text = "GeoPackage:\n{}".format(ziel)

        meldung = ""

        if erfolgte:
            meldung += (
                "{} Layer gespeichert und im Layerstack ersetzt "
                "(Styling und Beschriftung übernommen):\n"
                " - {}\n\n".format(
                    len(erfolgte), "\n - ".join(erfolgte)
                )
            )

        if fehler:
            meldung += (
                "Fehler bei {} Layer(n):\n - {}\n\n".format(
                    len(fehler), "\n - ".join(fehler)
                )
            )

        if hinweise:
            meldung += (
                "Hinweise:\n - {}\n\n".format("\n - ".join(hinweise))
            )

        meldung += ziel_text

        if fehler and not erfolgte:
            box = QMessageBox.critical
        elif fehler:
            box = QMessageBox.warning
        else:
            box = QMessageBox.information

        box(None, "MultiLayerSaver", meldung)
