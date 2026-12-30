import QtQuick
import "."

// One of several filters, of which one is on.
Press {
    id: root
    property string text: ""
    property bool on: false
    width: words.implicitWidth + 22
    height: 28
    focusRadius: 14
    label: text
    Accessible.role: Accessible.RadioButton
    Accessible.checked: on
    Rectangle { anchors.fill: parent; radius: 14; color: root.on ? Theme.accent : root.hovered ? Theme.hover : Theme.well }
    Label { id: words; anchors.centerIn: parent; text: root.text; font.pixelSize: Theme.tiny; font.weight: Font.Medium; color: root.on ? Theme.accentInk : Theme.ink2 }
}
