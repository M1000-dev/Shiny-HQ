import QtQuick
import ".."
import "RobotMotion.js" as Motion

Item {
    id: robot
    property string department: "core"
    property string activityState: "idle"
    property bool motionEnabled: true
    // Compatibility only: neither property invents activity.
    property color tint: "#aa95df"
    property bool active: false
    property url spriteSource: ""
    readonly property var pose: Motion.pose(activityState)
    readonly property bool working: Motion.isWorking(activityState)
    readonly property bool animating: clock.running
    property int frame: 0
    readonly property real unit: height/70
    readonly property int beat: [0,1,0,-1][frame]
    // Native visor coordinates (center X, center Y, half eye separation).
    readonly property var eyes: ({
        knowledge:[31,18,7], core:[37,44,9], quality:[27,25,6],
        research:[30,23,8], education:[40,37,7], development:[29,27,7],
        creative:[32,34,7], business:[34,21,8], data:[33,22,8], productivity:[32,21,8]
    })[department]
    readonly property bool animated: motionEnabled && pose.moving
    readonly property real lift: !animated ? 0 : working ? beat * 2 :
        activityState==="completed" ? [0,-6,-3,0][frame] : activityState==="idle" && frame===2 ? -1 : 0
    readonly property var departments: ["knowledge", "core", "quality", "research", "education", "development", "security", "creative", "business", "data", "productivity"]
    implicitWidth: 64; implicitHeight: 80
    onActivityStateChanged: frame = 0
    onDepartmentChanged: frame = 0
    onMotionEnabledChanged: frame = 0

    Image {
        id: character; objectName: "robotAtlas"
        width: robot.width; height: robot.height
        x: robot.animated && robot.activityState==="error" && robot.frame!==3 ? robot.beat * 3 * robot.unit : 0
        y: robot.lift * robot.unit
        source: robot.spriteSource.toString() || "../../assets/pilot13b/robots/" +
                (robot.departments.indexOf(robot.department)>=0 ? robot.department : "core") + ".png"
        fillMode: Image.PreserveAspectFit; smooth: width<sourceSize.width*0.95
        transformOrigin: Item.Bottom
        rotation: !robot.animated ? 0 : robot.working ? robot.beat*4 : robot.activityState==="idle" ? robot.beat : 0
        Behavior on rotation { enabled: robot.motionEnabled; NumberAnimation { duration: 160 } }
        Behavior on y { enabled: robot.motionEnabled; NumberAnimation { duration: 130 } }
        Item {
            id: lids
            anchors.centerIn: parent
            width: character.paintedWidth; height: character.paintedHeight
            visible: robot.eyes!==undefined && !robot.spriteSource.toString() && robot.animated
            opacity: 0
            readonly property real factor: width/Math.max(1,character.sourceSize.width)
            Repeater {
                model: robot.eyes ? 2 : 0
                Rectangle {
                    required property int index
                    width: 10*lids.factor; height: 9*lids.factor; radius: height/2
                    x: (robot.eyes[0]+(index===0?-1:1)*robot.eyes[2])*lids.factor-width/2
                    y: robot.eyes[1]*lids.factor-height/2
                    color: "#06081a"
                    Rectangle { anchors.centerIn: parent; width: parent.width*0.77; height: Math.max(1,lids.factor); color: Theme.cyan }
                }
            }
            SequentialAnimation {
                id: blink
                NumberAnimation { target: lids; property: "opacity"; to: 1; duration: 55 }
                PauseAnimation { duration: 70 }
                NumberAnimation { target: lids; property: "opacity"; to: 0; duration: 70 }
            }
        }
    }
    // Work indicators share the existing pose clock and stop on pause/minimize.
    Rectangle {
        visible: robot.working || robot.activityState==="awaiting_review" || robot.activityState==="completed"
        x: parent.width*0.72; y: parent.height*0.45 + robot.lift*robot.unit
        height: Math.max(15,robot.height*0.32); width: height; radius: 5
        color: "#111735"; border.color: Theme.stateColor(robot.activityState)
        Text {
            anchors.centerIn: parent; font.bold: true; font.pixelSize: parent.height*0.72
            color: parent.border.color
            text: ({planning:"◆",processing:"⌨",retrieving:"↓",reviewing:"◎",correcting:"✎",completed:"✓",awaiting_review:"…"})[robot.activityState] || ""
        }
    }
    Timer {
        id: clock
        interval: robot.pose.interval
        repeat: true
        running: robot.visible && robot.motionEnabled && robot.spriteSource.toString() === "" && robot.pose.moving && (robot.pose.loop || robot.frame < 3)
        onTriggered: {
            robot.frame = (robot.frame + 1) % 4
            if (robot.eyes && robot.activityState==="idle" && robot.frame===robot.departments.indexOf(robot.department)%4)
                blink.restart()
        }
        onRunningChanged: if (!running) { blink.stop(); lids.opacity=0 }
    }
}
