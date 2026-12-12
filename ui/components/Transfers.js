.pragma library
function tracker() { return {job: "", seen: {}} }
function consume(cursor, state, enabled) {
    var events = state.timeline || [], fresh = [], changed = cursor.job !== state.id
    if (changed) { cursor.job = state.id; cursor.seen = {} }
    events.forEach(function(e) {
        if (!cursor.seen[e.key]) fresh.push(e)
        cursor.seen[e.key] = true
    })
    if (changed || !enabled || state.status !== "running") return null
    var latest = null
    fresh.forEach(function(e) {
        var p = e.payload || {}, from = "", to = ""
        if (e.event === "inference.started") {
            var child = (state.tasks || []).filter(function(c) { return c.execution.id + ":quality" === e.source })[0]
            if (!child || !child.quality) return
            var specialist = child.quality.agent.split(".")[0]
            if (p.phase === "review" && p.version >= 1) { from = specialist; to = "quality" }
            if (p.phase === "draft" && p.version > 1) { from = "quality"; to = specialist }
        }
        if (e.event === "task.created") {
            to = (p.agent || "").split(".")[0]
            ;(p.depends_on || []).forEach(function(step) {
                var approved = events.some(function(r) { return r.event === "task.reviewed" && r.payload.step === step })
                var source = events.filter(function(r) { return r.event === "task.created" && r.payload.step === step })[0]
                if (approved && source) from = source.payload.agent.split(".")[0]
            })
        }
        if (from && to && from !== to) latest = {from: from, to: to, key: e.key}
    })
    return latest
}
