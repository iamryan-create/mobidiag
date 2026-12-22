import QtQuick
import "."

// The running operation, or a passing message, in one drop of glass at the bottom.
Item {
    id: root
    property var messages: []
    readonly property var message: messages.length ? messages[0] : null
    readonly property bool busy: app.activity.running
    readonly property bool shown: busy || message !== null
    height: 60

    function show(kind, text) {
        // A newer message replaces the one on screen: nobody wants to wait for a queue.
        messages = [{ kind: kind, text: text }]
        timer.interval = Math.min(9000, 2600 + text.length * 45)
        timer.restart()
    }
    Timer { id: timer; onTriggered: root.messages = [] }

    Column {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        spacing: 10
        GlassBar {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: root.message !== null
            width: note.width + 40
            height: Math.max(44, noteText.height + 22)
            radius: 22
            tint: Theme.sheetTint
            Row {
                id: note
                anchors.centerIn: parent
                spacing: 10
                Icon {
                    visible: root.message && root.message.kind !== "neutral"
                    name: root.message ? Theme.statusIcon(root.message.kind) : ""
                    color: root.message ? Theme.status(root.message.kind) : Theme.ink
                    anchors.verticalCenter: parent.verticalCenter
                }
                Label {
                    id: noteText
                    width: Math.min(implicitWidth, root.width - 120, 620)
                    text: root.message ? root.message.text : ""
                    wrapMode: Text.Wrap
                    Accessible.role: Accessible.AlertMessage
                    Accessible.name: text
                }
            }
            TapHandler { onTapped: root.messages = [] }
        }
        GlassBar {
            id: task
            anchors.horizontalCenter: parent.horizontalCenter
            visible: root.busy
            width: Math.min(root.width - 40, 430)
            height: 64
            radius: 32
            tint: Theme.sheetTint
            Rectangle {
                id: badge
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                width: 40; height: 40; radius: 20
                color: Theme.dark ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(0, 0, 0, 0.06)
                Icon { anchors.centerIn: parent; name: app.activity.icon; color: Theme.accent }
            }
            Column {
                anchors { left: badge.right; leftMargin: 12; right: stop.visible ? stop.left : parent.right; rightMargin: stop.visible ? 8 : 24; verticalCenter: parent.verticalCenter }
                spacing: 5
                Item {
                    width: parent.width
                    height: title.height
                    Label { id: title; width: parent.width - amount.width - 10; text: app.activity.title; font.weight: Font.Medium }
                    Label {
                        id: amount
                        anchors.right: parent.right
                        anchors.baseline: title.baseline
                        text: app.activity.progress >= 0 ? Math.floor(app.activity.progress * 100) + "%" : ""
                        color: Theme.ink2
                        font.pixelSize: Theme.small
                    }
                }
                Item {
                    width: parent.width
                    height: 5
                    Meter { anchors.fill: parent; value: app.activity.progress; visible: app.activity.progress >= 0 }
                    Rectangle {
                        id: lane
                        anchors.fill: parent
                        radius: 2.5
                        clip: true
                        visible: app.activity.progress < 0
                        color: Theme.hover
                        Rectangle {
                            width: parent.width * 0.3; height: parent.height; radius: 2.5; color: Theme.accent
                            NumberAnimation on x { running: root.busy && app.activity.progress < 0; loops: Animation.Infinite; from: -lane.width * 0.3; to: lane.width; duration: 1300; easing.type: Easing.InOutSine }
                        }
                    }
                }
                Label { visible: text; width: parent.width; text: app.activity.message; color: Theme.ink3; font.pixelSize: Theme.tiny }
            }
            IconButton {
                id: stop
                visible: app.activity.cancellable
                anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                icon: "x"
                label: "Stop"
                onClicked: app.activity.cancel()
            }
        }
    }
}
