import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import ".."

ScrollView {
    id: start
    signal navigate(int section)
    signal example(string text)
    clip: true; contentWidth: availableWidth
    ColumnLayout {
        width: start.availableWidth; spacing: start.height<490 ? 7 : 13
        Text { text: "PRIMEROS PASOS"; font.letterSpacing: 1; font.pixelSize: 11; color: Theme.muted }
        Repeater {
            model: [
                {icon:"server",title:"Infraestructura",detail:"Comprueba qué modelos están disponibles.",section:4},
                {icon:"agents",title:"Equipo de la sede",detail:"Consulta los perfiles de cada departamento.",section:2},
                {icon:"folder",title:"Conversaciones",detail:"Retoma una rama o revisa sus archivos.",section:1}
            ]
            ItemDelegate {
                required property var modelData
                Layout.fillWidth: true; implicitHeight: start.height<490 ? 57 : 68; padding: 8; hoverEnabled: true
                Accessible.name: modelData.title
                onClicked: start.navigate(modelData.section)
                background: Rectangle {
                    radius: 10; color: parent.hovered ? "#233359" : "#162342"
                    border.color: parent.activeFocus ? Theme.cyan : parent.hovered ? Theme.purple : "#28385f"
                }
                contentItem: RowLayout {
                    spacing: 12
                    Image { source: "../../assets/icons/"+modelData.icon+".svg"; Layout.preferredWidth: 24; Layout.preferredHeight: 24 }
                    ColumnLayout {
                        spacing: 2
                        Text { text: modelData.title; font.bold: true; color: Theme.text }
                        Text { text: modelData.detail; color: Theme.muted; wrapMode: Text.Wrap; Layout.fillWidth: true; font.pixelSize: 12 }
                    }
                    Text { text: "›"; color: Theme.purple; font.pixelSize: 22 }
                }
            }
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.border }
        Text { text: "IDEAS PARA UN ENCARGO"; font.letterSpacing: 1; font.pixelSize: 11; color: Theme.muted }
        Repeater {
            model: ["Explica la suma de matrices con un ejemplo", "Diseña una guía de estudio de tres días"]
            ShinyButton {
                required property string modelData
                text: modelData; implicitHeight: 34; Layout.fillWidth: true; font.pixelSize: 12; quiet: true
                hint: "Insertar en un compositor vacío, sin enviar"; onClicked: start.example(modelData)
            }
        }
        Text {
            text: !bridge.connection.checked ? "Comprobando la conexión…" : bridge.connection.online ?
                  "Puedes modificar el ejemplo antes de enviarlo." : "Sin conexión puedes explorar la sede y consultar el historial. Para generar respuestas necesitas un servidor autorizado."
            font.pixelSize: 12; color: bridge.connection.online ? Theme.muted : Theme.amber; wrapMode: Text.Wrap; Layout.fillWidth: true
        }
    }
}
