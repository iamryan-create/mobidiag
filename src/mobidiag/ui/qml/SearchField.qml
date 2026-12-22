import QtQuick
import "."

Rectangle {
    id: root
    property alias text: input.text
    property string placeholder: "Search"
    property string icon: "search"
    signal edited(string text)
    implicitHeight: 36
    implicitWidth: 240
    radius: height / 2
    color: Theme.well
    border.width: input.activeFocus ? 2 : 1
    border.color: input.activeFocus ? Theme.accent : Theme.hairline
    function focusInput() { input.forceActiveFocus() }

    Icon { id: glass; x: 13; anchors.verticalCenter: parent.verticalCenter; name: root.icon; size: 16; color: Theme.ink3 }
    TextInput {
        id: input
        anchors { left: glass.right; leftMargin: 8; right: clear.left; rightMargin: 4; verticalCenter: parent.verticalCenter }
        color: Theme.ink
        font.family: Theme.font
        font.pixelSize: Theme.body
        selectionColor: Theme.accent
        selectedTextColor: Theme.accentInk
        selectByMouse: true
        clip: true
        activeFocusOnTab: true
        onTextEdited: root.edited(text)
        Accessible.role: Accessible.EditableText
        Accessible.name: root.placeholder
        Label { text: root.placeholder; color: Theme.ink3; visible: !input.text; width: parent.width; anchors.verticalCenter: parent.verticalCenter }
    }
    IconButton {
        id: clear
        anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
        width: 28; height: 28
        icon: "x"
        size: 14
        label: "Clear"
        visible: input.text
        onClicked: { input.text = ""; root.edited("") }
    }
}
