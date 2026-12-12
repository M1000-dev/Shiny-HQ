.pragma library

// Only backend-projected states select an action. Unknown states stay still.
// Idle blinking is cosmetic; it never lights a workstation or reports activity.
function pose(state) {
    switch (state) {
    case "idle": return {row: 0, interval: 1400, loop: true, moving: true}
    case "planning": return {row: 1, interval: 360, loop: true, moving: true}
    case "processing": return {row: 2, interval: 240, loop: true, moving: true}
    case "retrieving": return {row: 3, interval: 460, loop: true, moving: true}
    case "awaiting_review": return {row: 4, interval: 220, loop: false, moving: true}
    case "reviewing": return {row: 5, interval: 340, loop: true, moving: true}
    case "correcting": return {row: 6, interval: 280, loop: true, moving: true}
    case "completed": return {row: 7, interval: 260, loop: false, moving: true}
    case "paused": return {row: 8, interval: 1000, loop: false, moving: false}
    case "error": return {row: 9, interval: 700, loop: false, moving: true}
    case "review": case "clarification": return {row: 10, interval: 1000, loop: false, moving: false}
    case "planned": return {row: 11, interval: 1000, loop: false, moving: false}
    default: return {row: 0, interval: 1000, loop: false, moving: false}
    }
}

function isWorking(state) {
    return ["planning", "processing", "retrieving", "reviewing", "correcting"].indexOf(state) >= 0
}

function displayState(state, phase, participating) {
    // Pause pending participants, never uninvolved rooms or finished deliveries.
    if (phase === "paused" && participating && (state === "idle" || isWorking(state)))
        return "paused"
    return state || "idle"
}
