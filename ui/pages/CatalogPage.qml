import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../components"
Panel {
    id: page
    property int section: 1
    signal jobSelected(string job)
    readonly property var titles: ["", "Conversaciones", "Departamentos", "Conocimiento", "Infraestructura", "Configuración"]
    readonly property var subtitles: ["", "Elige un turno para abrir su resultado, consultar los archivos o continuar desde esa rama.", "Diez departamentos. Capacidades y modelos configurados.", "Biblioteca documental · acceso de solo lectura", "Nodos configurados y modelos realmente anunciados", "Modelos y políticas de razonamiento"]
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 24; spacing: 18
        RowLayout {
            ColumnLayout {
                Layout.fillWidth: true
                Text { text: page.titles[page.section]; color: Theme.text; font.pixelSize: 26; font.weight: Font.Bold }
                Text { text: page.subtitles[page.section]; color: Theme.muted; font.pixelSize: 13; wrapMode: Text.Wrap; Layout.fillWidth: true }
            }
            ShinyButton { text: "Actualizar"; onClicked: { if (page.section===1) bridge.refreshHistory(); else if(page.section===4) bridge.refreshNodes(); else bridge.refreshCatalog() } }
        }
        Text { visible: page.section===3 && !!bridge.catalog.libraryError; text: bridge.catalog.libraryError; textFormat: Text.PlainText; color: Theme.amber; wrapMode: Text.Wrap; Layout.fillWidth: true }
        ThreadBrowser { visible: page.section===1; Layout.fillWidth: true; Layout.fillHeight: true; onChosen: job => page.jobSelected(job) }
        ListView {
            visible: page.section!==1
            id: listing; Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 12
            model: page.section===1 ? null : page.section===2 ? departmentRows : page.section===3 ? documentRows : page.section===4 ? nodeRows : profileRows
            ScrollBar.vertical: ScrollBar {}
            delegate: Panel {
                id: card
                required property var entry
                width: listing.width-4; height: cardContents.implicitHeight + 32; color: "#131f37"
                ColumnLayout {
                    id: cardContents; anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 16; spacing: 9
                    RowLayout {
                        Text { text: page.section===2 ? card.entry.name : page.section===3 ? card.entry.title : card.entry.id; textFormat: Text.PlainText; color: Theme.text; font.pixelSize: 16; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                        Badge { visible: page.section===4; text: card.entry.enabled ? (card.entry.connected ? "En línea" : "Sin conexión") : "Deshabilitado"; tint: card.entry.connected ? Theme.green : Theme.muted }
                    }
                    Text {
                        Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12
                        text: page.section===2 ? card.entry.description + "\n" + card.entry.models
                            : page.section===3 ? card.entry.fragments + " fragmentos\n" + card.entry.source
                            : page.section===4 ? (card.entry.connected ? card.entry.models.length + " modelos anunciados\n" + card.entry.models.join("\n") : card.entry.error || "Este nodo no participa en la ejecución.")
                            : card.entry.model + "\nTemperatura: " + card.entry.temperature + "   ·   Contexto: " + card.entry.context + "   ·   Salida: " + card.entry.output + "   ·   Política: " + ({auto:"Automático",fast:"Rápido",balanced:"Equilibrado",deep:"Profundo",fixed:"Fijo"}[card.entry.policyMode] || "Automático") + "\nTecho de contexto: " + card.entry.contextCeiling + " tokens"
                    }
                    ShinyButton { visible: page.section===5; text: "Configurar agente"; enabled: !bridge.busy && bridge.ready; onClicked: editor.edit(card.entry) }
                    RowLayout {
                        visible: page.section!==4 && page.section!==5
                        ShinyButton {
                            text: page.section===2 ? "Ver perfiles" : "Inspeccionar documento"
                            onClicked: {
                                if (page.section===2) bridge.showDepartment(card.entry.id)
                                else bridge.inspectDocument(card.entry.id)
                            }
                        }
                    }
                }
            }
            Text { visible: listing.count===0; anchors.centerIn: parent; text: bridge.ready ? "No hay registros disponibles." : "Cargando registros…"; color: Theme.muted; font.pixelSize: 15 }
        }
        Text { visible: page.section===5; text: "Los cambios se aplican a encargos nuevos. Un encargo anterior con un perfil modificado puede requerir empezar de nuevo. Los techos altos pueden aumentar el uso de RAM y VRAM."; color: Theme.muted; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.Wrap }
        Text { visible: page.section===4; text: "Última consulta: " + (bridge.connection.checkedAt || "pendiente") + " · Ejecución secuencial en SHINY-01. Sin telemetría de hardware."; color: Theme.muted; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.Wrap }
    }
    Dialog {
        id: editor
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(480, parent.width-40)
        modal: true
        title: "Configurar agente"
        property var selectedProfile: ({})
        property var modeValues: ["auto","fast","balanced","deep","fixed"]
        property var ceilingValues: [4096,8192,16384,32768]
        function edit(profile) {
            selectedProfile=profile
            modelChoice.currentIndex=modelChoice.indexOfValue(profile.modelKey)
            modeChoice.currentIndex=modeValues.indexOf(profile.policyMode)
            ceilingChoice.currentIndex=ceilingValues.indexOf(profile.contextCeiling)
            tempChoice.text=String(profile.temperature)
            open()
        }
        background: Rectangle { color: Theme.panel; radius: 12; border.color: Theme.border }
        contentItem: ColumnLayout {
            spacing: 10
            Text { text: editor.selectedProfile.id || ""; color: Theme.text; font.pixelSize: 16; font.weight: Font.DemiBold }
            Text { text: "Modelo (debe estar instalado en SHINY-01)"; color: Theme.muted; wrapMode: Text.Wrap; Layout.fillWidth: true }
            ShinyCombo { id: modelChoice; Layout.fillWidth: true; model: bridge.catalog.availableModels || []; textRole: "label"; valueRole: "value" }
            Text { text: "Razonamiento"; color: Theme.muted }
            ShinyCombo { id: modeChoice; Layout.fillWidth: true; model: ["Automático", "Rápido", "Equilibrado", "Profundo", "Fijo (perfil base)"] }
            Text { text: "Contexto máximo (no se reserva todo en cada tarea)"; color: Theme.muted; wrapMode: Text.Wrap; Layout.fillWidth: true }
            ShinyCombo { id: ceilingChoice; Layout.fillWidth: true; model: ["4096", "8192", "16384", "32768 · experimental"] }
            Text { text: "Temperatura (0–2, usa punto decimal)"; color: Theme.muted }
            ShinyField { id: tempChoice; Layout.fillWidth: true; validator: RegularExpressionValidator { regularExpression: /^(?:[01](?:\.\d{1,2})?|2(?:\.0{1,2})?)$/ } }
            Text { text: "Los modos se traducen a los controles compatibles con cada modelo. Los cambios no modifican resultados ni historial. Si cambias un perfil, crea un encargo nuevo."; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                ShinyButton { text: "Cancelar"; onClicked: editor.close() }
                ShinyButton { text: "Guardar"; primary: true; enabled: !bridge.busy && tempChoice.acceptableInput && modelChoice.currentIndex>=0 && modeChoice.currentIndex>=0 && ceilingChoice.currentIndex>=0; onClicked: { bridge.updateProfile(editor.selectedProfile.id, modelChoice.currentValue, editor.modeValues[modeChoice.currentIndex], editor.ceilingValues[ceilingChoice.currentIndex], Number(tempChoice.text)); editor.close() } }
            }
        }
    }

}
