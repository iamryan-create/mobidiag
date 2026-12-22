import QtQuick
import "."

// A pane with a heading, as tall as what it holds.
GlassPane {
    id: root
    property string title: ""
    property string icon: ""
    property real padding: 22
    property alias spacing: column.spacing
    property alias corner: corner.data
    default property alias body: column.data
    height: column.y + column.height + padding
    Item {
        id: head
        visible: root.title
        x: root.padding; y: root.padding - 4
        width: parent.width - 2 * root.padding
        height: visible ? 26 : 0
        Icon { id: mark; visible: root.icon; name: root.icon; size: 17; color: Theme.accent; anchors.verticalCenter: parent.verticalCenter }
        Label {
            anchors { left: root.icon ? mark.right : parent.left; leftMargin: root.icon ? 9 : 0; right: corner.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
            text: root.title; strong: true; font.pixelSize: 16
        }
        Row { id: corner; anchors { right: parent.right; verticalCenter: parent.verticalCenter } spacing: 6 }
    }
    Column {
        id: column
        x: root.padding
        y: head.visible ? head.y + head.height + 12 : root.padding
        width: parent.width - 2 * root.padding
        spacing: 12
    }
}
