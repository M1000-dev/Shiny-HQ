pragma Singleton
import QtQuick
QtObject {
    readonly property color background: "#080e20"
    readonly property color panel: "#101a31"
    readonly property color raised: "#17233c"
    readonly property color border: "#2b3b60"
    readonly property color text: "#e9efff"
    readonly property color muted: "#aebbd4"
    readonly property color cyan: "#49dcff"
    readonly property color blue: "#68a7ff"
    readonly property color purple: "#9b80ff"
    readonly property color green: "#45e5b3"
    readonly property color amber: "#ffd181"
    readonly property color red: "#ff7897"
    function stateColor(s) {
        if (s === "completed" || s === "planned") return green
        if (s === "error") return red
        if (s === "review" || s === "clarification" || s === "paused" || s === "awaiting_review") return amber
        if (["planning", "processing", "retrieving", "reviewing", "correcting"].indexOf(s) >= 0) return cyan
        return muted
    }
}
