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
    readonly property var fingers: page ? page.trackpads : ({})
    readonly property real ratio: body.ratio
    readonly property string credit: body.credit

    PadFigure {
        anchors.fill: parent
        // Behind a drawing, which hides their lower part, and in front of a photo.
        z: photos && body.pictured ? 1 : 0
        part: "shoulders"
        figure: root.figure
        photos: app.prefs.photos
        accent: Theme.accent
        pressure: root.page ? root.page.pressure : ({})
    }
    PadFigure { id: body; anchors.fill: parent; part: "body"; figure: root.figure; photos: app.prefs.photos }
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
                // On a photo the ring must stand out from a controller as dark, or as light, as the accent.
                border { width: 2; color: body.pictured ? Theme.accentInk : Theme.accent }
                opacity: body.pictured ? 0.9 : 0.5
            }
        }
    }
    // Where a finger is on a trackpad.
    Repeater {
        model: root.page ? body.trackpads : []
        Item {
            id: surface
            required property var modelData
            readonly property var at: root.fingers[modelData.name] || []
            x: modelData.x; y: modelData.y
            width: modelData.w; height: modelData.h
            rotation: modelData.angle
            Rectangle {
                visible: surface.at.length === 2
                width: Math.max(12, surface.width * 0.2); height: width; radius: width / 2
                x: visible ? (surface.at[0] + 1) / 2 * (surface.width - width) : 0
                y: visible ? (surface.at[1] + 1) / 2 * (surface.height - height) : 0
                color: Theme.accent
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
                side: stick.modelData
                figure: root.figure
                photos: app.prefs.photos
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
