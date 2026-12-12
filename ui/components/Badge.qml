import QtQuick
import ".."
Rectangle {
    id: badge
    property string text: ""
    property color tint: Theme.cyan
    implicitWidth: label.implicitWidth + 20
    implicitHeight: 26
    radius: 13
    color: Qt.rgba(tint.r, tint.g, tint.b, 0.10)
    border.color: Qt.rgba(tint.r, tint.g, tint.b, 0.45)
    Text { id: label; anchors.centerIn: parent; text: badge.text; color: badge.tint; font.pixelSize: 11; font.weight: Font.DemiBold }
}
