import QtQuick
import QtQuick.Window
import ".."

Item {
    id: root
    property bool active: false
    readonly property var device: app.device
    readonly property var battery: device.battery || null

    ScrollPage {
        id: page
        anchors.fill: parent
        visible: root.device.ready === true && root.visible

        Item {
            id: main
            width: parent.width
            height: Math.max(figure.height, facts.height)
            readonly property real figureWidth: Math.max(190, Math.min(330, width * 0.34))

            Item {
                id: figure
                width: main.figureWidth
                height: 560
                PhoneView {
                    id: phone
                    width: parent.width
                    height: Math.min(470, width * 2.1)
                }
                Column {
                    anchors { top: phone.bottom; topMargin: 22; horizontalCenter: parent.horizontalCenter }
                    spacing: 12
                    Row {
                        id: swatches
                        anchors.horizontalCenter: parent.horizontalCenter
                        visible: app.colors.length > 1
                        spacing: 4
                        Repeater {
                            model: app.colors
                            Press {
                                id: swatch
                                required property var modelData
                                width: 26; height: 26
                                label: modelData.name
                                onClicked: app.pickColor(modelData.value)
                                Rectangle {
                                    anchors.centerIn: parent
                                    width: 18; height: 18; radius: 9
                                    color: swatch.modelData.value
                                    border.width: 1
                                    border.color: Theme.dark ? Qt.rgba(1, 1, 1, 0.35) : Qt.rgba(0, 0, 0, 0.22)
                                }
                                Rectangle {
                                    anchors.fill: parent
                                    radius: 13
                                    color: "transparent"
                                    border.width: 2
                                    border.color: Theme.accent
                                    visible: Qt.colorEqual(app.bodyColor, swatch.modelData.value)
                                }
                                Tip { text: swatch.modelData.name; shown: swatch.hovered }
                            }
                        }
                    }
                    Label {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: Math.min(implicitWidth, main.figureWidth)
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                        text: [app.shapeNote, app.photoCredit].filter(t => t).join("\n")
                        color: Theme.ink2
                        font.pixelSize: Theme.tiny
                    }
                }
            }

            Column {
                id: facts
                anchors { left: figure.right; leftMargin: 36; right: parent.right }
                spacing: 16

                Column {
                    width: parent.width
                    spacing: 4
                    Label {
                        width: parent.width
                        text: root.device.title || ""
                        strong: true
                        font.pixelSize: Theme.title
                        font.letterSpacing: -0.6
                        wrapMode: Text.Wrap
                        lineHeight: 1.05
                    }
                    Label { width: parent.width; text: [root.device.name, root.device.os].filter(t => t).join("  ·  "); color: Theme.ink2 }
                    Item { width: 1; height: 6 }
                    Press {
                        visible: !!root.device.verdict
                        width: verdict.implicitWidth + 28
                        height: 34
                        label: root.device.verdict + ". Open Diagnosis"
                        onClicked: root.Window.window.open("diagnosis")
                        Rectangle {
                            anchors.fill: parent
                            radius: 17
                            readonly property color tone: Theme.status(root.device.status)
                            color: Qt.rgba(tone.r, tone.g, tone.b, parent.hovered ? 0.26 : 0.17)
                        }
                        Row {
                            id: verdict
                            anchors.centerIn: parent
                            spacing: 8
                            Icon { name: Theme.statusIcon(root.device.status); color: Theme.status(root.device.status); size: 16; anchors.verticalCenter: parent.verticalCenter }
                            Label { text: root.device.verdict || ""; font.weight: Font.Medium }
                            Icon { name: "chevron-right"; size: 14; color: Theme.ink3; anchors.verticalCenter: parent.verticalCenter }
                        }
                    }
                }

                Pane {
                    width: parent.width
                    visible: root.battery !== null
                    title: "Battery"
                    icon: root.battery && root.battery.charging ? "battery-charging" : "battery"
                    corner: Label {
                        text: !root.battery ? "" : [root.battery.power, root.battery.watts ? Math.abs(root.battery.watts).toFixed(1) + " W" : ""].filter(t => t).join("  ·  ")
                        color: Theme.ink2
                        font.pixelSize: Theme.small
                    }
                    Column {
                        width: parent.width
                        spacing: 8
                        visible: root.battery !== null && root.battery.capacity >= 0
                        Label {
                            width: parent.width
                            wrapMode: Text.Wrap
                            text: root.battery ? "Holds " + Math.round(root.battery.capacity) + "% of its original charge" + (root.battery.estimated ? " (estimated)" : "") : ""
                        }
                        Meter {
                            width: parent.width
                            value: root.battery ? root.battery.capacity / 100 : 0
                            fill: !root.battery || root.battery.capacity >= 80 ? Theme.good : root.battery.capacity >= 70 ? Theme.warning : Theme.critical
                        }
                    }
                    Grid {
                        id: figures
                        width: parent.width
                        columns: Math.max(2, Math.floor(width / 150))
                        rowSpacing: 12
                        Repeater {
                            model: root.battery ? root.battery.facts : []
                            Column {
                                required property var modelData
                                width: figures.width / figures.columns
                                spacing: 1
                                Label { width: parent.width; text: modelData.value; font.weight: Font.Medium }
                                Label { width: parent.width; text: modelData.label; color: Theme.ink3; font.pixelSize: Theme.tiny }
                            }
                        }
                    }
                }

                Pane {
                    width: parent.width
                    visible: !!root.device.storage
                    title: "Storage"
                    icon: "hard-drive"
                    corner: Label {
                        text: root.device.storage ? root.device.storage.used + " of " + root.device.storage.total + " used" : ""
                        color: Theme.ink2
                        font.pixelSize: Theme.small
                    }
                    StorageBar { width: parent.width; storage: root.device.storage || null }
                    Label {
                        visible: text
                        width: parent.width
                        wrapMode: Text.Wrap
                        color: Theme.ink3
                        font.pixelSize: Theme.small
                        text: root.device.storage && root.device.storage.purgeable
                            ? root.device.storage.purgeable + " more can be freed by the system when it is needed." : ""
                    }
                    Column {
                        visible: !!root.device.memory
                        width: parent.width
                        spacing: 7
                        Item {
                            width: parent.width; height: 18
                            Label { text: "Memory"; color: Theme.ink2; font.pixelSize: Theme.small }
                            Label { anchors.right: parent.right; font.pixelSize: Theme.small; text: root.device.memory ? root.device.memory.available + " free of " + root.device.memory.total : ""; color: Theme.ink2 }
                        }
                        Meter { width: parent.width; height: 6; value: root.device.memory ? root.device.memory.percent / 100 : 0 }
                    }
                }

                Pane {
                    width: parent.width
                    spacing: 0
                    Rows { width: parent.width; rows: root.device.facts || [] }
                }

                Flow {
                    width: parent.width
                    spacing: 8
                    Button { text: "Restart"; icon: "rotate-cw"; enabled: !app.activity.running; onClicked: ask.show("restart") }
                    Button { text: "Shut down"; icon: "power"; enabled: !app.activity.running; onClicked: ask.show("shutdown") }
                    Button { text: "Recovery mode"; icon: "life-buoy"; enabled: !app.activity.running; onClicked: ask.show("recovery") }
                }
            }
        }
    }

    Sheet {
        id: ask
        property string action: ""
        readonly property var texts: ({
            restart: ["Restart " + (root.device.title || "") + "?", "Unsaved work in open apps may be lost.", "Restart"],
            shutdown: ["Shut down " + (root.device.title || "") + "?", "While the cable is connected, an iPhone may start again by itself to charge.", "Shut down"],
            recovery: ["Start recovery mode?", root.device.platform === "ios"
                ? "The iPhone shows a cable until it is told to leave: the Firmware page does that. Nothing is erased."
                : "The phone starts its recovery menu. Nothing is erased unless you choose so there.", "Start recovery mode"]
        })
        function show(what) { action = what; open = true }
        title: action ? texts[action][0] : ""
        text: action ? texts[action][1] : ""
        confirm: action ? texts[action][2] : ""
        onAccepted: app.power(action)
    }
    NeedsDevice {}
}
