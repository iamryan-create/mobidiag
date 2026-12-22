import QtQuick
import "."

Press {
    id: root
    property string icon: ""
    property int size: 18
    property color color: Theme.ink2
    property bool spinning: false
    implicitWidth: 34
    implicitHeight: 34
    opacity: enabled ? 1 : 0.4
    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: Theme.hover
        opacity: root.hovered || root.down ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.quick } }
    }
    Icon {
        id: picture
        anchors.centerIn: parent
        name: root.icon
        size: root.size
        color: root.hovered ? Theme.ink : root.color
        RotationAnimation on rotation {
            running: root.spinning && Theme.motion
            from: 0; to: 360; duration: 1000
            loops: Animation.Infinite
            onRunningChanged: if (!running) picture.rotation = 0
        }
    }
    Tip { text: root.label; shown: root.hovered }
}
