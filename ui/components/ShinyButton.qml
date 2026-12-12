import QtQuick
import QtQuick.Controls
import ".."
Button {
    id: control
    property string glyph: ""
    property bool primary: false
    property bool quiet: false
    property bool selected: false
    property string hint: ""
    ToolTip.visible: visible && hint.length>0 && hovered
    ToolTip.delay: 420
    ToolTip.timeout: 2400
    ToolTip.text: hint
    implicitHeight: 38
    implicitWidth: Math.max(42, contentItem.implicitWidth + (glyph ? 20 : 28))
    hoverEnabled: true
    font.pixelSize: 13
    font.weight: Font.DemiBold
    focusPolicy: Qt.StrongFocus
    Accessible.name: text
    contentItem: Text {
        leftPadding: control.glyph ? (control.text ? 24 : 18) : 0
        Image { visible: !!control.glyph; source: control.glyph ? "../../assets/icons/"+control.glyph+".svg" : ""; width: 17; height: 17; anchors.verticalCenter: parent.verticalCenter; opacity: control.enabled ? 1 : 0.55 }
        text: control.text
        textFormat: Text.PlainText
        font: control.font
        color: control.enabled ? Theme.text : "#98a5c3"
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    background: Rectangle {
        radius: 10
        color: !control.enabled ? (control.primary ? "#392f68" : "#172039") : control.down ? "#3c3475" : control.selected ? "#39366e" : control.primary ? (control.hovered ? "#8c6ff7" : "#6952d6") : control.hovered ? "#263656" : control.quiet ? "transparent" : "#1b2945"
        border.color: control.activeFocus ? Theme.cyan : control.selected || control.primary ? "#b1a1ff" : control.hovered ? Theme.blue : Theme.border
        border.width: 1
        Behavior on color { ColorAnimation { duration: 110 } }
    }
}
