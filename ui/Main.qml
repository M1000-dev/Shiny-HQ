import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts
import "."
import "components"
import "pages"
import "components/Answer.js" as Answer

ApplicationWindow {
    id: app
    objectName: "shinyWindow"
    visible: true
    width: Math.max(1100, Math.min(1680, Screen.desktopAvailableWidth * 0.95))
    height: Math.max(700, Math.min(1000, Screen.desktopAvailableHeight * 0.94))
    minimumWidth: 1100; minimumHeight: 700
    title: "Shiny HQ · Centro de operaciones"
    flags: Qt.Window | Qt.FramelessWindowHint
    color: Theme.background
    font.family: "Segoe UI"
    font.pixelSize: 13
    palette.window: Theme.panel; palette.windowText: Theme.text; palette.text: Theme.text; palette.base: Theme.background
    palette.button: Theme.raised; palette.buttonText: Theme.text; palette.highlight: "#6653ad"; palette.highlightedText: "white"
    property int section: 0
    property bool navCollapsed: width < 1250
    property string selectedDepartment: "core"
    property bool robotCardVisible: false
    property bool motionEnabled: true
    readonly property var selectedRobot: bridge.robotCard(selectedDepartment, bridge.view, bridge.catalog)
    readonly property var navigation: [
        {name:"Inicio",subtitle:"Centro de operaciones",icon:"home"},
        {name:"Conversaciones",subtitle:"Trabajos y resultados",icon:"folder"},
        {name:"Departamentos",subtitle:"Agentes especializados",icon:"agents"},
        {name:"Conocimiento",subtitle:"Biblioteca documental",icon:"book"},
        {name:"Infraestructura",subtitle:"Nodos y modelos",icon:"server"},
        {name:"Configuración",subtitle:"Parámetros del sistema",icon:"settings"}
    ]
    onClosing: close => { if (bridge.busy) { close.accepted=false; closeDialog.open() } }
    Component.onCompleted: bridge.initialize()

    Rectangle {
        id: header; anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; height: 56
        gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: "#111c36" } GradientStop { position: 0.5; color: "#19183b" } GradientStop { position: 1; color: "#0d1428" } }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: "#4b4d83" }
        MouseArea { anchors.fill: parent; onPressed: app.startSystemMove(); onDoubleClicked: app.visibility===Window.Maximized ? app.showNormal() : app.showMaximized() }
        RowLayout {
            anchors.fill: parent; anchors.leftMargin: 22; anchors.rightMargin: 12; spacing: app.width<1250 ? 9 : 15
            Image { source: "../assets/branding/shiny.svg"; Layout.preferredWidth: 42; Layout.preferredHeight: 42; fillMode: Image.PreserveAspectFit }
            Text { text: "Shiny <font color='#79baff'>HQ</font>"; font.pixelSize: 29; font.weight: Font.Bold; color: Theme.text }
            Rectangle { width: 1; height: 28; color: "#36446e" }
            Text { visible: app.width>1350; text: "Sede central de agentes de IA"; color: "#c5cee7"; font.pixelSize: 13 }
            Item { Layout.fillWidth: true }
            ShinyButton { objectName: "newChat"; text: "+  Nuevo chat"; primary: true; enabled: !bridge.busy
                onClicked: { app.section=0; app.robotCardVisible=false; bridge.newChat() }
                Accessible.name: "Nuevo chat"
            }
            Badge { text: bridge.connection.checked ? (bridge.connection.online ? "●  " + bridge.connection.node + "  ·  En línea" : "○  Sin conexión") : "Consultando conexión…"; tint: bridge.connection.online ? Theme.green : Theme.muted }
            Badge { text: bridge.connection.modelCount < 0 ? "Modelos: —" : bridge.connection.modelCount + " modelos"; tint: "#bac9e5" }
            Badge { text: bridge.catalog.documentCount < 0 ? "Biblioteca: —" : bridge.catalog.documentCount + (bridge.catalog.documentCount===1 ? " documento" : " documentos") + "  ·  " + bridge.catalog.fragmentCount + (bridge.catalog.fragmentCount===1 ? " fragmento" : " fragmentos"); tint: "#bac9e5" }
            ShinyButton { text: "—"; quiet: true; implicitWidth: 32; onClicked: app.showMinimized(); Accessible.name: "Minimizar" }
            ShinyButton { text: "□"; quiet: true; implicitWidth: 32; onClicked: app.visibility===Window.Maximized ? app.showNormal() : app.showMaximized(); Accessible.name: "Maximizar o restaurar" }
            ShinyButton { text: "×"; quiet: true; implicitWidth: 32; onClicked: app.close(); Accessible.name: "Cerrar" }
        }
    }
    RowLayout {
        anchors.top: header.bottom; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
        anchors.margins: 8; spacing: 8
        Panel {
            Layout.preferredWidth: app.navCollapsed ? 66 : Math.max(193, Math.min(259,app.width*0.15)); Layout.fillHeight: true
            
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 8; spacing: app.height<760 ? 2 : app.height<960 ? 5 : 8
                RowLayout {
                    Text { visible: !app.navCollapsed; text: "ESPACIO DE TRABAJO"; color: Theme.muted; font.pixelSize: 9; font.letterSpacing: 1; Layout.fillWidth: true; leftPadding: 8 }
                    ShinyButton { text: app.navCollapsed ? "›" : "‹"; implicitWidth: 36; quiet: true; onClicked: app.navCollapsed=!app.navCollapsed; Accessible.name: "Contraer o expandir navegación" }
                }
                Repeater {
                    model: app.navigation
                    ItemDelegate {
                        id: navEntry
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true; implicitHeight: app.height<760 ? (bridge.busy ? 36 : 41) : app.height<930 ? 47 : Math.min(64,app.height*0.061)
                        hoverEnabled: true; Accessible.name: modelData.name
                        onClicked: app.section=index
                        background: Rectangle { gradient: Gradient { GradientStop { position: 0; color: app.section===index ? "#6745be" : navEntry.hovered ? "#202e4b" : Theme.panel } GradientStop { position: 1; color: app.section===index ? "#302161" : Theme.panel } }  radius: 9; border.color: app.section===index ? "#a48df7" : "transparent"; Behavior on color { ColorAnimation { duration: 120 } } }
                        contentItem: RowLayout {
                            spacing: 8
                            Image { source: "../assets/icons/"+modelData.icon+".svg"; Layout.preferredWidth: 25; Layout.preferredHeight: 25; fillMode: Image.PreserveAspectFit }
                            ColumnLayout {
                                visible: !app.navCollapsed; Layout.fillWidth: true; spacing: 4
                                Text { text: modelData.name; color: Theme.text; font.pixelSize: 14; font.weight: Font.DemiBold }
                                Text { visible: app.height>=760; text: modelData.subtitle; color: app.section===index ? "#d1c8f2" : Theme.muted; font.pixelSize: 11 }
                            }
                        }
                        ToolTip.visible: hovered && app.navCollapsed; ToolTip.text: modelData.name
                    }
                }
                Item { Layout.fillHeight: true }
                CoreSummary {
                    Layout.fillWidth: true; compact: app.navCollapsed; shortMode: app.height<(bridge.busy ? 958 : 890)
                    motionEnabled: app.motionEnabled && app.visibility!==Window.Minimized
                    onInspect: { app.section=0; app.selectedDepartment="core"; app.robotCardVisible=true }
                }
                ShinyButton { visible: bridge.busy; implicitHeight: 30; Layout.fillWidth: true; text: app.navCollapsed ? "●" : "Ver encargo activo"; onClicked: { app.section=0; bridge.selectJob(bridge.runningJob) } }
                ShinyButton {
                    objectName: "motionToggle"; Layout.fillWidth: true; implicitHeight: 30; quiet: true
                    text: app.navCollapsed ? (app.motionEnabled ? "Ⅱ" : "▷") : "Animación  ·  " + (app.motionEnabled ? "Activa" : "Pausada")
                    onClicked: app.motionEnabled=!app.motionEnabled
                    hint: "Activar o reducir movimiento"; Accessible.name: hint
                }
            }
        }
        ColumnLayout {
            visible: app.section===0; Layout.fillWidth: true; Layout.fillHeight: true; spacing: 7
            Panel {
                Layout.fillWidth: true; Layout.fillHeight: true; color: "#0c1029"; border.color: "#222450"
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 1; spacing: 0
                    BuildingScene {
                        coveredHeight: requestBox.advanced ? requestBox.popupHeight : 0
                        id: scene; Layout.fillWidth: true; Layout.fillHeight: true
                        selected: app.selectedDepartment; states: bridge.view.departmentStates || ({})
                        transferState: bridge.transferView
                        liveTransfers: bridge.busy && bridge.runningJob === bridge.view.id
                        executionPhase: bridge.view.visual || ""
                        motionEnabled: app.motionEnabled && app.visibility !== Window.Minimized
                        onDepartmentSelected: department => { app.selectedDepartment=department; app.robotCardVisible=true }
                    }
                    Panel {
                        objectName: "robotContextCard"
                        parent: scene; z: 50; anchors.right: parent.right; anchors.bottom: parent.bottom
                        visible: app.robotCardVisible; width: Math.min(400, parent.width); height: cardBody.implicitHeight+18; color: "#14223b"; border.color: Theme.stateColor(bridge.view.departmentStates[app.selectedDepartment] || "idle")
                        ColumnLayout {
                            id: cardBody; anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 9; spacing: 3
                            RowLayout {
                                Text { text: app.selectedRobot.name + " · " + app.selectedRobot.state; color: Theme.text; font.pixelSize: 13; font.weight: Font.DemiBold; Layout.fillWidth: true; elide: Text.ElideRight }
                                ShinyButton { text: "×"; quiet: true; implicitWidth: 28; implicitHeight: 24; onClicked: app.robotCardVisible=false; Accessible.name: "Cerrar ficha" }
                            }
                            Text { text: app.selectedRobot.modelLabel; color: Theme.muted; font.pixelSize: 10; Layout.fillWidth: true; wrapMode: Text.Wrap }
                            Text { text: app.selectedRobot.model; textFormat: Text.PlainText; color: Theme.cyan; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.Wrap }
                            RowLayout {
                                Text { text: app.selectedRobot.node; textFormat: Text.PlainText; color: Theme.muted; font.pixelSize: 11; Layout.fillWidth: true; elide: Text.ElideRight }
                                ShinyButton { text: "Más información"; quiet: true; implicitHeight: 24; onClicked: { if(app.selectedDepartment==="knowledge") app.section=3; else bridge.showDepartment(app.selectedDepartment) } }
                            }
                        }
                    }

                }
            }
            RequestBox { id: requestBox; objectName: "requestComposer"; Layout.fillWidth: true; Layout.preferredHeight: implicitHeight }
        }
        ExecutionPanel { onNavigate: section => app.section=section; onExample: text => requestBox.prepareExample(text); onMoreSources: requestBox.requestMoreSources(); visible: app.section===0; Layout.preferredWidth: Math.max(345, Math.min(470,app.width*0.247)); Layout.fillHeight: true; singleStep: requestBox.singleStep }
        CatalogPage { visible: app.section!==0; section: Math.max(1,app.section); Layout.fillWidth: true; Layout.fillHeight: true; onJobSelected: app.section=0 }
    }
    Rectangle {
        visible: !!bridge.error; anchors.bottom: parent.bottom; anchors.bottomMargin: 16; anchors.horizontalCenter: parent.horizontalCenter
        width: Math.min(800,app.width-120); height: errorText.implicitHeight+26; radius: 9; color: "#45273b"; border.color: Theme.red; z: 10
        Text { id: errorText; anchors.left: parent.left; anchors.right: detailError.left; anchors.top: parent.top; anchors.margins: 13; text: bridge.error; textFormat: Text.PlainText; color: Theme.text; font.pixelSize: 12; wrapMode: Text.Wrap }
        ShinyButton { id: detailError; anchors.right: closeError.left; anchors.verticalCenter: parent.verticalCenter; text: "Detalle"; quiet: true; onClicked: bridge.showError() }
        ShinyButton { id: closeError; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: "×"; quiet: true; implicitWidth: 40; onClicked: bridge.clearError() }
    }
    Dialog {
        id: inspector; parent: Overlay.overlay; anchors.centerIn: parent; width: Math.min(app.width-80, inspector.technical || bridge.inspector.text.length > 800 ? 900 : 650); height: Math.min(app.height-80, inspector.technical ? 720 : Math.max(250, Math.min(720, 190 + Math.ceil(bridge.inspector.text.length/85)*24)))
        modal: true; title: bridge.inspector.title
        header: Label { text: inspector.title; textFormat: Text.PlainText; elide: Text.ElideRight; padding: 14; color: Theme.text; font.bold: true; font.pixelSize: 15 }
        footer: DialogButtonBox { ShinyButton { text: "Cerrar"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole; onClicked: inspector.close() } }
        background: Panel { color: "#101b32"; border.color: "#53618c" }
        property bool technical: false
        readonly property bool formatted: !technical && ["Entrega revisada","Resultado parcial","Resultado"].includes(title)
        onOpened: technical = false
        contentItem: ColumnLayout {
            spacing: 10
            ShinyButton {
                visible: inspector.formatted; text: "Copiar texto original"; Layout.alignment: Qt.AlignRight
                onClicked: bridge.copyInspection()
            }
            ShinyButton { visible: !!bridge.inspector.technical; text: inspector.technical ? "Volver a la explicación" : "Información técnica avanzada"; quiet: true; Layout.alignment: Qt.AlignRight; onClicked: inspector.technical = !inspector.technical }
            ScrollView { Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                TextArea { text: inspector.technical ? bridge.inspector.technical : inspector.formatted ? Answer.render(bridge.inspector.text) : bridge.inspector.text; textFormat: inspector.formatted ? TextEdit.RichText : TextEdit.PlainText; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; color: Theme.text; font.pixelSize: inspector.technical ? 12 : 14; padding: 12; background: null }
            }
        }
    }
    Connections { target: bridge; function onInspectionReady() { inspector.technical = false; inspector.open() } }
    Dialog {
        id: closeDialog; parent: Overlay.overlay; anchors.centerIn: parent; width: 470; modal: true; title: "Hay un encargo en ejecución"; standardButtons: Dialog.Ok
        contentItem: Text { text: "La ventana permanecerá abierta hasta que termine la operación. Cerrar no equivale a pausar ni cancelar. Puedes seguir consultando las pantallas mientras trabaja."; color: Theme.text; wrapMode: Text.Wrap }
    }
    MouseArea { anchors.right: parent.right; anchors.top: parent.top; anchors.bottom: parent.bottom; width: 5; cursorShape: Qt.SizeHorCursor; onPressed: app.startSystemResize(Qt.RightEdge) }
    MouseArea { anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom; width: 5; cursorShape: Qt.SizeHorCursor; onPressed: app.startSystemResize(Qt.LeftEdge) }
    MouseArea { anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: 5; cursorShape: Qt.SizeVerCursor; onPressed: app.startSystemResize(Qt.BottomEdge) }
    MouseArea { anchors.bottom: parent.bottom; anchors.right: parent.right; width: 12; height: 12; cursorShape: Qt.SizeFDiagCursor; onPressed: app.startSystemResize(Qt.BottomEdge|Qt.RightEdge) }
}
