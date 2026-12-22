import QtQuick
import "."

// Pointer, keyboard and screen reader behaviour shared by everything that can be pressed.
Item {
    id: root
    signal clicked()
    property string label: ""
    property real focusRadius: height / 2
    readonly property bool hovered: hover.hovered && enabled
    readonly property bool down: (tap.pressed || spaceDown) && enabled
    property bool spaceDown: false

    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: label
    Accessible.onPressAction: root.clicked()

    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler {
        id: tap
        gesturePolicy: TapHandler.ReleaseWithinBounds
        onTapped: root.clicked()
    }
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Space || event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            spaceDown = true
            event.accepted = true
        }
    }
    Keys.onReleased: event => {
        if (spaceDown && !event.isAutoRepeat) {
            spaceDown = false
            event.accepted = true
            root.clicked()
        }
    }
    onActiveFocusChanged: if (!activeFocus) spaceDown = false
    Rectangle {
        anchors.fill: parent
        anchors.margins: -3
        radius: root.focusRadius + 3
        visible: root.activeFocus && Theme.keyboard
        color: "transparent"
        border.width: 2
        border.color: Theme.accent
    }
}
