import QtQuick
import QtQuick.Controls
import ".."
ComboBox {
    id: control
    implicitHeight: 36
    padding: 0
    font.pixelSize: 12
    palette.text: Theme.text
    palette.buttonText: Theme.text
    palette.highlight: "#51449a"
    palette.highlightedText: "white"
    palette.window: Theme.panel
    background: Rectangle { color: control.hovered ? "#243452" : "#16223b"; radius: 7; border.color: control.activeFocus ? Theme.cyan : Theme.border }
    contentItem: Text { leftPadding: 10; rightPadding: 24; text: control.displayText; color: Theme.text; font: control.font; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
    delegate: ItemDelegate { width: control.width; text: control.textRole ? modelData[control.textRole] : modelData; font: control.font; highlighted: control.highlightedIndex === index; palette.text: Theme.text }
}
