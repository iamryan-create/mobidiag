import QtQuick
import ".."

Item {
    id: root
    property bool active: false
    readonly property var device: app.device
    readonly property var live: app.live
    readonly property var reading: live.samples.length ? live.samples[live.samples.length - 1] : null
    onActiveChanged: if (!active) { live.stopBattery(); live.stopTest() }

    // The longer sections go to the shorter column.
    readonly property var columns: {
        const sides = [[], []], heights = [0, 0]
        for (const section of device.sections || []) {
            const side = heights[0] <= heights[1] ? 0 : 1
            sides[side].push(section)
            heights[side] += section.rows.length + 2.2
        }
        return sides
    }

    ScrollPage {
        anchors.fill: parent
        visible: root.device.ready === true && root.visible

        Pane {
            width: parent.width
            title: root.device.verdict || "Checks"
            visible: (root.device.checks || []).length > 0
            spacing: 0
            Grid {
                id: checks
                width: parent.width
                columns: width > 640 ? 2 : 1
                columnSpacing: 32
                Repeater {
                    model: root.device.checks || []
                    StatusLine {
                        required property var modelData
                        check: modelData
                        width: (checks.width - (checks.columns - 1) * checks.columnSpacing) / checks.columns
                    }
                }
            }
        }

        Pane {
            width: parent.width
            visible: !!root.device.battery
            title: "Battery, live"
            icon: "activity"
            corner: Button {
                text: root.live.watching ? "Stop" : "Start"
                icon: root.live.watching ? "square" : "play"
                onClicked: root.live.watching ? root.live.stopBattery() : root.live.startBattery()
            }
            Label {
                width: parent.width
                wrapMode: Text.Wrap
                color: Theme.ink2
                visible: !root.live.samples.length || root.live.batteryError
                text: root.live.batteryError || (root.live.watching ? "Waiting for the first reading…"
                    : "Watch the power that goes into or out of the battery. It tells a weak cable or charger from a good one: try another and compare.")
            }
            Row {
                visible: root.reading !== null
                spacing: 34
                component Reading: Column {
                    property string value: ""
                    property string text: ""
                    visible: value
                    Label { text: parent.value; font.pixelSize: 20; font.weight: Font.Medium }
                    Label { text: parent.text; color: Theme.ink3; font.pixelSize: Theme.tiny }
                }
                Reading { value: root.reading && root.reading.watts !== null ? root.reading.watts.toFixed(2) + " W" : ""; text: root.reading && root.reading.watts < 0 ? "Leaving the battery" : "Into the battery" }
                Reading { value: root.reading && root.reading.voltage ? root.reading.voltage.toFixed(2) + " V" : ""; text: "Voltage" }
                Reading { value: root.reading && root.reading.current !== null ? root.reading.current + " mA" : ""; text: "Current" }
                Reading { value: root.reading && root.reading.temperature !== null ? root.reading.temperature.toFixed(1) + " °C" : ""; text: "Temperature" }
                Reading { value: root.reading && root.reading.level !== null ? root.reading.level + "%" : ""; text: "Level" }
            }
            LineChart {
                width: parent.width
                height: 190
                visible: root.live.samples.length > 1
                samples: root.live.samples
            }
        }

        Pane {
            width: parent.width
            visible: root.device.can !== undefined && root.device.can.touchTest
            title: "Touchscreen and buttons"
            icon: "pointer"
            corner: Button {
                text: root.live.testing ? "Finish" : "Start test"
                icon: root.live.testing ? "check" : "play"
                onClicked: root.live.testing ? root.live.stopTest() : root.live.startTest()
            }
            Row {
                id: test
                width: parent.width
                spacing: 26
                readonly property bool begun: root.live.testing || root.live.cells.length > 0
                Rectangle {
                    id: pad
                    visible: test.begun && root.live.hasTouch
                    width: 150; height: 300
                    radius: 14
                    color: Theme.well
                    border.color: Theme.hairline
                    Grid {
                        id: cells
                        anchors.fill: parent
                        anchors.margins: 6
                        columns: root.live.columns
                        rows: root.live.rows
                        Repeater {
                            model: root.live.columns * root.live.rows
                            Item {
                                id: cell
                                required property int index
                                width: cells.width / root.live.columns
                                height: cells.height / root.live.rows
                                readonly property bool hit: root.live.cells.indexOf(index) >= 0
                                Rectangle {
                                    anchors { fill: parent; margins: 1 }
                                    radius: 3
                                    color: cell.hit ? Theme.accent : Theme.hover
                                    Behavior on color { ColorAnimation { duration: Theme.quick } }
                                }
                            }
                        }
                    }
                    Rectangle {
                        id: finger
                        width: 22; height: 22; radius: 11
                        color: "transparent"
                        border.width: 3
                        border.color: Theme.ink
                        visible: root.live.testing && moved
                        property bool moved: false
                        Connections {
                            target: root.live
                            function onTouched(x, y, fingers) {
                                finger.moved = true
                                finger.x = 6 + x * cells.width - 11
                                finger.y = 6 + y * cells.height - 11
                            }
                        }
                    }
                }
                Column {
                    width: parent.width - (pad.visible ? pad.width + test.spacing : 0)
                    spacing: 14
                    Label {
                        width: parent.width
                        wrapMode: Text.Wrap
                        color: Theme.ink2
                        text: !test.begun ? "Slide a finger over the whole phone screen and press its buttons: each part that answers is marked here. A spot that stays empty may be dead."
                            : root.live.testing ? "Cover the whole screen with your finger, then press each button once. Taps still reach the apps on the phone, so open something harmless first, such as the calculator."
                            : "Test finished."
                    }
                    Label { visible: test.begun && root.live.hasTouch; text: Math.round(root.live.coverage * 100) + "% of the screen answered"; font.pixelSize: 20; font.weight: Font.Medium }
                    Flow {
                        width: parent.width
                        spacing: 8
                        visible: test.begun
                        Repeater {
                            model: root.live.buttons
                            Rectangle {
                                id: key
                                required property var modelData
                                width: keyRow.implicitWidth + 24; height: 32; radius: 16
                                color: modelData.down ? Theme.accent : Theme.well
                                border.color: Theme.hairline
                                Row {
                                    id: keyRow
                                    anchors.centerIn: parent
                                    spacing: 7
                                    Icon { name: key.modelData.pressed ? "circle-check" : "circle-dashed"; size: 15; color: key.modelData.down ? Theme.accentInk : key.modelData.pressed ? Theme.good : Theme.ink3; anchors.verticalCenter: parent.verticalCenter }
                                    Label { text: key.modelData.name; font.pixelSize: Theme.small; color: key.modelData.down ? Theme.accentInk : Theme.ink }
                                }
                            }
                        }
                    }
                }
            }
        }

        Row {
            id: details
            width: parent.width
            spacing: 18
            Repeater {
                model: 2
                Column {
                    id: side
                    required property int index
                    width: (details.width - details.spacing) / 2
                    spacing: 18
                    Repeater {
                        model: root.columns[side.index]
                        Pane {
                            id: section
                            required property var modelData
                            property bool hidden: modelData.private
                            width: side.width
                            title: modelData.name
                            icon: modelData.icon
                            spacing: 0
                            corner: IconButton {
                                visible: section.modelData.private
                                icon: section.hidden ? "eye" : "eye-off"
                                label: section.hidden ? "Show" : "Hide"
                                onClicked: section.hidden = !section.hidden
                            }
                            Rows { width: parent.width; rows: section.modelData.rows; hidden: section.hidden }
                        }
                    }
                }
            }
        }
    }
    NeedsDevice {}
}
