import QtQuick
import "."

// Said in place of content: what is missing and what to do about it.
Column {
    id: root
    property string icon: "info"
    property string title: ""
    property string text: ""
    property string action: ""
    signal acted()
    spacing: 8
    width: Math.min(parent ? parent.width : 420, 420)
    Icon { name: root.icon; size: 30; color: Theme.ink3; anchors.horizontalCenter: parent.horizontalCenter }
    Label { text: root.title; strong: true; font.pixelSize: 17; width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap }
    Label { visible: root.text; text: root.text; color: Theme.ink2; width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap }
    Item { width: 1; height: 4; visible: root.action }
    Button { visible: root.action; text: root.action; anchors.horizontalCenter: parent.horizontalCenter; onClicked: root.acted() }
}
