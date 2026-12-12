.pragma library

// Escape every user-controlled string before inserting our own fixed markup.
// No HTML passthrough, resource URLs, active links, or executable code.
function escapeText(value) {
    return value.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
}

function inline(value) {
    return escapeText(value).replace(/\$([^$\n]+)\$/g, function(_,expr) {
        return expr.replace(/\^\{?(-?\d+)\}?/g,"<sup>$1</sup>").replace(/_\{?(\d+)\}?/g,"<sub>$1</sub>")
    }).replace(/\*\*([^*]+)\*\*|`([^`]+)`/g,
        function(match,bold,code) {
            return code ? '<code style="color:#82e7ff">'+code+'</code>' : '<b>'+bold+'</b>'
        })
}

function render(value) {
    let lines = value.replace(/\r/g,"").split("\n"), out = [], fence = ""
    for (let i=0; i<lines.length; i++) {
        let line=lines[i], marker=line.match(/^\s*(\x60{3,}|~{3,})/)
        if (fence) {
            if (marker && marker[1].startsWith(fence)) {
                out.push("</code></p>")
                fence=""
            } else {
                out.push(escapeText(line).replace(/^ +/, s=>"&nbsp;".repeat(s.length))+"<br/>")
            }
        } else if (marker) {
            fence=marker[1]
            out.push('<p style="background-color:#080e20;color:#8de7ff"><code>')
        } else if (/^#{1,6} /.test(line)) {
            out.push('<p style="color:#c4b6ff;font-size:16px"><b>'+inline(line.replace(/^#+ /,""))+'</b></p>')
        } else if (/^\s*\|/.test(line) && i+1<lines.length && /^\s*\|[\s:|-]+$/.test(lines[i+1])) {
            let start=i
            out.push('<table width="100%" cellspacing="1" cellpadding="4">')
            while (i<lines.length && /^\s*\|/.test(lines[i])) {
                if (i!==start+1) {
                    let columns=lines[i].trim().replace(/^\||\|$/g,"").split("|")
                    out.push("<tr>")
                    for (let cell of columns) {
                        let text=inline(cell.trim())
                        out.push(i===start ? '<td bgcolor="#332c5a"><b>'+text+'</b></td>' :
                                             '<td bgcolor="#172541">'+text+'</td>')
                    }
                    out.push("</tr>")
                }
                i++
            }
            i--
            out.push("</table>")
        } else if (/^\s*\|/.test(line)) {
            if (!/^[\s:|-]+$/.test(line))
                out.push('<code style="color:#afdcff">'+inline(line)+'</code><br/>')
        } else {
            out.push(inline(line.replace(/^\s*[-*+] /,"• "))+"<br/>")
        }
    }
    if (fence) out.push("</code></p>")
    return out.join("")
}
