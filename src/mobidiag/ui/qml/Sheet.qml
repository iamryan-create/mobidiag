import QtQuick
import "."

// A question over the window: what will happen, and a button that says so.
Item {
    id: root
    parent: Theme.overlay
    anchors.fill: parent
    property bool open: false
    property string title: ""
    property string text: ""
    property string confirm: ""
    property string kind: "accent"
    property string typed: ""       // a word to type before going on, for what cannot be undone
    property bool allowed: true
    property real sheetWidth: 460
    default property alias content: extra.data
    signal accepted()
    signal closed()
    z: 50
    visible: opacity > 0
    opacity: open ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: Theme.quick } }
    onOpenChanged: {
        word.text = ""
        if (open) {
            Theme.sheet = root
            forceActiveFocus()
        } else {
            if (Theme.sheet === root) Theme.sheet = null
            closed()
        }
    }
    Keys.onEscapePressed: open = false

    Rectangle { anchors.fill: parent; color: Theme.dark ? "#000000" : "#0c1a1c"; opacity: Theme.dark ? 0.52 : 0.28 }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: root.open = false; onWheel: wheel => wheel.accepted = true }

    GlassBar {
        anchors.centerIn: parent
        width: Math.min(root.width - 60, root.sheetWidth)
        height: Math.min(column.height + 48, root.height - 40)
        radius: 28
        tint: Theme.sheetTint
        frost: 22
        scale: root.open || !Theme.motion ? 1 : 0.96
        Behavior on scale { NumberAnimation { duration: Theme.normal; easing.type: Easing.OutCubic } }
        MouseArea { anchors.fill: parent; hoverEnabled: true }
        Flickable {
            // Scrolls when the window is too low for all of it.
            anchors.fill: parent
            anchors.topMargin: scrolls ? 14 : 0
            anchors.bottomMargin: scrolls ? 14 : 0
            readonly property bool scrolls: column.height + 48 > root.height - 40
            contentHeight: column.height + (scrolls ? 20 : 48)
            interactive: scrolls
            clip: scrolls
            boundsBehavior: Flickable.StopAtBounds
            Column {
                id: column
                x: 26; y: parent.parent.scrolls ? 10 : 24
                width: parent.width - 52
                spacing: 14
                Label { visible: text; text: root.title; strong: true; font.pixelSize: Theme.heading; width: parent.width; wrapMode: Text.Wrap }
                Label { visible: text; text: root.text; color: Theme.ink2; width: parent.width; wrapMode: Text.Wrap }
                Column { id: extra; width: parent.width; spacing: 12; visible: children.length > 0 }
                SearchField {
                    id: word
                    visible: root.typed
                    width: parent.width
                    icon: "pencil"
                    placeholder: "Type " + root.typed + " to continue"
                }
                Row {
                    visible: root.confirm
                    anchors.right: parent.right
                    spacing: 10
                    topPadding: 4
                    Button { text: "Cancel"; onClicked: root.open = false }
                    Button {
                        text: root.confirm
                        kind: root.kind
                        enabled: root.allowed && (!root.typed || word.text === root.typed)
                        onClicked: { root.accepted(); root.open = false }
                    }
                }
            }
        }
    }
}
