import QtQuick
import "."

Rectangle {
    id: root
    property real value: 0      // 0 to 1
    property color fill: Theme.accent
    implicitHeight: 8
    radius: height / 2
    color: Qt.rgba(fill.r, fill.g, fill.b, Theme.dark ? 0.22 : 0.18)
    Rectangle {
        width: Math.max(parent.height, parent.width * Math.min(1, Math.max(0, root.value)))
        height: parent.height
        radius: parent.radius
        color: root.fill
        visible: root.value > 0
        Behavior on width { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
    }
}
