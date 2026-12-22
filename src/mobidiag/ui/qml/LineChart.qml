import QtQuick
import QtQuick.Shapes
import "."

// One measure over the last minutes, newest on the right, with a readout under the pointer.
Item {
    id: root
    property var samples: []        // [{ seconds, watts, ... }]
    property string key: "watts"
    property string unit: "W"
    property real span: 120         // seconds shown
    readonly property color line: Theme.series[0]
    readonly property real gutter: 44
    readonly property real foot: 24
    readonly property real plotWidth: width - gutter - 10
    readonly property real plotHeight: height - foot - 8
    readonly property real last: samples.length ? samples[samples.length - 1].seconds : 0
    readonly property var shown: samples.filter(s => s[key] !== null && s[key] !== undefined && s.seconds >= last - span)

    // Zero always on the axis: the distance from it is the point.
    readonly property var range: {
        let low = 0, high = 0
        for (const s of shown) { low = Math.min(low, s[key]); high = Math.max(high, s[key]) }
        if (high - low < 0.5) high = low + 1
        const rough = (high - low) / 4
        const power = Math.pow(10, Math.floor(Math.log10(rough)))
        const step = [1, 2, 5, 10].map(m => m * power).find(s => s >= rough)
        return { low: Math.floor(low / step + 1e-9) * step, high: Math.ceil(high / step - 1e-9) * step, step: step }
    }
    readonly property var ticks: {
        const found = []
        for (let v = range.low; v <= range.high + range.step / 2; v += range.step) found.push(v)
        return found
    }
    function px(seconds) { return gutter + plotWidth * (1 - (last - seconds) / span) }
    function py(value) { return 8 + plotHeight * (1 - (value - range.low) / (range.high - range.low)) }
    readonly property var points: shown.map(s => Qt.point(px(s.seconds), py(s[key])))
    readonly property int near: {
        if (!pointer.hovered || !points.length) return -1
        let best = 0
        for (let i = 1; i < points.length; ++i)
            if (Math.abs(points[i].x - pointer.point.position.x) < Math.abs(points[best].x - pointer.point.position.x)) best = i
        return best
    }

    Repeater {
        model: root.ticks
        Item {
            required property var modelData
            y: root.py(modelData)
            width: root.width
            Rectangle { x: root.gutter; width: root.plotWidth; height: 1; color: Theme.hairline; opacity: Math.abs(modelData) < 1e-6 ? 2 : 1 }
            Label {
                width: root.gutter - 10
                y: -height / 2
                horizontalAlignment: Text.AlignRight
                text: modelData.toFixed(root.range.step < 1 ? 1 : 0)
                color: Theme.ink3
                font.pixelSize: Theme.tiny
            }
        }
    }
    Repeater {
        model: [0, 30, 60, 90, 120]
        Label {
            required property int modelData
            x: Math.max(root.gutter - 4, Math.min(root.width - width, root.px(root.last - modelData) - width / 2))
            y: root.height - 16
            text: modelData === 0 ? "now" : "−" + modelData + " s"
            color: Theme.ink3
            font.pixelSize: Theme.tiny
        }
    }
    Shape {
        anchors.fill: parent
        visible: root.points.length > 1
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeWidth: -1
            fillColor: Qt.rgba(root.line.r, root.line.g, root.line.b, 0.12)
            PathPolyline {
                path: root.points.length > 1
                    ? [Qt.point(root.points[0].x, root.py(0))].concat(root.points, [Qt.point(root.points[root.points.length - 1].x, root.py(0))]) : []
            }
        }
        ShapePath {
            strokeWidth: 2
            strokeColor: root.line
            fillColor: "transparent"
            joinStyle: ShapePath.RoundJoin
            capStyle: ShapePath.RoundCap
            PathPolyline { path: root.points }
        }
    }
    Rectangle {
        visible: root.near >= 0
        x: root.near >= 0 ? root.points[root.near].x : 0
        y: 8; width: 1; height: root.plotHeight
        color: Theme.ink3
    }
    Rectangle {
        readonly property int at: root.near >= 0 ? root.near : root.points.length - 1
        visible: at >= 0
        x: at >= 0 ? root.points[at].x - 5 : 0
        y: at >= 0 ? root.points[at].y - 5 : 0
        width: 10; height: 10; radius: 5
        color: root.line
        border.width: 2
        border.color: Theme.dark ? "#141a1b" : "#ffffff"
    }
    Rectangle {
        visible: root.near >= 0
        readonly property real at: root.near >= 0 ? root.points[root.near].x : 0
        x: at > root.width / 2 ? at - width - 10 : at + 10
        y: 10
        width: readout.implicitWidth + 20; height: 28; radius: 9
        color: Theme.dark ? "#e8eeee" : "#1a2325"
        Label {
            id: readout
            anchors.centerIn: parent
            font.pixelSize: Theme.small
            color: Theme.dark ? "#10181a" : "#f3f6f6"
            text: {
                const s = root.near >= 0 ? root.shown[root.near] : null
                return s ? s[root.key].toFixed(2) + " " + root.unit + ", " + Math.round(root.last - s.seconds) + " s ago" : ""
            }
        }
    }
    HoverHandler { id: pointer }
}
