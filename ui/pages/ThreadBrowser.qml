import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../components"

RowLayout {
    id: browser
    signal chosen(string job)
    property string selected: ""
    readonly property var groups: visible ? bridge.threads : []
    readonly property var current: groups.find(g => g.id===selected) || groups[0]
    onVisibleChanged: if (visible) selected=bridge.view.chatId || ""
    spacing: 20
    Text {
        visible: browser.groups.length===0
        Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; color: Theme.muted
        text: "Tus conversaciones aparecerán aquí al crear el primer encargo."
    }
    ListView {
        visible: browser.groups.length>0
        Layout.preferredWidth: 315; Layout.fillHeight: true
        clip: true; spacing: 8; model: browser.groups
        ScrollBar.vertical: ScrollBar {}
        delegate: ItemDelegate {
            required property var modelData
            width: ListView.view.width-10; height: 90; padding: 13
            Accessible.name: modelData.title
            onClicked: browser.selected=modelData.id
            background: Panel {
                color: browser.current?.id===modelData.id ? "#322759" : parent.hovered ? "#26365a" : "#14203b"
                border.color: parent.activeFocus || browser.current?.id===modelData.id ? Theme.purple : Theme.border
            }
            contentItem: ColumnLayout {
                Text {
                    text: modelData.title; textFormat: Text.PlainText; font.bold: true; color: Theme.text
                    Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight
                }
                Text {
                    text: modelData.turns.length + (modelData.turns.length===1 ? " solicitud" : " solicitudes") +
                          "   ·   " + new Date(modelData.turns[0].created).toLocaleDateString(Qt.locale(), "dd MMM yyyy")
                    color: Theme.muted; font.pixelSize: 12
                }
            }
        }
    }
    ListView {
        id: turns; visible: browser.groups.length>0; Layout.fillWidth: true; Layout.fillHeight: true
        model: browser.current ? browser.current.turns : []; clip: true; spacing: 12
        onModelChanged: positionViewAtBeginning()
        ScrollBar.vertical: ScrollBar {}
        delegate: Panel {
            required property var modelData
            width: turns.width-10; height: body.implicitHeight+28
            color: "#101931"; border.color: bridge.view.id===modelData.id ? Theme.cyan : Theme.border
            ColumnLayout {
                id: body; anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 14; spacing: 9
                RowLayout {
                    Text {
                        text: modelData.branchLabel
                        color: Theme.cyan; Layout.fillWidth: true; font.pixelSize: 12
                    }
                    Badge { text: bridge.statusLabel(modelData.status); tint: modelData.status==="reviewed_no_blockers" ? Theme.green : Theme.amber }
                }
                Text { text: modelData.title; textFormat: Text.PlainText; wrapMode: Text.Wrap; Layout.fillWidth: true; color: Theme.text; font.pixelSize: 16 }
                Text { text: new Date(modelData.created).toLocaleString(Qt.locale()); color: Theme.muted; font.pixelSize: 11 }
                Text { visible: !!modelData.error; text: bridge.friendlyError(modelData.error || ""); textFormat: Text.PlainText; color: Theme.red; wrapMode: Text.Wrap; Layout.fillWidth: true }
                RowLayout {
                    ShinyButton {
                        text: bridge.view.id===modelData.id ? "Volver al turno seleccionado" : "Abrir este turno"
                        primary: true
                        onClicked: { bridge.selectJob(modelData.id); browser.chosen(modelData.id) }
                    }
                    ShinyButton { visible: !!modelData.hasFinal; text: "Leer resultado"; onClicked: bridge.showHistoryResult(modelData.id) }
                }
            }
        }
    }
}
