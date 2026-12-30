import QtQuick
import "."

// A handle on a line, from 0 to 1.
Item {
    id: root
    property real value: 0.5
    property string label: ""
    signal moved(real value)
    implicitHeight: 28
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider
    Accessible.name: label
    Accessible.onIncreaseAction: moved(Math.min(1, value + 0.05))
    Accessible.onDecreaseAction: moved(Math.max(0, value - 0.05))
    Keys.onLeftPressed: moved(Math.max(0, value - 0.02))
    Keys.onRightPressed: moved(Math.min(1, value + 0.02))
    opacity: enabled ? 1 : 0.4
    Rectangle { x: 9; width: parent.width - 18; height: 4; radius: 2; anchors.verticalCenter: parent.verticalCenter; color: Theme.well; border.color: Theme.hairline }
    Rectangle {
        x: root.value * (root.width - width)
        width: 18; height: 18; radius: 9
        anchors.verticalCenter: parent.verticalCenter
        color: Theme.accent
        scale: mouse.pressed ? 1.15 : 1
        Behavior on scale { NumberAnimation { duration: Theme.quick } }
        Rectangle { anchors { fill: parent; margins: -4 } radius: 13; color: "transparent"; border { width: 2; color: Theme.accent } visible: root.activeFocus && Theme.keyboard }
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        preventStealing: true
        function go(x) { root.moved(Math.max(0, Math.min(1, (x - 9) / (width - 18)))) }
        onPressed: event => go(event.x)
        onPositionChanged: event => go(event.x)
    }
}
