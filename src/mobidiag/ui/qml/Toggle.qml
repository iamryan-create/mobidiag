import QtQuick
import "."

Press {
    id: root
    property bool checked: false
    signal toggled(bool value)
    implicitWidth: 44
    implicitHeight: 26
    onClicked: toggled(!checked)
    Accessible.role: Accessible.CheckBox
    Accessible.checked: checked
    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: root.checked ? Theme.accent : Theme.dark ? Qt.rgba(1, 1, 1, 0.16) : Qt.rgba(0, 0, 0, 0.16)
        Behavior on color { ColorAnimation { duration: Theme.quick } }
    }
    Rectangle {
        y: 3
        x: root.checked ? parent.width - width - 3 : 3
        width: root.down ? 24 : 20
        height: 20
        radius: 10
        color: root.checked ? Theme.accentInk : "#ffffff"
        Behavior on x { NumberAnimation { duration: Theme.normal; easing.type: Easing.OutBack; easing.overshoot: 0.8 } }
        Behavior on width { NumberAnimation { duration: Theme.quick } }
    }
}
