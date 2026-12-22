import QtQuick
import "."

// What fills the storage, as one bar in parts, with a legend that carries the numbers.
Column {
    id: root
    property var storage: null
    property int hovered: -1
    spacing: 10
    Item {
        id: track
        width: parent.width
        height: 14
        Rectangle { anchors.fill: parent; radius: 4; color: Theme.dark ? Qt.rgba(1, 1, 1, 0.09) : Qt.rgba(0, 0, 0, 0.07) }
        Row {
            anchors.fill: parent
            spacing: 2
            Repeater {
                model: root.storage ? root.storage.segments : []
                Rectangle {
                    required property var modelData
                    required property int index
                    width: Math.max(3, track.width * modelData.share - 2)
                    height: parent.height
                    radius: 4
                    color: Theme.series[modelData.slot]
                    opacity: root.hovered < 0 || root.hovered === index ? 1 : 0.35
                    Behavior on opacity { NumberAnimation { duration: Theme.quick } }
                    HoverHandler { onHoveredChanged: root.hovered = hovered ? index : -1 }
                }
            }
        }
    }
    Flow {
        width: parent.width
        spacing: 16
        Repeater {
            model: root.storage ? root.storage.segments : []
            Row {
                required property var modelData
                required property int index
                spacing: 6
                opacity: root.hovered < 0 || root.hovered === index ? 1 : 0.45
                HoverHandler { onHoveredChanged: root.hovered = hovered ? index : -1 }
                Rectangle { width: 9; height: 9; radius: 3; color: Theme.series[modelData.slot]; anchors.verticalCenter: parent.verticalCenter }
                Label { text: modelData.label; color: Theme.ink2; font.pixelSize: Theme.small }
                Label { text: modelData.text; font.pixelSize: Theme.small; font.weight: Font.Medium }
            }
        }
    }
}
