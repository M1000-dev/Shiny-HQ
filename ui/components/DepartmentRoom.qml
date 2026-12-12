import QtQuick
import QtQuick.Controls
import ".."
import "RobotMotion.js" as Motion

Item {
    id: room
    required property var spec
    property string activityState: "idle"
    property bool selected: false
    property bool motionEnabled: true
    property bool robotAway: false
    readonly property bool active: Motion.isWorking(activityState)
    signal chosen(string department)
    objectName: "room_" + spec.id

    required property real artWidth
    required property real artHeight
    readonly property bool highlight: room.activeFocus || pointer.containsMouse
    Image {
        width: room.artWidth; height: room.artHeight
        source: "../../assets/pilot13b/rooms/" + room.spec.id + (room.robotAway ? "-empty" : "") + ".png"
        smooth: room.artWidth<room.spec.w*0.95
    }
    Rectangle {
        width: room.artWidth; height: room.artHeight
        radius: 7; color: room.highlight ? Qt.alpha(room.spec.tint,0.10) : "transparent"
        border.width: room.activeFocus ? 2 : 1
        border.color: room.highlight ? room.spec.tint : "transparent"
    }
    PixelRobot {
        visible: !room.robotAway
        objectName: "robot_" + room.spec.id
        department: room.spec.id; activityState: room.activityState
        motionEnabled: room.motionEnabled
        x: room.artWidth*room.spec.rx/room.spec.w; y: room.artHeight*room.spec.ry/room.spec.h
        width: room.artWidth*room.spec.rw/room.spec.w; height: room.artHeight*room.spec.rh/room.spec.h
    }
    Rectangle {
        visible: (room.activityState !== "idle" && room.activityState !== "completed") || room.highlight
        anchors.horizontalCenter: parent.horizontalCenter
        y: room.artHeight-10; height: 19; width: Math.min(room.width,caption.implicitWidth+18)
        color: "#ee0b1129"; border.color: room.active ? room.spec.tint : Theme.stateColor(room.activityState)
        radius: 7
        Text {
            id: caption; anchors.centerIn: parent; width: Math.min(implicitWidth,parent.width-10)
            text: bridge.stateLabel(room.activityState); color: Theme.text
            font.pixelSize: 11; elide: Text.ElideRight; font.weight: Font.DemiBold
        }
    }
    MouseArea {
        id: pointer; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
        onClicked: { room.forceActiveFocus(); room.chosen(room.spec.id) }
    }
    ToolTip.visible: pointer.containsMouse
    ToolTip.delay: 500
    ToolTip.text: room.spec.name + " · " + bridge.stateLabel(room.activityState) + "\nVer modelo, servidor y detalles"
    Accessible.role: Accessible.Button
    Accessible.name: room.spec.name + " · " + bridge.stateLabel(room.activityState)
    Accessible.onPressAction: room.chosen(room.spec.id)
    activeFocusOnTab: true
    Keys.onReturnPressed: room.chosen(room.spec.id)
    Keys.onSpacePressed: room.chosen(room.spec.id)
}
