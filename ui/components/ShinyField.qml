import QtQuick
import QtQuick.Controls
import ".."
TextField {
    id: field
    implicitHeight: 36
    color: Theme.text
    placeholderTextColor: Theme.muted
    selectionColor: "#6653b5"
    selectedTextColor: "white"
    font.pixelSize: 13
    padding: 10
    background: Rectangle { color: "#0c152b"; radius: 7; border.color: field.activeFocus ? Theme.cyan : Theme.border }
}
