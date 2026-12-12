import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."

ColumnLayout {
    id: summary
    property bool compact
    property bool shortMode
    property bool motionEnabled
    readonly property string stateName: bridge.view.departmentStates.core || "idle"
    signal inspect()
    spacing: 9
    Panel {
        Layout.fillWidth: true
        implicitHeight: summary.compact ? 50 : summary.shortMode ? 72 : 125
        border.color: "#574899"
        gradient: Gradient {
            GradientStop { position: 0; color: "#242345" }
            GradientStop { position: 1; color: "#0e162f" }
        }
        ColumnLayout {
            anchors.fill: parent; anchors.margins: summary.compact ? 2 : 9; spacing: 7
            RowLayout {
                spacing: 8
                Rectangle {
                    implicitWidth: summary.compact ? 43 : 52; implicitHeight: implicitWidth
                    radius: width/2; color: "#0d1430"; border.color: Theme.purple
                    PixelRobot {
                        anchors.centerIn: parent; width: parent.width*0.82; height: width
                        activityState: summary.stateName; motionEnabled: summary.motionEnabled
                    }
                }
                ColumnLayout {
                    visible: !summary.compact; Layout.fillWidth: true; spacing: 1
                    Text { text: "Shiny Core"; color: Theme.text; font.bold: true; font.pixelSize: 15 }
                    Text { text: "Director de la sede"; color: Theme.muted; font.pixelSize: 11 }
                    Text { text: "●  "+bridge.stateLabel(summary.stateName); color: Theme.stateColor(summary.stateName); font.pixelSize: 11; Layout.fillWidth: true; elide: Text.ElideRight }
                }
            }
            Text {
                visible: !summary.shortMode && !summary.compact
                text: bridge.view.id ? bridge.view.activityMessage || "" : "Planifica, coordina a los especialistas y reúne sus entregas."
                textFormat: Text.PlainText; color: "#d5ddfa"; font.pixelSize: 12
                wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight; Layout.fillWidth: true
            }
        }
        MouseArea {
            anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onClicked: summary.inspect()
            ToolTip.visible: containsMouse; ToolTip.text: "Ver ficha de Shiny Core"
        }
    }
    Panel {
        visible: !summary.compact
        Layout.fillWidth: true; implicitHeight: summary.shortMode ? 163 : 203
        color: "#0c142c"
        ColumnLayout {
            anchors.fill: parent; anchors.margins: 10; spacing: 3
            Text { text: "Resumen del sistema"; color: Theme.text; font.pixelSize: 14; font.bold: true }
            Repeater {
                model: [
                    ["Departamentos",bridge.catalog.departments.length],
                    ["Agentes registrados",bridge.catalog.profiles.length],
                    ["Agente activo",!bridge.busy ? "—" : bridge.runningJob===bridge.view.id && bridge.view.activeAgent ? bridge.view.activeAgent.split(".")[0] : "Ver encargo"],
                    ["Encargo en curso",bridge.busy ? "Sí" : "No"],
                    ["Servidor",!bridge.connection.checked ? "…" : bridge.connection.online ? "En línea" : "Sin conexión"],
                    ["Modelos disponibles",bridge.connection.modelCount],
                    ["Documentos",bridge.catalog.documentCount]
                ]
                RowLayout {
                    required property var modelData
                    Layout.fillWidth: true; spacing: 4
                    Text { text: modelData[0]; color: Theme.muted; font.pixelSize: 11; Layout.fillWidth: true }
                    Text { text: modelData[1]===-1 ? "—" : modelData[1]; color: text==="Sin conexión" ? Theme.amber : Theme.text; font.pixelSize: 11; font.bold: true }
                }
            }
        }
    }
}
