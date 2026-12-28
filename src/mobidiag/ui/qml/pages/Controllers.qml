import QtQuick
import Mobidiag
import ".."

Item {
    id: root
    property bool active: false
    readonly property var page: app.controllers
    readonly property var pad: page.pad
    readonly property bool found: pad.key !== undefined
    onActiveChanged: page.active = active
    // A controller that is connected but cannot be read, and what to do about it.
    component Waiting: Row {
        id: waiting
        property var pad: ({})
        spacing: 18
        PadView { id: waitingPicture; figure: waiting.pad.figure || "generic"; width: 92; height: 68; opacity: 0.75 }
        Column {
            width: waiting.width - waitingPicture.width - waiting.spacing
            anchors.verticalCenter: parent.verticalCenter
            spacing: 3
            Label { width: parent.width; text: waiting.pad.name || ""; strong: true }
            Label { width: parent.width; text: waiting.pad.reason || ""; wrapMode: Text.Wrap; color: Theme.ink2 }
        }
    }
    // Never "-0".
    function number(value, digits) { return (Math.round(value * Math.pow(10, digits)) / Math.pow(10, digits) + 0).toFixed(digits) }
    Component.onDestruction: if (root.page) root.page.active = false

    ScrollPage {
        id: scroller
        anchors.fill: parent
        visible: root.found && root.visible

        // More than one: choose which to look at.
        Flow {
            width: parent.width
            spacing: 10
            visible: root.page.pads.length > 1
            Repeater {
                model: root.page.pads
                Press {
                    id: choice
                    required property var modelData
                    readonly property bool chosen: modelData.key === root.page.selected
                    width: choiceRow.width + 26
                    height: 52
                    focusRadius: 18
                    label: modelData.name
                    onClicked: root.page.choose(modelData.key)
                    Rectangle {
                        anchors.fill: parent
                        radius: 18
                        color: choice.chosen ? Theme.chosen : choice.hovered ? Theme.hover : Theme.well
                        border.color: choice.chosen ? Theme.chosenEdge : Theme.hairline
                    }
                    Row {
                        id: choiceRow
                        x: 12
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 10
                        PadView { width: 46; height: 34; figure: choice.modelData.figure; anchors.verticalCenter: parent.verticalCenter }
                        Column {
                            anchors.verticalCenter: parent.verticalCenter
                            Label { text: choice.modelData.name; font.weight: Font.Medium; font.pixelSize: Theme.small }
                            Label { text: choice.modelData.link + (choice.modelData.battery ? "  ·  " + choice.modelData.battery : ""); color: Theme.ink3; font.pixelSize: Theme.tiny }
                        }
                    }
                }
            }
        }

        Repeater {
            model: root.page.unread
            Pane {
                required property var modelData
                width: parent ? parent.width : 0
                Waiting { pad: parent.parent.modelData ?? ({}); width: parent.width }
            }
        }

        Pane {
            width: parent.width
            padding: 24
            Grid {
                id: hero
                width: parent.width
                readonly property bool wide: width > 640
                columns: wide ? 2 : 1
                spacing: 30
                verticalItemAlignment: Grid.AlignVCenter
                PadView {
                    id: view
                    figure: root.pad.figure || "generic"
                    page: root.page
                    width: hero.wide ? Math.min(hero.width * 0.56, 480) : Math.min(hero.width, 440)
                    height: Math.min(width / view.ratio, 330)
                    Label {
                        visible: text
                        anchors { top: parent.bottom; topMargin: 4; horizontalCenter: parent.horizontalCenter }
                        text: view.credit
                        color: Theme.ink3
                        font.pixelSize: Theme.tiny
                    }
                }
                Column {
                    width: hero.wide ? hero.width - view.width - hero.spacing : hero.width
                    spacing: 14
                    Label { text: root.pad.name || ""; strong: true; font.pixelSize: 24; width: parent.width; wrapMode: Text.Wrap; lineHeight: 1.1 }
                    Rows { width: parent.width; rows: root.pad.details || []; labelWidth: 104 }
                    StatusLine {
                        visible: Boolean(root.pad.magnets)
                        width: parent.width
                        check: ({
                            status: "ok",
                            name: (root.pad.magnets || "") + " sticks: no drift from wear",
                            message: "A sensor reads a magnet without touching it, so there is no contact that wears out."
                        })
                    }
                    Flow {
                        width: parent.width
                        spacing: 10
                        Button {
                            text: "Test the sticks"
                            icon: "joystick"
                            kind: "accent"
                            enabled: root.page.live && !root.page.phase
                            onClicked: { root.page.startSticks(); reveal.start() }
                        }
                        Button {
                            visible: root.pad.canRumble === true
                            text: root.page.shaking ? "Vibrating…" : "Vibrate"
                            icon: "vibrate"
                            enabled: !root.page.shaking && !root.page.error
                            onClicked: root.page.shake()
                        }
                    }
                }
            }
            Row {
                visible: root.page.asleep
                width: parent.width
                spacing: 12
                Icon { y: 1; name: "info"; color: Theme.accent }
                Label {
                    width: parent.width - 30
                    text: "Nothing moves? It still works as a mouse. Hold its Menu button (☰) for half a second: it vibrates and becomes a controller. Hold it again to go back."
                    wrapMode: Text.Wrap
                    color: Theme.ink2
                }
            }
            Row {
                visible: root.page.error
                width: parent.width
                spacing: 12
                Icon { y: 9; name: "triangle-alert"; color: Theme.warning }
                Label { width: parent.width - 30 - again.width - 24; topPadding: 8; text: root.page.error; wrapMode: Text.Wrap; color: Theme.ink2 }
                Button { id: again; text: "Try again"; onClicked: root.page.tryAgain() }
            }
        }

        Pane {
            id: sticks
            width: parent.width
            title: "Sticks"
            icon: "joystick"
            visible: Object.keys(root.page.sticks).length > 0
            spacing: 18
            corner: Button {
                visible: root.page.phase === "range"
                text: "Done"
                icon: "check"
                onClicked: root.page.finishSticks()
            }
            Column {
                width: parent.width
                spacing: 9
                visible: root.page.phase
                Label {
                    width: parent.width
                    wrapMode: Text.Wrap
                    strong: true
                    text: root.page.phase === "rest" ? "1 of 2: put the controller down and do not touch it"
                        : "2 of 2: roll the sticks slowly round the rim, two full turns each"
                }
                Meter { width: parent.width; value: root.page.progress }
            }
            Row {
                id: plots
                width: parent.width
                spacing: 30
                readonly property var names: Object.keys(root.page.sticks)
                Repeater {
                    model: plots.names
                    Row {
                        id: one
                        required property string modelData
                        readonly property var at: root.page.sticks[modelData] || [0, 0]
                        width: (plots.width - plots.spacing) / 2
                        spacing: 22
                        StickPlot {
                            id: plot
                            width: Math.min(168, one.width * 0.55); height: width
                            position: one.at
                            reach: root.page.reach[one.modelData] || []
                            center: root.page.centers[one.modelData] || []
                            ink: Theme.ink
                            grid: Theme.dark ? Qt.rgba(1, 1, 1, 0.22) : Qt.rgba(0, 0, 0, 0.2)
                            accent: Theme.accent
                            mark: Theme.warning
                        }
                        Column {
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 2
                            Label { text: one.modelData === "left" ? "Left" : "Right"; color: Theme.ink3; font.pixelSize: Theme.small }
                            Label { text: Math.round(Math.hypot(one.at[0], one.at[1]) * 100) + "%"; font.pixelSize: 26; font.weight: Font.Medium }
                            Label { text: "x " + root.number(one.at[0] * 100, 0) + "   y " + root.number(-one.at[1] * 100, 0); color: Theme.ink2; font.pixelSize: Theme.small }
                        }
                    }
                }
            }
            Label {
                visible: !root.page.phase && !root.page.verdicts.length
                width: parent.width
                wrapMode: Text.Wrap
                color: Theme.ink2
                text: "Let go of the sticks: the dot should stay in the middle. The test measures how far it drifts and whether the stick reaches the edge in every direction."
            }
            Item {
                visible: root.found && !root.pad.sensorKnown && !root.page.phase
                width: parent.width
                height: magnetTexts.height
                Column {
                    id: magnetTexts
                    width: parent.width - magnetSwitch.width - 20
                    spacing: 2
                    Label { width: parent.width; text: "Hall effect or TMR sticks"; font.weight: Font.Medium }
                    Label {
                        width: parent.width
                        wrapMode: Text.Wrap
                        color: Theme.ink3
                        font.pixelSize: Theme.small
                        text: "The system cannot tell which sensors a stick has. Turn this on if yours are magnetic: the test then knows that they cannot wear."
                    }
                }
                Toggle {
                    id: magnetSwitch
                    anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                    label: "Hall effect or TMR sticks"
                    checked: Boolean(root.pad.magnets)
                    onToggled: value => root.page.setMagnetic(value)
                }
            }
            Grid {
                id: verdicts
                visible: root.page.verdicts.length > 0
                width: parent.width
                columns: width > 640 && root.page.verdicts.length > 2 ? 2 : 1
                columnSpacing: 30
                flow: Grid.TopToBottom
                rows: Math.ceil(root.page.verdicts.length / columns)
                Repeater {
                    model: root.page.verdicts
                    StatusLine {
                        required property var modelData
                        check: modelData
                        width: (verdicts.width - (verdicts.columns - 1) * verdicts.columnSpacing) / verdicts.columns
                    }
                }
            }
        }

        Pane {
            id: keys
            width: parent.width
            title: "Buttons and triggers"
            icon: "gamepad-2"
            spacing: 16
            readonly property int missing: root.page.buttons.filter(b => !b.tried).length
            corner: [
                Label {
                    anchors.verticalCenter: parent.verticalCenter
                    text: keys.missing ? keys.missing + " still to press" : "They all answer"
                    color: keys.missing ? Theme.ink3 : Theme.good
                    font.pixelSize: Theme.small
                },
                IconButton { icon: "rotate-ccw"; label: "Start over"; onClicked: root.page.startOver() }
            ]
            Flow {
                width: parent.width
                spacing: 8
                Repeater {
                    model: root.page.buttons
                    Rectangle {
                        id: key
                        required property var modelData
                        readonly property bool down: root.page.pressed.indexOf(modelData.name) >= 0
                        width: keyRow.implicitWidth + 24; height: 32; radius: 16
                        color: down ? Theme.accent : Theme.well
                        border.color: Theme.hairline
                        Row {
                            id: keyRow
                            anchors.centerIn: parent
                            spacing: 7
                            Icon { name: key.modelData.tried ? "circle-check" : "circle-dashed"; size: 15; color: key.down ? Theme.accentInk : key.modelData.tried ? Theme.good : Theme.ink3; anchors.verticalCenter: parent.verticalCenter }
                            Label { text: key.modelData.label; font.pixelSize: Theme.small; color: key.down ? Theme.accentInk : Theme.ink }
                        }
                    }
                }
            }
            Row {
                id: triggers
                width: parent.width
                spacing: 30
                visible: root.page.triggerList.length > 0
                Repeater {
                    model: root.page.triggerList
                    Column {
                        id: trigger
                        required property var modelData
                        readonly property real now: root.page.triggers[modelData.name] || 0
                        width: (triggers.width - triggers.spacing) / 2
                        spacing: 8
                        Item {
                            width: parent.width; height: 20
                            Label { text: trigger.modelData.label + "  " + Math.round(trigger.now * 100) + "%"; font.weight: Font.Medium }
                            Label { anchors.right: parent.right; text: trigger.modelData.most > 0.02 ? "reached " + Math.round(trigger.modelData.most * 100) + "%" : ""; color: Theme.ink3; font.pixelSize: Theme.small }
                        }
                        Meter { width: parent.width; value: trigger.now; live: true }
                    }
                }
            }
            Label {
                width: parent.width
                wrapMode: Text.Wrap
                color: Theme.ink3
                font.pixelSize: Theme.small
                text: "Press every button once and pull the triggers all the way. A trigger that does not reach 100% cannot give full speed or full brake."
            }
        }

        Pane {
            id: surfaces
            width: parent.width
            title: "Trackpads"
            icon: "touchpad"
            visible: root.page.trackpadList.length > 0
            spacing: 16
            Row {
                width: parent.width
                spacing: 30
                Repeater {
                    model: root.page.trackpadList
                    Row {
                        id: surface
                        required property var modelData
                        width: (surfaces.width - surfaces.padding * 2 - 30) / 2
                        spacing: 22
                        Item {
                            id: field
                            readonly property real cell: width / 8
                            width: Math.min(168, surface.width * 0.55); height: width
                            Repeater {
                                model: surface.modelData.cells
                                Rectangle {
                                    required property int modelData
                                    x: (modelData % 8) * field.cell + 1.5; y: Math.floor(modelData / 8) * field.cell + 1.5
                                    width: field.cell - 3; height: width; radius: 4
                                    color: surface.modelData.touched.indexOf(modelData) >= 0 ? Theme.accent : Theme.well
                                    border { width: surface.modelData.touched.indexOf(modelData) >= 0 ? 0 : 1; color: Theme.hairline }
                                }
                            }
                        }
                        Column {
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 2
                            Label { text: surface.modelData.label; color: Theme.ink3; font.pixelSize: Theme.small }
                            Label { text: Math.round(surface.modelData.coverage * 100) + "%"; font.pixelSize: 26; font.weight: Font.Medium }
                            Label { text: "answered"; color: Theme.ink2; font.pixelSize: Theme.small }
                        }
                    }
                }
            }
            Label {
                width: parent.width
                wrapMode: Text.Wrap
                color: Theme.ink3
                font.pixelSize: Theme.small
                text: "Slide a finger over the whole of each trackpad. A square that stays dark does not feel it."
            }
        }

        Pane {
            width: parent.width
            visible: root.pad.hasMotion === true
            title: "Motion sensors"
            icon: "rotate-cw"
            Label {
                visible: root.page.rotation.length === 0
                width: parent.width
                wrapMode: Text.Wrap
                color: Theme.ink2
                text: "This controller has them, but Linux lets only the administrator read them by default, so they cannot be shown here."
            }
            Row {
                visible: root.page.rotation.length === 3
                spacing: 44
                component Vector: Column {
                    property string text: ""
                    property var values: []
                    property string unit: ""
                    property int digits: 0
                    spacing: 3
                    Label { text: parent.values.map(v => root.number(v, parent.digits)).join("   ") + "  " + parent.unit; font.pixelSize: 19; font.weight: Font.Medium; width: 230 }
                    Label { text: parent.text; color: Theme.ink3; font.pixelSize: Theme.tiny }
                }
                Vector { values: root.page.rotation; unit: "°/s"; text: "Rotation: 0 when it lies still" }
                Vector { values: root.page.acceleration; unit: "g"; digits: 2; text: "Acceleration: 1 g downwards when it lies still" }
            }
        }
    }
    // Brings the instructions into view.
    NumberAnimation {
        id: reveal
        target: scroller
        property: "contentY"
        to: Math.max(0, Math.min(sticks.y + 88 - 84, scroller.contentHeight - scroller.height))
        duration: Theme.normal
        easing.type: Easing.OutCubic
    }

    GlassPane {
        visible: !root.found && root.page.looked && root.page.unread.length > 0
        anchors.centerIn: parent
        width: Math.min(parent.width - 56, 640)
        height: waitingList.height + 60
        Column {
            id: waitingList
            anchors.centerIn: parent
            width: parent.width - 60
            spacing: 22
            Repeater {
                model: root.page.unread
                Waiting { required property var modelData; pad: modelData; width: waitingList.width }
            }
        }
    }
    GlassPane {
        visible: !root.found && root.page.looked && root.page.unread.length === 0
        anchors.centerIn: parent
        width: Math.min(parent.width - 56, 560)
        height: none.height + 64
        Column {
            id: none
            anchors.centerIn: parent
            width: parent.width - 72
            spacing: 20
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 16
                Repeater {
                    model: ["dualsense", "xbox-series", "switch-pro", "steam-2026"]
                    PadView { required property string modelData; figure: modelData; width: 96; height: 72 }
                }
            }
            Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; strong: true; font.pixelSize: 21; text: "Connect a controller" }
            Label {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                color: Theme.ink2
                text: "Plug it in with a USB cable, or pair it in the Bluetooth settings of the system. PlayStation, Xbox, Nintendo and Steam controllers are recognised by model; any other gamepad works too."
            }
        }
    }
}
