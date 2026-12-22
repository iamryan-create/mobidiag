import QtQuick
import Mobidiag
import "."

// A controller that shows what is pressed. With `page` it follows the real one.
Item {
    id: root
    property string figure: "generic"
    property var page: null
    readonly property var pressed: page ? page.pressed : []
    readonly property var sticks: page ? page.sticks : ({})
    readonly property real ratio: body.ratio

    PadFigure {
        anchors.fill: parent
        part: "shoulders"
        figure: root.figure
        accent: Theme.accent
        pressure: root.page ? root.page.pressure : ({})
    }
    PadFigure { id: body; anchors.fill: parent; part: "body"; figure: root.figure }
    Repeater {
        model: root.page ? body.controls : []
        Rectangle {
            required property var modelData
            readonly property bool down: root.pressed.indexOf(modelData.name) >= 0
            x: modelData.x; y: modelData.y
            width: modelData.w; height: modelData.h
            radius: Math.min(modelData.r, width / 2, height / 2)
            rotation: modelData.angle
            color: Theme.accent
            opacity: down ? 0.86 : 0
            Behavior on opacity { enabled: Theme.motion; NumberAnimation { duration: 90 } }
            Rectangle {
                anchors { fill: parent; margins: -4 }
                radius: parent.radius + 4
                color: "transparent"
                border { width: 2; color: Theme.accent }
                opacity: 0.5
            }
        }
    }
    Repeater {
        model: Object.keys(body.sticks)
        Item {
            id: stick
            required property string modelData
            readonly property var place: body.sticks[modelData] || { x: 0, y: 0, r: 0 }
            readonly property var at: root.sticks[modelData] || [0, 0]
            readonly property bool down: root.pressed.indexOf(modelData === "left" ? "l3" : "r3") >= 0
            readonly property real travel: place.r * 0.42
            x: place.x + at[0] * travel
            y: place.y + at[1] * travel
            PadFigure {
                part: "stick"
                figure: root.figure
                width: stick.place.r * 2.3; height: width
                anchors.centerIn: parent
                scale: stick.down ? 0.9 : 1
            }
            Rectangle {
                anchors.centerIn: parent
                width: stick.place.r * 2; height: width; radius: width / 2
                color: "transparent"
                border { width: 3; color: Theme.accent }
                visible: stick.down
            }
        }
    }
}
