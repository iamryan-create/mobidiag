import QtQuick
import "."

// The sound as bars. With "editable" the two handles choose the part to keep.
Item {
    id: root
    property var levels: []
    property real seconds: 0
    property real start: 0
    property real end: 0
    property real position: -1
    property bool editable: false
    property color ink: Theme.accent
    signal trimmed(real start, real end)
    readonly property real step: levels.length ? width / levels.length : 1
    function toX(time) { return seconds > 0 ? width * time / seconds : 0 }

    Repeater {
        model: root.levels
        Rectangle {
            required property real modelData
            required property int index
            readonly property real time: root.seconds * (index + 0.5) / Math.max(1, root.levels.length)
            readonly property bool kept: !root.editable || (time >= root.start && time <= root.end)
            readonly property bool played: root.position >= 0 && time >= root.start && time <= root.position
            x: index * root.step
            width: Math.max(1, root.step - (root.step > 3 ? 1.5 : 0.5))
            height: Math.max(2, modelData * root.height)
            y: (root.height - height) / 2
            radius: width / 2
            color: played ? Theme.ink : root.ink
            opacity: kept ? 1 : 0.22
        }
    }

    component Handle: Item {
        id: handle
        property bool first: true
        readonly property real time: first ? root.start : root.end
        visible: root.editable && root.seconds > 0
        x: root.toX(time) - width / 2
        width: 22
        height: root.height
        activeFocusOnTab: visible
        Accessible.role: Accessible.Slider
        Accessible.name: first ? "Start" : "End"
        function move(to) {
            if (first) root.trimmed(Math.min(to, root.end - 0.5), root.end)
            else root.trimmed(root.start, Math.max(to, root.start + 0.5))
        }
        Keys.onLeftPressed: move(time - 0.1)
        Keys.onRightPressed: move(time + 0.1)
        Rectangle {
            anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; bottom: parent.bottom; margins: -5 }
            width: 3; radius: 1.5
            color: Theme.ink
        }
        Rectangle {
            anchors.centerIn: parent
            width: 12; height: 26; radius: 6
            color: Theme.ink
            border.width: handle.activeFocus && Theme.keyboard ? 2 : 0
            border.color: Theme.accent
            Rectangle { anchors.centerIn: parent; width: 2; height: 10; radius: 1; color: Theme.dark ? "#10181a" : "#ffffff" }
        }
        HoverHandler { cursorShape: Qt.SizeHorCursor }
        DragHandler {
            target: null
            xAxis.enabled: true
            yAxis.enabled: false
            property real from: 0
            onActiveChanged: if (active) from = handle.time
            onActiveTranslationChanged: if (active) handle.move(from + activeTranslation.x / root.width * root.seconds)
        }
    }
    Handle { first: true }
    Handle { first: false }
    Rectangle {
        visible: root.position >= 0
        x: root.toX(root.position)
        y: -4; width: 2; height: root.height + 8; radius: 1
        color: Theme.ink
    }
}
