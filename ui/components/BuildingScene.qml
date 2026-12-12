import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import ".."
import "RobotMotion.js" as Motion
import "Transfers.js" as Transfers
Flickable {
    id: scene
    property string selected: "core"
    property var states: ({})
    property url buildingSource: "../../assets/pilot13b/structure.png"
    property string executionPhase: ""
    property bool motionEnabled: true
    property var transferState: ({})
    property bool liveTransfers: false
    property var transferCursor: Transfers.tracker()
    property var pendingTrip: null
    function stopTransfers() { pendingTrip=null; courier.clear() }
    function syncTransfers() {
        var changed = transferCursor.job !== transferState.id
        var enabled = liveTransfers && visible && motionEnabled
        var next = Transfers.consume(transferCursor, transferState, enabled)
        if (changed || !enabled || transferState.status !== "running") stopTransfers()
        if (!next) return
        if (courier.travelling) { pendingTrip=next; return }
        dispatch(next)
    }
    function dispatch(next) {
        pendingTrip=null
        var a = rooms.filter(r => r.id === next.from)[0]
        var b = rooms.filter(r => r.id === next.to)[0]
        if (!a || !b) return
        // The lift center is at design x=535, with a landing on each balcony.
        function station(r) { return Qt.point(r.x+r.rx+r.rw/2, r.y+r.ry+r.rh) }
        let start=station(a), end=station(b)
        let path=[start,Qt.point(start.x,a.lane)]
        if (a.lane !== b.lane) path.push(Qt.point(535,a.lane),Qt.point(535,b.lane))
        // Stop beside the recipient, leaving their sprite visible.
        let dropX=end.x+(end.x>535 ? -40 : 40)
        path.push(Qt.point(dropX,b.lane))
        courier.start(next,path.concat(path.slice(0,-1).reverse()))
    }
    onTransferStateChanged: syncTransfers()
    onLiveTransfersChanged: syncTransfers()
    onVisibleChanged: syncTransfers()
    onMotionEnabledChanged: syncTransfers()
    Component.onDestruction: stopTransfers()
    TransferRobot {
        id: courier; objectName: "transferRobot"; z: 40; unit: scene.scaleY
        x: scene.offsetX+position.x*scene.scaleX-width/2
        y: scene.offsetY+position.y*scene.scaleY-height
        onReturned: if (scene.pendingTrip) scene.dispatch(scene.pendingTrip)
    }
    objectName: "buildingScene"
    property real coveredHeight: 0
    contentWidth: width
    // Allow keyboard users to scroll the bottom floor clear of the floating tools.
    contentHeight: height + coveredHeight
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: ScrollBar { policy: scene.coveredHeight > 0 ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }
    readonly property real sceneWidth: Math.round(Math.min(width, height * 966 / 704))
    readonly property real sceneHeight: Math.round(sceneWidth * 704 / 966)
    readonly property real scaleX: sceneWidth/966
    readonly property real scaleY: sceneHeight/704
    readonly property real offsetX: Math.round((width - sceneWidth) / 2)
    readonly property real offsetY: Math.round((height - sceneHeight) / 2)
    signal departmentSelected(string department)
    function stationSpec(id,x,y,w,h,rx,ry,rw,rh,lane,tint) {
        return {id:id,name:id==="knowledge"?"KNOWLEDGE CENTER":id.toUpperCase(),
                x:x,y:y,w:w,h:h,rx:rx,ry:ry,rw:rw,rh:rh,lane:lane,tint:tint}
    }
    readonly property var rooms: [
        stationSpec("knowledge",140,179,190,132,86,65,50,58,316,"#50d9ff"),
        stationSpec("core",420,171,226,135,86,14,67,71,316,"#b295ff"),
        stationSpec("quality",746,179,177,132,67,55,61,68,316,"#50e7b5"),
        stationSpec("research",93,355,176,118,66,51,63,63,480,"#db8dff"),
        stationSpec("education",302,351,171,122,61,42,60,76,480,"#73abff"),
        stationSpec("development",579,351,161,122,19,46,56,71,480,"#4bceff"),
        stationSpec("security",768,351,154,122,31,56,54,61,480,"#ff85b0"),
        stationSpec("creative",100,526,168,130,50,45,56,80,662,"#d190ff"),
        stationSpec("business",297,520,175,136,62,58,58,67,662,"#edc77d"),
        stationSpec("data",583,520,164,136,40,57,55,67,662,"#4cd7fc"),
        stationSpec("productivity",766,520,160,136,31,57,53,67,662,"#5de5d3")
    ]
    Image {
        x: scene.offsetX; y: scene.offsetY; width: scene.sceneWidth; height: scene.sceneHeight
        source: scene.buildingSource; smooth: scene.scaleX<0.95
    }
    Column {
        x: scene.offsetX+scene.sceneWidth*0.017; y: scene.offsetY+scene.sceneHeight*0.006
        Text { text: "Centro de Operaciones"; font.pixelSize: Math.round(scene.sceneWidth*0.031); font.bold: true; color: Theme.text }
        Text { text: "Monitorea, coordina y observa a tus agentes."; font.pixelSize: Math.max(10,Math.round(scene.sceneWidth*0.015)); color: "#d4def9" }
    }
    Repeater {
        model: scene.rooms
        DepartmentRoom {
            required property var modelData
            spec: modelData
            z: 20
            x: scene.offsetX+Math.round(spec.x*scene.scaleX)
            y: scene.offsetY+Math.round(spec.y*scene.scaleY)
            artWidth: Math.round((spec.x+spec.w)*scene.scaleX)-Math.round(spec.x*scene.scaleX)
            artHeight: Math.round((spec.y+spec.h)*scene.scaleY)-Math.round(spec.y*scene.scaleY)
            width: Math.max(120,artWidth); height: Math.max(65,artHeight)
            activityState: Motion.displayState(scene.states[spec.id], scene.executionPhase, Object.prototype.hasOwnProperty.call(scene.states, spec.id))
            motionEnabled: scene.motionEnabled
            robotAway: courier.travelling && courier.trip.from === spec.id
            selected: scene.selected === spec.id
            onActiveFocusChanged: {
                if (activeFocus && scene.contentHeight > scene.height) {
                    if (y < scene.contentY) scene.contentY = y
                    else if (y + height > scene.contentY + scene.height-scene.coveredHeight)
                        scene.contentY = y + height - scene.height + scene.coveredHeight
                }
            }
            onChosen: department => scene.departmentSelected(department)
        }
    }
}
