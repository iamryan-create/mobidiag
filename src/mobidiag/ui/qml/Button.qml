import QtQuick
import "."

// kind: "plain" (tinted), "accent" (the main action) or "danger".
Press {
    id: root
    property string text: ""
    property string icon: ""
    property string kind: "plain"
    label: text
    implicitHeight: 36
    implicitWidth: row.implicitWidth + 28
    opacity: enabled ? 1 : 0.42
    scale: down ? 0.97 : 1
    Behavior on scale { NumberAnimation { duration: Theme.quick } }

    readonly property color ink: kind === "accent" ? Theme.accentInk : kind === "danger" ? (Theme.dark ? "#1b0708" : "#ffffff") : Theme.ink

    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: root.kind === "accent" ? Theme.accent : root.kind === "danger" ? Theme.critical
             : Theme.dark ? Qt.rgba(1, 1, 1, 0.11) : Qt.rgba(0, 0, 0, 0.065)
        border.width: root.kind === "plain" ? 1 : 0
        border.color: Theme.dark ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(1, 1, 1, 0.5)
        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            color: root.kind === "plain" ? Theme.hover : Qt.rgba(1, 1, 1, 0.14)
            opacity: root.hovered ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: Theme.quick } }
        }
    }
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 7
        Icon {
            visible: root.icon
            name: root.icon
            size: 16
            color: root.ink
            anchors.verticalCenter: parent.verticalCenter
        }
        Label {
            visible: root.text
            text: root.text
            color: root.ink
            font.weight: Font.Medium
            anchors.verticalCenter: parent.verticalCenter
        }
    }
}
