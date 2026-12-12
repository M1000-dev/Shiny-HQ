import QtQuick
Item {
    id: courier
    property var trip: null
    property var route: []
    signal returned()
    property real progress: 0
    property real unit: 1
    readonly property bool travelling: trip !== null
    readonly property point position: pointAt(progress)
    function pointAt(t) {
        if (route.length < 2) return Qt.point(0,0)
        // Move at constant speed, even when the lift segment is much longer.
        let distance=t*length
        for (let i=1;i<route.length;i++) {
            let a=route[i-1], b=route[i], dx=b.x-a.x, dy=b.y-a.y
            let span=Math.abs(dx)+Math.abs(dy)
            if (span>0 && distance<=span) return Qt.point(a.x+dx*distance/span,a.y+dy*distance/span)
            distance-=span
        }
        return route[route.length-1]
    }
    readonly property real length: route.reduce((sum,p,i) => i===0 ? 0 :
        sum+Math.abs(p.x-route[i-1].x)+Math.abs(p.y-route[i-1].y),0)
    function clear() { movement.stop(); trip=null; route=[] }
    function start(value, points) { clear(); route=points; trip=value; movement.start() }
    visible: travelling
    width: height; height: 68*unit
    Rectangle {
        visible: courier.trip !== null && courier.position.x===535
        width: parent.width; height: 5; y: parent.height-2; radius: 2; color: "#a2fcff"; border.color: "#288eff"
    }
    PixelRobot { width: parent.width; height: parent.height; y: -2*courier.unit*Math.abs(Math.sin(courier.progress*60)); department: courier.trip ? courier.trip.from : "core"; activityState: "idle"; motionEnabled: false }
    Rectangle {
        visible: courier.progress <= 0.5
        x: parent.width*0.7; y: parent.height*0.5; width: 12; height: 16
        color: "#cedee8"; border.color: "#62c8dc"
        Repeater { model: 3; Rectangle { required property int index; x: 3; y: 4+index*4; width: 6; height: 1; color: "#496582" } }
    }
    NumberAnimation { id: movement; target: courier; property: "progress"; from: 0; to: 1; duration: Math.max(1300,Math.min(3400,courier.length*1.9)); onFinished: { courier.clear(); courier.returned() } }
}
