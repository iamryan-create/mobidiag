import QtQuick
import "."

Rectangle {
    id: root
    property string text: ""
    property bool shown: false
    z: 100
    visible: opacity > 0 && text
    opacity: 0
    color: Theme.dark ? "#e8eeee" : "#1a2325"
    radius: 8
    width: label.implicitWidth + 18
    height: 27
    anchors.horizontalCenter: parent.horizontalCenter
    anchors.top: parent.bottom
    anchors.topMargin: 8
    Label { id: label; anchors.centerIn: parent; text: root.text; font.pixelSize: Theme.tiny; color: Theme.dark ? "#10181a" : "#f3f6f6" }
    states: State { when: root.shown; PropertyChanges { target: root; opacity: 1 } }
    transitions: Transition { SequentialAnimation { PauseAnimation { duration: 450 } NumberAnimation { property: "opacity"; duration: Theme.quick } } }
}
