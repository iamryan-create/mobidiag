import QtQuick
import QtQuick.Window
import "."

// What to do when there is no usable device: connect one, or answer the question on its screen.
Item {
    id: root
    property bool wanted: app.device.ready !== true
    readonly property var device: app.device
    readonly property bool waiting: device.key !== undefined && !device.ready
    readonly property bool recovering: !waiting && app.recovery.name !== undefined
    visible: wanted && (app.loaded || waiting || patience.elapsed)
    // The first look can take half a minute: an iPhone waits for the answer on its screen.
    Timer { id: patience; property bool elapsed: false; interval: 1200; running: true; onTriggered: elapsed = true }
    anchors.fill: parent

    Loader {
        active: root.visible
        anchors.centerIn: parent
        width: Math.min(parent.width - 56, 520)
        sourceComponent: GlassPane {
            height: body.height + 60
            Column {
                id: body
                anchors.centerIn: parent
                width: parent.width - 72
                spacing: 18
                Icon {
                    name: root.waiting ? "smartphone" : root.recovering ? "life-buoy" : "cable"
                    size: 34
                    color: Theme.accent
                }
                Label {
                    width: parent.width
                    wrapMode: Text.Wrap
                    strong: true
                    font.pixelSize: 22
                    lineHeight: 1.1
                    text: root.waiting ? root.device.stateTitle
                        : root.recovering ? (app.recovery.name || "A device") + " is in " + app.recovery.mode + " mode"
                        : app.loaded ? "Connect a phone with a USB cable" : "Looking for devices…"
                }
                Repeater {
                    model: root.waiting ? root.device.notes
                        : root.recovering ? ["The screen shows a cable or stays black. The Firmware page can restart it or install iOS again."]
                        : ["iPhone, iPad, iPod touch: unlock it and tap “Trust” when it asks.",
                           "Android: turn on USB debugging in the developer options, then accept the question on the phone."].concat(app.problems)
                    Row {
                        id: note
                        required property string modelData
                        width: body.width
                        spacing: 10
                        Icon { y: 1; name: "arrow-right"; size: 16; color: Theme.ink3 }
                        Label { width: note.width - 26; text: note.modelData; wrapMode: Text.Wrap; color: Theme.ink2 }
                    }
                }
                Row {
                    spacing: 10
                    Button { visible: root.recovering; text: "Open Firmware"; icon: "cpu"; kind: "accent"; onClicked: root.Window.window.open("firmware") }
                    Button { text: "Look again"; icon: "refresh-cw"; enabled: !app.loading; onClicked: app.refresh() }
                }
            }
        }
    }
}
