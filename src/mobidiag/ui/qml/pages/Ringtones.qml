import QtQuick
import QtQuick.Dialogs
import ".."

Item {
    id: root
    property bool active: false
    readonly property var page: app.ringtones
    readonly property bool ready: app.device.ready === true
    readonly property bool ios: app.device.platform === "ios"
    readonly property var sound: page.current
    readonly property bool chosen: sound.title !== undefined
    function look() { if (active && ready) page.loadPhone() }
    onActiveChanged: { if (!active) page.stop(); look() }
    onReadyChanged: look()
    Connections { target: app; function onDevicesChanged() { root.look() } }

    Item {
        id: body
        anchors { fill: parent; topMargin: 88; leftMargin: 28; rightMargin: 28; bottomMargin: 24 }

        // --- the catalogue ---
        GlassPane {
            id: catalogue
            width: parent.width - side.width - 18
            height: parent.height
            Row {
                id: tools
                x: 16; y: 16
                width: parent.width - 32
                spacing: 10
                SearchField { width: parent.width - own.width - 10; placeholder: "Search " + root.page.sounds.length + " sounds"; onEdited: text => root.page.query = text }
                Button { id: own; text: "Your file"; icon: "folder-open"; onClicked: files.open() }
            }
            Segmented {
                id: kinds
                anchors { top: tools.bottom; topMargin: 12; left: tools.left }
                value: root.page.kind
                options: [{ value: "ringtone", text: "Ringtones" }, { value: "notification", text: "Notifications" }, { value: "alarm", text: "Alarms" }]
                onPicked: value => root.page.kind = value
            }
            Flow {
                id: styles
                anchors { top: kinds.bottom; topMargin: visible ? 10 : 0; left: tools.left }
                width: tools.width
                height: visible ? implicitHeight : 0
                visible: root.page.kind !== "notification"
                spacing: 6
                Repeater {
                    model: ["", ...root.page.styles]
                    Press {
                        id: chip
                        required property string modelData
                        readonly property bool on: root.page.style === modelData
                        width: chipText.implicitWidth + 22
                        height: 28
                        focusRadius: 14
                        label: chipText.text
                        onClicked: root.page.style = modelData
                        Accessible.role: Accessible.RadioButton
                        Accessible.checked: on
                        Rectangle { anchors.fill: parent; radius: 14; color: chip.on ? Theme.accent : chip.hovered ? Theme.hover : Theme.well }
                        Label { id: chipText; anchors.centerIn: parent; text: chip.modelData || "All"; font.pixelSize: Theme.tiny; font.weight: Font.Medium; color: chip.on ? Theme.accentInk : Theme.ink2 }
                    }
                }
            }
            ListView {
                id: list
                anchors { top: styles.bottom; topMargin: 10; left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 10; rightMargin: 10; bottomMargin: 10 }
                clip: true
                model: root.page.sounds
                boundsBehavior: Flickable.StopAtBounds
                reuseItems: true
                delegate: Press {
                    id: row
                    required property var modelData
                    readonly property bool current: root.chosen && root.sound.id === modelData.id
                    width: list.width
                    height: 50
                    focusRadius: 12
                    label: modelData.title + ", " + modelData.source + ", " + modelData.duration
                    onClicked: root.page.choose(modelData.id)
                    Rectangle { anchors.fill: parent; radius: 13; color: row.current ? Theme.chosen : Theme.hover; visible: row.current || row.hovered }
                    Column {
                        anchors { left: parent.left; leftMargin: 14; right: wave.left; rightMargin: 12; verticalCenter: parent.verticalCenter }
                        Label { width: parent.width; text: row.modelData.title; font.weight: Font.Medium }
                        Label { width: parent.width; text: row.modelData.source; color: Theme.ink3; font.pixelSize: Theme.tiny }
                    }
                    Row {
                        id: wave
                        anchors { right: length.left; rightMargin: 12; verticalCenter: parent.verticalCenter }
                        width: 84
                        visible: list.width > 330
                        spacing: 1.5
                        Repeater {
                            model: row.modelData.levels.filter((_, i) => i % 2 === 0).slice(0, 28)
                            Rectangle {
                                required property real modelData
                                width: 1.5; radius: 1
                                height: Math.max(2, modelData * 22)
                                anchors.verticalCenter: parent.verticalCenter
                                color: row.current ? Theme.accent : Theme.ink3
                            }
                        }
                    }
                    Label { id: length; anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } width: 30; horizontalAlignment: Text.AlignRight; text: row.modelData.duration; color: Theme.ink2; font.pixelSize: Theme.small }
                }
            }
            Empty { anchors.centerIn: list; visible: !root.page.sounds.length; icon: "search-x"; title: "No sound matches"; text: "Try another word, or use a file of yours." }
            DropArea {
                anchors.fill: parent
                keys: ["text/uri-list"]
                onDropped: event => { if (event.hasUrls) root.page.chooseFile(event.urls[0]) }
            }
        }

        // --- the chosen sound, and those on the phone ---
        Flickable {
            id: side
            anchors.right: parent.right
            width: Math.max(280, Math.min(410, parent.width * 0.45))
            height: parent.height
            contentHeight: stack.height
            boundsBehavior: Flickable.StopAtBounds
            clip: contentHeight > height
            Column {
                id: stack
                width: parent.width
                spacing: 18
                Pane {
                    width: parent.width
                    spacing: 14
                    Column {
                        visible: !root.chosen
                        width: parent.width
                        spacing: 8
                        Icon { name: "music"; size: 26; color: Theme.accent }
                        Label { text: "Pick a sound"; strong: true; font.pixelSize: Theme.heading }
                        Label {
                            width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2
                            text: "All of them are free to use: music by independent artists, message sounds, and the tones of open source phone systems. Each shows its author and licence.\n\nFor a long track the liveliest half minute is chosen for you; drag the edges to change it. A song of yours works too: drop it on the list."
                        }
                    }
                    Column {
                        visible: root.chosen
                        width: parent.width
                        spacing: 4
                        TextInput {
                            id: title
                            width: parent.width
                            text: root.sound.title || ""
                            color: Theme.ink
                            font.family: Theme.font
                            font.pixelSize: 21
                            font.weight: Font.DemiBold
                            selectByMouse: true
                            clip: true
                            maximumLength: 60
                            selectionColor: Theme.accent
                            selectedTextColor: Theme.accentInk
                            activeFocusOnTab: true
                            Accessible.name: "Name on the phone"
                            HoverHandler { cursorShape: Qt.IBeamCursor }
                            Rectangle { y: parent.height + 1; width: parent.width; height: 1; color: parent.activeFocus ? Theme.accent : Theme.hairline }
                        }
                        Item { width: 1; height: 2 }
                        Label { width: parent.width; text: root.sound.credit || ""; color: Theme.ink2; font.pixelSize: Theme.small; wrapMode: Text.Wrap }
                        Press {
                            visible: !!root.sound.licence
                            width: licence.implicitWidth; height: 18
                            focusRadius: 4
                            label: "Licence: " + (root.sound.licence || "")
                            enabled: !!root.sound.licenceUrl
                            onClicked: app.openUrl(root.sound.licenceUrl)
                            Label { id: licence; text: root.sound.licence || ""; color: Theme.ink3; font.pixelSize: Theme.tiny; font.underline: parent.hovered }
                        }
                    }
                    Item {
                        visible: root.chosen
                        width: parent.width
                        height: 78
                        Waveform {
                            anchors { fill: parent; leftMargin: 8; rightMargin: 8; topMargin: 6; bottomMargin: 6 }
                            levels: root.sound.levels || []
                            seconds: root.sound.seconds || 0
                            start: root.page.trimStart
                            end: root.page.ready ? root.page.trimEnd : seconds
                            position: root.page.position
                            editable: root.page.ready
                            opacity: root.page.ready ? 1 : 0.45
                            onTrimmed: (start, end) => root.page.trim(start, end)
                        }
                    }
                    Item {
                        visible: root.chosen
                        width: parent.width
                        height: 44
                        Press {
                            id: play
                            width: 44; height: 44
                            enabled: root.page.ready
                            label: root.page.playing ? "Stop" : "Listen"
                            onClicked: root.page.togglePlay()
                            opacity: enabled ? 1 : 0.4
                            Rectangle { anchors.fill: parent; radius: 22; color: Theme.accent; scale: play.down ? 0.94 : 1; Behavior on scale { NumberAnimation { duration: Theme.quick } } }
                            Icon { anchors.centerIn: parent; name: root.page.playing ? "square" : "play"; size: 18; color: Theme.accentInk }
                        }
                        Column {
                            anchors { left: play.right; leftMargin: 14; right: parent.right; verticalCenter: parent.verticalCenter }
                            Label {
                                width: parent.width
                                font.weight: Font.Medium
                                text: root.page.preparing ? "Getting the sound…" : (root.page.trimEnd - root.page.trimStart).toFixed(1) + " s"
                            }
                            Label {
                                visible: root.page.ready
                                width: parent.width
                                color: Theme.ink3
                                font.pixelSize: Theme.tiny
                                text: root.page.trimStart.toFixed(1) + " to " + root.page.trimEnd.toFixed(1) + " s of " + (root.sound.seconds || 0).toFixed(1)
                            }
                        }
                    }
                    Rectangle { visible: root.chosen; width: parent.width; height: 1; color: Theme.hairline }
                    Column {
                        visible: root.chosen && root.ready
                        width: parent.width
                        spacing: 12
                        Segmented {
                            id: use
                            visible: !root.ios
                            value: "ringtone"
                            options: [{ value: "ringtone", text: "Ringtone" }, { value: "notification", text: "Message" }, { value: "alarm", text: "Alarm" }]
                            onPicked: choice => value = choice
                            Connections { target: root.page; function onCurrentChanged() { if (root.sound.kind) use.value = root.sound.kind } }
                        }
                        Item {
                            width: parent.width
                            height: Math.max(30, optionText.height)
                            Label {
                                id: optionText
                                width: parent.width - option.width - 12
                                wrapMode: Text.Wrap
                                font.pixelSize: Theme.small
                                color: Theme.ink2
                                text: root.ios ? "Restart the iPhone afterwards. The new tone appears in Settings > Sounds only after a restart." : "Use it at once instead of the current one."
                            }
                            Toggle { id: option; anchors.right: parent.right; checked: true; label: root.ios ? "Restart afterwards" : "Use at once"; onToggled: value => checked = value }
                        }
                        Button {
                            width: parent.width
                            text: "Put on " + (app.device.title || "the phone")
                            icon: "arrow-down-to-line"
                            kind: "accent"
                            enabled: root.page.ready && !app.activity.running && title.text.trim() !== ""
                            onClicked: root.page.install(title.text, root.ios ? root.sound.kind : use.value, !root.ios && option.checked, root.ios && option.checked)
                        }
                    }
                    Label { visible: root.chosen && !root.ready; width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2; text: "Connect a phone to put it there." }
                }
                Pane {
                    visible: root.ready
                    width: parent.width
                    title: "On the phone"
                    icon: "smartphone"
                    spacing: 0
                    corner: Label { text: root.page.phoneTones.length || ""; color: Theme.ink3; font.pixelSize: Theme.small }
                    Label {
                        visible: text
                        width: parent.width
                        wrapMode: Text.Wrap
                        color: Theme.ink2
                        font.pixelSize: Theme.small
                        text: root.page.phoneLoading ? "Reading…" : root.page.phoneError || (root.page.phoneTones.length ? "" : "No added sounds yet.")
                    }
                    Repeater {
                        model: root.page.phoneTones
                        Item {
                            id: tone
                            required property var modelData
                            width: parent.width
                            height: 42
                            Column {
                                anchors { left: parent.left; right: toneLength.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
                                Label { width: parent.width; text: tone.modelData.title; font.pixelSize: Theme.small; font.weight: Font.Medium }
                                Label { width: parent.width; text: tone.modelData.kindLabel; color: Theme.ink3; font.pixelSize: Theme.tiny }
                            }
                            Label { id: toneLength; anchors { right: drop.left; rightMargin: 4; verticalCenter: parent.verticalCenter } text: tone.modelData.duration; color: Theme.ink2; font.pixelSize: Theme.small }
                            IconButton {
                                id: drop
                                anchors { right: parent.right; rightMargin: -8; verticalCenter: parent.verticalCenter }
                                icon: "trash-2"; size: 16
                                label: "Remove"
                                enabled: !app.activity.running
                                onClicked: { ask.target = tone.modelData; ask.open = true }
                            }
                        }
                    }
                }
            }
        }
    }
    FileDialog {
        id: files
        title: "Choose a sound"
        nameFilters: ["Sounds (*.mp3 *.m4a *.m4r *.aac *.ogg *.oga *.opus *.flac *.wav)", "All files (*)"]
        onAccepted: root.page.chooseFile(selectedFile)
    }
    Sheet {
        id: ask
        property var target: ({})
        title: "Remove “" + (target.title || "") + "”?"
        text: "The sound is deleted from the phone. If it is in use, the phone goes back to its own."
        confirm: "Remove"
        kind: "danger"
        onAccepted: root.page.remove(target.key, target.title)
    }
}
