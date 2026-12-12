import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "Answer.js" as Answer
Panel {
    id: panel; objectName: "executionPanel"
    property bool singleStep: false
    property int tab: 0
    signal moreSources()
    signal navigate(int section)
    signal example(string text)
    readonly property bool approved: job.status==="reviewed_no_blockers" && !!job.final
    Connections { target: bridge; function onSelectionChanged() { panel.tab=0 } }
    property var job: bridge.view
    readonly property bool hasPdf: (job.artifacts || []).some(a => a.kind==="pdf" && !a.error && !!a.name)
    function hasSuccessfulArtifact(artifacts) {
        if (!artifacts) return false
        for (let i = 0; i < artifacts.length; i++) {
            if (artifacts[i] && !artifacts[i].error && artifacts[i].name) return true
        }
        return false
    }
    function clock(seconds) { let s=Math.max(0,seconds||0); return String(Math.floor(s/3600)).padStart(2,"0")+":"+String(Math.floor(s/60)%60).padStart(2,"0")+":"+String(s%60).padStart(2,"0") }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 14; spacing: panel.height<760 ? 7 : 11
        RowLayout {
            Image { source: "../../assets/icons/clipboard.svg"; Layout.preferredWidth: 23; Layout.preferredHeight: 23 }
            Text { text: "Ejecución del encargo"; color: Theme.text; font.pixelSize: 17; font.weight: Font.DemiBold; Layout.fillWidth: true }
            Rectangle { width: 7; height: 7; radius: 4; color: Theme.stateColor(panel.job.visual) }
        }
        RowLayout {
            Badge { text: panel.job.visualLabel; tint: Theme.stateColor(panel.job.visual) }
            Item { Layout.fillWidth: true }
            ShinyButton { objectName: "chatHistory"; visible: !!panel.job.chatId; text: "Chat · " + (panel.job.turn || 1); quiet: true; implicitHeight: 26; onClicked: bridge.showConversation(); Accessible.name: "Leer conversación" }
            Text { visible: !!panel.job.id && panel.job.visualLabel.length<26; text: panel.clock(panel.job.elapsedSeconds); color: Theme.muted; font.family: "Cascadia Code"; font.pixelSize: 12 }
        }
        Panel {
            Layout.fillWidth: true; implicitHeight: requestLabel.implicitHeight + 24; color: "#0d172c"
            Text { id: requestLabel; anchors.fill: parent; anchors.margins: 12; text: panel.job.request || "Tu próximo encargo empieza aquí.\nEl plan aparecerá cuando Core lo genere."; textFormat: Text.PlainText; color: panel.job.request ? Theme.text : Theme.muted; wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight; font.pixelSize: 13 }
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: if (panel.job.request) bridge.showText("Solicitud original",panel.job.request) }
        }
        Text { visible: !!panel.job.activeAgent; text: panel.job.activityMessage || ""; textFormat: Text.PlainText; color: Theme.cyan; font.pixelSize: 11; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; Layout.fillWidth: true }
        ShinyButton { visible: !!panel.job.canRequestWeb && bridge.catalog.publicSearchAvailable === true; enabled: !bridge.busy; text: "Ampliar fuentes con permiso…"; Layout.fillWidth: true; onClicked: panel.moreSources() }
        ShinyButton { visible: !!panel.job.parentJob; text: "Ver solicitud anterior"; quiet: true; Layout.fillWidth: true; onClicked: bridge.selectJob(panel.job.parentJob) }
        RowLayout {
            visible: panel.job.totalTasks > 0
            ShinyButton { text: "Ver plan"; quiet: true; implicitHeight: 26; onClicked: bridge.showPlan(); Layout.fillWidth: true }
            Text { text: panel.job.completedTasks + " / " + panel.job.totalTasks + " entregas revisadas"; color: Theme.text; font.pixelSize: 11 }
        }
        // Unordered segments reflect the reviewed task count, not a time estimate.
        RowLayout {
            visible: panel.job.totalTasks>0; Layout.fillWidth: true; spacing: 4
            Repeater {
                model: stepRows
                Rectangle {
                    required property var entry
                    Layout.fillWidth: true; implicitHeight: 6; radius: 3
                    color: entry.done ? Theme.green : "#344667"
                    ToolTip.visible: progressHover.hovered
                    ToolTip.text: entry.department + (entry.done ? " · Revisada" : " · Sin revisión final")
                    HoverHandler { id: progressHover }
                }
            }
        }
        ListView {
            Layout.fillWidth: true; Layout.preferredHeight: Math.min(contentHeight, panel.height<760 ? 88 : 140); visible: panel.job.totalTasks > 0 && panel.tab===0; clip: true
            model: stepRows; spacing: 5; ScrollBar.vertical: ScrollBar {}
            delegate: Rectangle {
                required property var entry
                width: ListView.view.width; height: 42; radius: 6; color: entry.done ? "#112c34" : "#18243d"
                RowLayout {
                    anchors.fill: parent; anchors.margins: 7
                    Text { text: entry.done ? "✓" : String(entry.step).padStart(2,"0"); color: entry.done ? Theme.green : Theme.purple; font.pixelSize: 13; Layout.preferredWidth: 22 }
                    ColumnLayout {
                        spacing: 2; Layout.fillWidth: true
                        Text { text: entry.area === "core" && entry.step > 1 ? "Core · consolidación" : entry.department; color: Theme.text; font.pixelSize: 12; font.capitalization: Font.Capitalize }
                        Text { Layout.fillWidth: true; elide: Text.ElideRight; text: entry.depends_on.length ? "Recibe de " + entry.dependencyNames : "Sin dependencias"; color: Theme.muted; font.pixelSize: 10 }
                    }
                    ShinyButton { text: "＋"; quiet: true; implicitWidth: 26; implicitHeight: 26; onClicked: bridge.showText("Tarea " + entry.step, entry.objective + "\n\nRecibe de: " + (entry.dependencyNames || "Ningún departamento")) }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 4
            Repeater { model: ["Ejecución", "Resultado", "Fuentes"]
                ShinyButton { required property string modelData; required property int index; text: modelData; primary: panel.tab===index; Layout.fillWidth: true; implicitWidth: 0; onClicked: panel.tab=index }
            }
        }
        StackLayout {
            currentIndex: panel.tab; Layout.fillWidth: true; Layout.fillHeight: true
            ColumnLayout {
                spacing: 8
                RowLayout {
                    visible: !!panel.job.id
                    Text { text: "ACTIVIDAD DEL EQUIPO"; color: Theme.muted; font.pixelSize: 10; font.letterSpacing: 1; Layout.fillWidth: true }
                    ShinyCheck { id: follow; text: "Seguir"; checked: true; font.pixelSize: 10 }
                }
                ListView {
                    visible: !!panel.job.id
                    id: events; model: eventRows; Layout.fillHeight: true; Layout.fillWidth: true; clip: true; spacing: 2
                    ScrollBar.vertical: ScrollBar {}
                    onCountChanged: if (follow.checked) Qt.callLater(function(){ events.positionViewAtEnd() })
                    delegate: Item {
                        required property var entry
                        width: ListView.view.width; height: eventContent.implicitHeight + 14
                        Rectangle { x: 4; y: 16; width: 1; height: Math.max(0,parent.height-16); color: "#304568" }
                        Rectangle { x: 0; y: 9; width: 9; height: 9; radius: 5; color: entry.tone === "error" ? Theme.red : entry.tone === "warning" ? Theme.amber : entry.tone === "success" ? Theme.green : Theme.blue }
                        ColumnLayout {
                            id: eventContent; anchors.left: parent.left; anchors.leftMargin: 19; anchors.right: parent.right; anchors.rightMargin: 8; anchors.top: parent.top; anchors.topMargin: 4; spacing: 4
                            Text { text: entry.summary; textFormat: Text.PlainText; color: Theme.text; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true }
                            Text { text: entry.department + " · " + new Date(entry.time).toLocaleTimeString(Qt.locale(),"HH:mm:ss"); color: Theme.muted; font.pixelSize: 10; elide: Text.ElideRight; Layout.fillWidth: true }
                        }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: bridge.showEvent(entry.key) }
                    }
                    Text { visible: events.count===0; anchors.centerIn: parent; width: parent.width-20; text: "Sin actividad registrada.\nLos eventos aparecerán durante la ejecución real."; color: Theme.muted; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 13 }
                }
                StartPanel {
                    visible: !panel.job.id
                    Layout.fillWidth: true; Layout.fillHeight: true
                    onNavigate: section => panel.navigate(section)
                    onExample: text => panel.example(text)
                }
                RowLayout {
                    visible: !!panel.job.id
                    Text { text: "Versiones  " + panel.job.versionCount; color: Theme.muted; font.pixelSize: 11; Layout.fillWidth: true }
                    Text { text: "Correcciones  " + panel.job.corrections; color: Theme.muted; font.pixelSize: 11 }
                }
            }
            Loader {
                active: panel.tab === 1
                Layout.fillWidth: true; Layout.fillHeight: true
                sourceComponent: Component { ScrollView {
                id: resultScroll
                clip: true; contentWidth: availableWidth
                ColumnLayout {
                    width: resultScroll.availableWidth; spacing: 12
                    Text { Layout.fillWidth: true; text: panel.approved ? "ENTREGA REVISADA" : panel.job.final ? "RESULTADO PARCIAL · "+panel.job.visualLabel : panel.job.id ? panel.job.visualLabel : "Aún no hay entrega final"; color: panel.approved ? Theme.green : Theme.amber; font.pixelSize: 11; font.letterSpacing: 0.6 }
                    TextArea { Layout.fillWidth: true; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; objectName: "formattedAnswer"; textFormat: TextEdit.RichText; text: panel.job.final ? Answer.render(panel.job.final.deliverable) : "Las entregas parciales y revisiones se conservan en el historial de versiones."; color: Theme.text; font.pixelSize: 14; padding: 6; background: Rectangle { radius: 6; color: "#0b142b" } }
                    RowLayout {
                        Layout.fillWidth: true
                        ShinyButton { text: "Copiar"; enabled: !!panel.job.final; Layout.fillWidth: true; onClicked: bridge.copyResult() }
                        ShinyButton { text: "Ampliar"; enabled: !!panel.job.final; Layout.fillWidth: true; onClicked: bridge.showText(panel.approved ? "Entrega revisada" : "Resultado parcial", panel.job.final.deliverable + "\n\nLimitaciones:\n" + panel.job.final.limitations.join("\n")) }
                    }
                    RowLayout {
                        Layout.fillWidth: true; visible: panel.job.status === "reviewed_no_blockers"
                        ShinyButton { text: panel.hasPdf ? "Abrir PDF" : "Guardar PDF"; Layout.fillWidth: true; enabled: !bridge.busy; onClicked: panel.hasPdf ? bridge.existingPdf(false) : bridge.exportResult("pdf") }
                        ShinyButton { text: "Exportar a Deska"; Layout.fillWidth: true; enabled: !bridge.busy; onClicked: bridge.exportResult("json") }
                    }
                    ShinyButton { text: "Regenerar PDF en otro archivo"; visible: panel.hasPdf; Layout.fillWidth: true; enabled: !bridge.busy; quiet: true; onClicked: bridge.existingPdf(true) }
                    ShinyButton { text: "Guardar código Python"; visible: panel.job.status === "reviewed_no_blockers" && !!panel.job.final && /(?:\x60{3}|~{3})(?:python3?|py)\s/i.test(panel.job.final.deliverable); Layout.fillWidth: true; enabled: !bridge.busy; onClicked: bridge.exportResult("py") }
                    Repeater {
                        model: panel.job.artifacts || []
                        ColumnLayout {
                            required property var modelData
                            Layout.fillWidth: true; spacing: 4
                            Text { Layout.fillWidth: true; text: modelData.error ? "No se pudo crear el archivo " + modelData.kind.toUpperCase() + ". La respuesta se conserva. " + modelData.error : "Archivo creado: " + modelData.name; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: modelData.error ? Theme.amber : Theme.green; font.pixelSize: 11 }
                            Text { visible: !!modelData.warnings && modelData.warnings.length > 0; Layout.fillWidth: true; text: modelData.warnings ? modelData.warnings.map(x=>"• " + x).join("\n") : ""; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: Theme.amber; font.pixelSize: 11 }
                        }
                    }
                    ShinyButton {
                        objectName: "openExportsButton"
                        text: "Abrir carpeta de archivos"
                        visible: panel.hasSuccessfulArtifact(panel.job.artifacts)
                        Layout.fillWidth: true
                        quiet: true
                        onClicked: bridge.openExports()
                    }
                    Text { visible: !!panel.job.final && panel.job.final.limitations.length>0; Layout.fillWidth: true; text: "LIMITACIONES"; color: Theme.amber; font.pixelSize: 11; font.letterSpacing: 1 }
                    Text { visible: !!panel.job.final; Layout.fillWidth: true; wrapMode: Text.Wrap; text: panel.job.final ? panel.job.final.limitations.map(x=>"• "+x).join("\n\n") : ""; textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 12 }
                    Text { text: "HALLAZGOS E HISTORIAL"; color: Theme.muted; font.pixelSize: 10; font.letterSpacing: 1 }
                    Repeater {
                        model: panel.job.findings || []
                        Text { required property var modelData; Layout.fillWidth: true; wrapMode: Text.Wrap; text: (modelData.status === "open" ? "Pendiente: " : "Historial: ") + modelData.finding.detail; textFormat: Text.PlainText; color: Theme.amber; font.pixelSize: 12 }
                    }
                    Repeater {
                        model: versionRows
                        ShinyButton { required property var entry; text: entry.label; Layout.fillWidth: true; onClicked: bridge.showVersion(entry.key) }
                    }
                }
            } } }
            ListView {
                id: sourceList
                model: sourceRows; clip: true; spacing: 10; ScrollBar.vertical: ScrollBar {}
                delegate: Panel {
                    required property var entry
                    width: ListView.view.width; height: sourceContent.implicitHeight+24; color: "#13203a"
                    ColumnLayout {
                        id: sourceContent; anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 12
                        Text { text: entry.id + "  /  " + entry.title; textFormat: Text.PlainText; color: Theme.cyan; font.pixelSize: 13; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.Wrap }
                        Text { text: entry.source; textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 11; elide: Text.ElideMiddle; Layout.fillWidth: true }
                        Text { text: "Fragmento: " + entry.fragment; textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 10; elide: Text.ElideMiddle; Layout.fillWidth: true }
                        ShinyButton { text: "Inspeccionar evidencia"; Layout.fillWidth: true; onClicked: bridge.showText(entry.id + " · " + entry.title,entry.text) }
                    }
                }
                Text { visible: sourceList.count===0; anchors.centerIn: parent; width: parent.width-20; text: "No hay referencias recuperadas\nen este trabajo."; wrapMode: Text.Wrap; color: Theme.muted; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 13 }
            }
        }
        Text { visible: !!panel.job.error; text: panel.job.friendlyError || ""; textFormat: Text.PlainText; Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight; color: Theme.red; font.pixelSize: 11 }
        RowLayout {
            visible: panel.job.id !== "" && ["queued","paused","failed","planning_failed","needs_evidence","running"].indexOf(panel.job.status)>=0
            ShinyButton { text: ["failed","planning_failed","needs_evidence"].indexOf(panel.job.status)>=0 ? "Reintentar" : "Reanudar"; primary: true; Layout.fillWidth: true; enabled: !bridge.busy && panel.job.status!=="running"; onClicked: bridge.resume(["failed","planning_failed","needs_evidence"].indexOf(panel.job.status)>=0,panel.singleStep) }
            ShinyButton { text: "Recuperar…"; visible: panel.job.status==="running"; enabled: !bridge.busy; onClicked: recoverDialog.open() }
        }
        ShinyButton { visible: !!panel.job.id; text: "Ver historial de actividad"; Layout.fillWidth: true; enabled: panel.job.id!==""; onClicked: bridge.showLog() }
    }
    Dialog {
        id: recoverDialog; parent: Overlay.overlay; anchors.centerIn: parent; width: 480; modal: true; title: "Recuperar trabajo interrumpido"
        standardButtons: Dialog.Ok | Dialog.Cancel
        palette.window: Theme.panel; palette.windowText: Theme.text; palette.text: Theme.text
        onOpened: confirmStopped.checked=false
        onAccepted: if (confirmStopped.checked) bridge.recover(true)
        contentItem: ColumnLayout {
            Text { Layout.fillWidth: true; text: "Recuperar libera el propietario anterior. No pausa ni cancela un proceso activo. Úsalo solo si el proceso que ejecutaba este trabajo ya terminó."; color: Theme.text; wrapMode: Text.Wrap }
            ShinyCheck { id: confirmStopped; text: "Confirmo que el proceso anterior terminó" }
        }
    }
}
