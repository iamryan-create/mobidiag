import QtQuick
import "."

// Label and value, one pair a line. A click copies the value.
Column {
    id: root
    property var rows: []
    property real labelWidth: Math.min(128, width * 0.45)
    property bool hidden: false
    Repeater {
        model: root.rows
        Press {
            id: line
            required property var modelData
            required property int index
            width: root.width
            height: Math.max(30, value.implicitHeight + 12)
            focusRadius: 6
            label: modelData.label + ": " + (root.hidden ? "hidden" : modelData.value) + ". Copy"
            enabled: !root.hidden
            onClicked: app.copy(modelData.value)
            Rectangle {
                anchors { fill: parent; leftMargin: -8; rightMargin: -8 }
                radius: 8
                color: Theme.hover
                visible: line.hovered
            }
            Rectangle { width: parent.width; height: 1; color: Theme.hairline; visible: line.index > 0 && !line.hovered }
            Label {
                id: name
                width: root.labelWidth
                y: 6
                text: line.modelData.label
                color: Theme.ink3
                font.pixelSize: Theme.small
                wrapMode: Text.Wrap
            }
            Label {
                id: value
                anchors { left: name.right; leftMargin: 10; right: parent.right }
                y: 6
                text: root.hidden ? "•".repeat(Math.min(16, line.modelData.value.length)) : line.modelData.value
                font.pixelSize: Theme.small
                wrapMode: Text.Wrap
                horizontalAlignment: Text.AlignLeft
            }
        }
    }
}
