import QtQuick
import QtQuick.Controls
import ".."
CheckBox {
    id: control
    hoverEnabled: true
    implicitHeight: 30
    spacing: 7
    indicator: Rectangle {
        x: control.leftPadding; y: (control.height-height)/2; width: 17; height: 17; radius: 4
        color: control.checked ? "#5c4cba" : "#101b31"
        border.color: control.activeFocus || control.hovered ? Theme.cyan : control.checked ? Theme.purple : Theme.border
        Text { anchors.centerIn: parent; text: control.checked ? "✓" : ""; color: Theme.text; font.pixelSize: 12 }
    }
    contentItem: Text { text: control.text; font: control.font; color: control.enabled ? Theme.muted : "#64718e"; leftPadding: control.indicator.width+control.spacing; verticalAlignment: Text.AlignVCenter }
}
