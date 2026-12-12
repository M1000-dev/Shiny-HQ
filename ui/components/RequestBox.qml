import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import ".."
Panel {
    id: box
    property bool singleStep: stepToggle.checked
    property bool clarifying: bridge.view.status === "needs_clarification"
    property bool advanced: false
    property bool canContinue: bridge.view.status === "reviewed_no_blockers" && !!bridge.view.id
    property string selectedAttachment: ""
    implicitHeight: clarifying ? 178 : (selectedAttachment ? 166 : 140)
    property alias popupHeight: tools.height
    property string toolPage: "options"
    function toggle(page) {
        if (advanced && toolPage===page) advanced=false
        else { toolPage=page; advanced=true }
    }
    onAdvancedChanged: if (advanced) tools.open(); else tools.close()
    onVisibleChanged: if (!visible) advanced=false
    border.color: "#7162bd"; color: "#101d39"
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 10; spacing: 6
        RowLayout {
            Image { source: "../../assets/icons/chat.svg"; Layout.preferredWidth: 20; Layout.preferredHeight: 20 }
            Text { text: box.clarifying ? "Responder aclaración" : box.canContinue && keepContext.checked ? "Continuar chat" : "Nuevo encargo"; color: Theme.text; font.pixelSize: 15; font.weight: Font.DemiBold; Layout.fillWidth: true }
            ShinyCheck { id: keepContext; objectName: "continueTopic"; visible: box.canContinue; checked: true; enabled: !bridge.busy; text: "Continuar tema"; font.pixelSize: 11; ToolTip.visible: hovered; ToolTip.text: "Usar el contexto reciente de este chat. Desmarca para comenzar un tema independiente." }
            Text { text: webConsent.checked ? "●  CONSULTA POR CONFIRMAR" : "●  LOCAL POR DEFECTO"; color: Theme.muted; font.pixelSize: 10; font.letterSpacing: 0.7 }
        }
        Text { visible: box.clarifying; Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; text: bridge.view.plan ? (bridge.view.plan.clarification || "") : ""; textFormat: Text.PlainText; color: Theme.amber; font.pixelSize: 12 }
        ScrollView {
            Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 44; clip: true
            TextArea {
                Keys.onPressed: event => {
                    if (event.key===Qt.Key_Return && (event.modifiers & Qt.ControlModifier) && send.enabled) {
                        event.accepted=true
                        send.click()
                    }
                }
                id: request; objectName: "requestInput"
                color: Theme.text; placeholderTextColor: Theme.muted; selectionColor: "#6355a8"; selectedTextColor: "white"
                placeholderText: box.clarifying ? "Escribe el dato solicitado. Se creará un nuevo trabajo con el contexto anterior…" : "Describe la tarea que quieres que realice Shiny HQ…"
                textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap; font.pixelSize: 14; padding: 12; selectByMouse: true
                background: Rectangle { color: "#1a2645"; radius: 8; border.color: request.activeFocus ? Theme.cyan : "#405278" }
                Accessible.name: box.clarifying ? "Respuesta a aclaración" : "Solicitud del usuario"
            }
        }
        RowLayout {
            visible: !!box.selectedAttachment && !box.clarifying
            Layout.fillWidth: true; spacing: 4
            Text { text: "Adjunto: " + box.selectedAttachment.split("/").pop(); textFormat: Text.PlainText; color: Theme.cyan; elide: Text.ElideMiddle; Layout.fillWidth: true; font.pixelSize: 11 }
            ShinyButton { text: "Quitar"; quiet: true; implicitHeight: 23; onClicked: box.selectedAttachment="" }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 6
            Repeater {
                model: [
                    {key:"chat",label:"Nuevo chat"},
                    {key:"file",label:"Adjuntar archivo"},
                    {key:"library",label:"Biblioteca y documentos"},
                    {key:"web",label:"Investigación web con permiso"},
                    {key:"options",label:"Herramientas y opciones"}
                ]
                ShinyButton {
                    required property var modelData
                    objectName: modelData.key==="file" ? "attachFile" : "tool_"+modelData.key
                    visible: !box.clarifying
                    glyph: modelData.key
                    text: modelData.key==="options" ? "Opciones" :
                          modelData.key==="web" ? "Web" : box.width>625 ? (modelData.key==="chat" ? "Nuevo chat" :
                          modelData.label.split(" ")[0]) : ""
                    implicitHeight: 34; font.pixelSize: 12
                    hint: modelData.label; Accessible.name: hint
                    enabled: !bridge.busy
                    selected: (box.advanced && box.toolPage===modelData.key) ||
                        (modelData.key==="library" && (docs.currentIndex!==0 || documentPicker.currentIndex>0)) ||
                        (modelData.key==="web" && webConsent.checked) ||
                        (modelData.key==="options" && (words.text.length>0 || stepToggle.checked)) ||
                        (modelData.key==="file" && !!box.selectedAttachment)
                    onClicked: {
                        if (modelData.key==="chat") bridge.newChat()
                        else if (modelData.key==="file") attachmentPicker.open()
                        else box.toggle(modelData.key)
                    }
                }
            }
            ShinyButton { visible: box.clarifying; text: "⚙  Opciones"; onClicked: box.toggle("options") }
            ShinyButton { text: "Cancelar aclaración"; visible: box.clarifying; enabled: !bridge.busy; quiet: true; onClicked: { bridge.selectJob(""); request.clear() } }
            Item { Layout.fillWidth: true }
            ShinyButton {
                implicitWidth: Math.max(126,contentItem.implicitWidth+36)
                text: bridge.busy ? "En ejecución…" : box.clarifying ? "Crear y ejecutar" : "▶  Ejecutar"
                id: send; objectName: "executeButton"; primary: true; hint: "Enviar solicitud (Ctrl + Enter)"
                enabled: bridge.ready && !bridge.busy && request.text.trim().length > 0 && (box.clarifying || !webConsent.checked || publicQuery.text.trim().length > 0)
                onClicked: {
                    if (box.clarifying) bridge.clarify(request.text, stepToggle.checked)
                    else if (webConsent.checked || (!box.selectedAttachment && bridge.suggestSearch(request.text))) {
                        consentQuery.text=webConsent.checked ? publicQuery.text : ""
                        consent.open()
                    } else box.sendRequest("")
                }
            }
        }
    }
    Popup {
        id: tools; objectName: "floatingTools"
        width: Math.min(608,box.width-16); x: 8; y: -height-6
        padding: 15; focus: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        onClosed: box.advanced=false
        background: Panel { color: "#151f3c"; border.color: "#8271d0" }
        contentItem: ColumnLayout {
            spacing: 9
            RowLayout {
                Repeater {
                    model: ["options","library","web"]
                    ShinyButton {
                        required property string modelData
                        visible: !box.clarifying || modelData==="options"
                        text: ({options:"Herramientas",library:"Biblioteca",web:"Investigación web"})[modelData]
                        selected: box.toolPage===modelData
                        onClicked: box.toolPage=modelData
                    }
                }
                Item { Layout.fillWidth: true }
                ShinyButton { text: "×"; Accessible.name: "Cerrar opciones"; onClicked: tools.close() }
            }
            ShinyCheck { id: stepToggle; visible: box.toolPage==="options"; objectName: "stepPause"; text: "Pausar tras cada entrega"; font.pixelSize: 11; ToolTip.visible: hovered; ToolTip.text: "Completa la entrega y su revisión antes de pausar. No interrumpe una inferencia." }
            RowLayout {
                visible: box.toolPage!=="web" && !box.clarifying; Layout.fillWidth: true
                Text { text: "Documentos"; color: Theme.muted; font.pixelSize: 11 }
                ShinyCombo { id: docs; objectName: "documentsPolicy"; Layout.preferredWidth: 162; enabled: !box.clarifying; model: ["Automático", "Obligatorio", "Deshabilitado"] }
                Text { text: "Máx. palabras"; color: Theme.muted; font.pixelSize: 11 }
                ShinyField { id: words; objectName: "wordLimit"; Layout.preferredWidth: 91; enabled: !box.clarifying; placeholderText: "Sin límite"; validator: IntValidator { bottom: 0; top: 4000 } Accessible.name: "Límite opcional de palabras" }
                Item { Layout.fillWidth: true }
                ShinyButton { text: "Restablecer"; quiet: true; onClicked: { stepToggle.checked=false; docs.currentIndex=0; words.clear(); documentPicker.currentIndex=0; webConsent.checked=false; publicQuery.clear() } }
            }
            RowLayout {
                visible: box.toolPage==="library" && !box.clarifying
                Text { text: "Biblioteca"; color: Theme.muted; font.pixelSize: 11 }
                ShinyCombo {
                    id: documentPicker; objectName: "documentFilter"; Layout.fillWidth: true; implicitHeight: 28
                    model: ["Todos los documentos"].concat(bridge.catalog.documents.map(d => d.title))
                    enabled: docs.currentIndex !== 2
                    onEnabledChanged: if (!enabled) currentIndex=0
                }
            }
            ShinyCheck {
                id: webConsent; objectName: "publicSearchConsent"
                visible: box.toolPage==="web" && !box.clarifying; enabled: bridge.catalog.publicSearchAvailable === true && !bridge.busy
                text: "Consultar " + (bridge.catalog.publicProvider || "Wikipedia") + " (solo la consulta pública)"; font.pixelSize: 11
                onCheckedChanged: if (!checked && publicQuery) publicQuery.clear()
            }
            ShinyField {
                id: publicQuery; objectName: "publicSearchQuery"; visible: box.toolPage==="web" && !box.clarifying && webConsent.checked
                Layout.fillWidth: true; implicitHeight: 28; maximumLength: 240
                placeholderText: "Tema público, sin datos personales ni contenido de archivos"
                Accessible.name: "Consulta pública autorizada"
            }
    
            Text {
                visible: box.toolPage==="web"; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.muted
                text: bridge.catalog.publicSearchAvailable ? "Confirma el tema al enviar. El permiso solo vale para esta consulta." : "Búsqueda pública no disponible en esta configuración."
            }
        }
    }
    FileDialog {
        id: attachmentPicker; title: "Seleccionar un archivo local (máximo 5 MB)"
        fileMode: FileDialog.OpenFile
        nameFilters: ["Documentos de texto (*.txt *.md *.csv *.pdf *.docx)"]
        onAccepted: box.selectedAttachment=selectedFile.toString()
    }
    function prepareExample(example) {
        if (!request.text.trim()) request.text=example
        request.forceActiveFocus()
    }
    function resetComposer() {
        request.clear(); docs.currentIndex=0; words.clear(); documentPicker.currentIndex=0
        webConsent.checked=false; publicQuery.clear(); consentQuery.clear()
        box.selectedAttachment=""; box.advanced=false; box.toolPage="options"; keepContext.checked=true
        consent.close()
    }
    function sendRequest(query) {
        bridge.submitWithContext(request.text, ["auto","required","off"][docs.currentIndex], words.text, documentPicker.currentIndex > 0 && documentPicker.currentIndex <= bridge.catalog.documents.length ? bridge.catalog.documents[documentPicker.currentIndex-1].id : "", stepToggle.checked, box.selectedAttachment, query, box.canContinue && keepContext.checked)
    }
    function requestMoreSources() {
        consentQuery.clear()
        consent.retryJob=bridge.view.id
        consent.open()
    }
    Dialog {
        id: consent; objectName: "searchAuthorization"
        property string retryJob: ""
        parent: Overlay.overlay; anchors.centerIn: parent
        modal: true; width: Math.min(540, parent.width-40); title: "Consulta pública"
        background: Panel { color: Theme.panel }
        onClosed: { retryJob=""; consentQuery.clear() }
        contentItem: ColumnLayout {
            spacing: 12
            Text { text: "Solo se enviará el tema que escribas aquí a " + (bridge.catalog.publicProvider || "Wikipedia") + ". El permiso vale para este encargo."; color: Theme.text; font.pixelSize: 14; wrapMode: Text.Wrap; Layout.fillWidth: true }
            ShinyField { id: consentQuery; objectName: "authorizedQuery"; Layout.fillWidth: true; maximumLength: 240; placeholderText: "Tema público sin información privada" }
            Text { text: consent.retryJob ? "Se creará otro encargo con la solicitud original y se combinarán las referencias públicas pertinentes. Se conserva el historial." : "Sin internet se usará el material disponible. Si faltan fuentes esenciales, Shiny te lo indicará."; color: Theme.muted; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true }
            RowLayout {
                ShinyButton { text: "Cancelar"; quiet: true; onClicked: consent.close() }
                ShinyButton { objectName: "sendOffline"; text: "Sin internet"; visible: !consent.retryJob; onClicked: { box.sendRequest(""); consent.close() } }
                Item { Layout.fillWidth: true }
                ShinyButton { objectName: "authorizeSearch"; text: "Autorizar y enviar"; primary: true; enabled: !bridge.busy && !!consentQuery.text.trim()
                    onClicked: {
                        if (consent.retryJob) bridge.extendSources(consent.retryJob, consentQuery.text.trim(), box.singleStep)
                        else box.sendRequest(consentQuery.text.trim())
                        consent.close()
                    }
                }
            }
        }
    }
    Connections {
        target: bridge
        function onClarificationDismissed() { box.resetComposer() }
        function onJobAccepted(job) { box.resetComposer() }
        function onChatReset() { box.resetComposer(); request.forceActiveFocus() }
        function onSelectionChanged() { box.resetComposer() }
    }
}
