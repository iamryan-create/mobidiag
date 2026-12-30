import QtQuick
import QtQuick.Dialogs
import Mobidiag
import ".."

Item {
    id: root
    property bool active: false
    readonly property var page: app.consoles
    onActiveChanged: page.active = active
    Component.onDestruction: if (root.page) root.page.active = false

    component Field: Rectangle {
        id: field
        property alias text: input.text
        property string placeholder: ""
        property bool secret: false
        signal accepted()
        height: 38
        radius: 19
        color: Theme.well
        border.width: input.activeFocus ? 2 : 1
        border.color: input.activeFocus ? Theme.accent : Theme.hairline
        TextInput {
            id: input
            anchors { left: parent.left; leftMargin: 16; right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
            color: Theme.ink
            font.family: Theme.font
            font.pixelSize: Theme.body
            selectionColor: Theme.accent
            selectedTextColor: Theme.accentInk
            selectByMouse: true
            clip: true
            activeFocusOnTab: true
            echoMode: field.secret ? TextInput.Password : TextInput.Normal
            inputMethodHints: Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText | (field.secret ? Qt.ImhSensitiveData : 0)
            onAccepted: field.accepted()
            Accessible.role: Accessible.EditableText
            Accessible.name: field.placeholder
            Label { text: field.placeholder; color: Theme.ink3; visible: !input.text; anchors.verticalCenter: parent.verticalCenter }
        }
    }

    // Something to copy, and the button for it.
    component Part: Item {
        id: part
        signal wanted()
        property string title: ""
        property string detail: ""
        property string note: ""
        property string icon: "images"
        width: parent.width
        height: Math.max(56, words.height + 20)
        Rectangle { width: parent.width; height: 1; color: Theme.hairline }
        Icon { id: sign; name: part.icon; color: Theme.accent; anchors.verticalCenter: parent.verticalCenter }
        Column {
            id: words
            anchors { left: sign.right; leftMargin: 14; right: copy.left; rightMargin: 14; verticalCenter: parent.verticalCenter }
            spacing: 2
            Label { text: part.title; font.weight: Font.Medium; width: parent.width }
            Label { visible: text; text: part.detail; color: Theme.ink2; font.pixelSize: Theme.small; width: parent.width }
            Label { visible: text; text: part.note; color: Theme.ink3; font.pixelSize: Theme.small; width: parent.width; wrapMode: Text.Wrap }
        }
        Button { id: copy; anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: "Copy"; icon: "download"; enabled: !app.activity.running; onClicked: part.wanted() }
    }

    // What a console tells, whatever its kind.
    component ConsoleCard: Pane {
        id: card
        property var console_: ({})
        property bool secrets: false
        readonly property bool holds: console_.album || console_.parts.length > 0
        padding: 24
        spacing: 20
        Row {
            id: head
            width: parent.width
            spacing: 28
            Item {
                id: picture
                width: Math.min(200, head.width * 0.3)
                height: 164
                ConsoleFigure { id: shown; width: parent.width; height: parent.height - (credit.visible ? credit.height + 4 : 0); model: card.console_.model || ""; finish: card.console_.finish || ""; photos: app.prefs.photos; revision: root.page.photos; opacity: card.console_.known ? 1 : pictured ? 0.85 : 0.55 }
                Label { id: credit; visible: text; text: shown.credit; width: parent.width; anchors.bottom: parent.bottom; horizontalAlignment: Text.AlignHCenter; color: Theme.ink3; font.pixelSize: Theme.tiny; wrapMode: Text.Wrap }
            }
            Column {
                width: parent.width - picture.width - head.spacing
                spacing: 12
                Column {
                    width: parent.width
                    spacing: 3
                    Label { width: parent.width; text: card.console_.name; strong: true; font.pixelSize: 22 }
                    Row {
                        spacing: 8
                        Rectangle { visible: card.console_.status; width: 8; height: 8; radius: 4; anchors.verticalCenter: parent.verticalCenter; color: card.console_.active ? Theme.good : Theme.ink3 }
                        Label { text: [card.console_.status, card.console_.title].filter(t => t).join("  ·  "); color: Theme.ink2 }
                    }
                }
                Rows { width: parent.width; rows: card.console_.facts; labelWidth: 122 }
                Rows { visible: card.secrets; width: parent.width; rows: card.console_.private; labelWidth: 122 }
                Row {
                    spacing: 10
                    Button {
                        visible: card.console_.options.length > 1
                        text: card.console_.known ? "Change model" : "Choose the model"
                        kind: card.console_.known ? "plain" : "accent"
                        onClicked: picker.show(card.console_.key)
                    }
                    Button { visible: card.console_.private.length > 0; text: card.secrets ? "Hide identifiers" : "Show identifiers"; onClicked: card.secrets = !card.secrets }
                    // The finishes it was sold in, for the drawing: a photo has the colour it has.
                    Row {
                        visible: !shown.pictured && card.console_.known && card.console_.finishes.length > 1
                        height: 36
                        spacing: 4
                        Repeater {
                            model: card.console_.finishes
                            Press {
                                id: swatch
                                required property var modelData
                                readonly property var tints: modelData.value.split("/")
                                width: 28; height: 36
                                label: modelData.name
                                onClicked: root.page.setFinish(card.console_.key, modelData.value)
                                Rectangle { anchors.centerIn: parent; width: 26; height: 26; radius: 13; color: "transparent"; border { width: 2; color: swatch.modelData.value === card.console_.finish ? Theme.accent : "transparent" } }
                                Rectangle {
                                    anchors.centerIn: parent
                                    width: 18; height: 18; radius: 9
                                    border.color: Theme.dark ? Qt.rgba(1, 1, 1, 0.25) : Qt.rgba(0, 0, 0, 0.2)
                                    gradient: Gradient {
                                        orientation: Gradient.Horizontal
                                        GradientStop { position: 0.49; color: swatch.tints[0] }
                                        GradientStop { position: 0.51; color: swatch.tints[1] || swatch.tints[0] }
                                    }
                                }
                                Tip { text: swatch.modelData.name; shown: swatch.hovered }
                            }
                        }
                    }
                }
            }
        }
        Label { visible: text; width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2; text: card.console_.hint }

        // A Steam Deck: checks, then tables.
        Grid {
            id: checks
            visible: card.console_.checks.length > 0
            width: parent.width
            columns: width > 640 ? 2 : 1
            columnSpacing: 32
            Repeater {
                model: card.console_.checks
                StatusLine {
                    required property var modelData
                    check: modelData
                    width: (checks.width - (checks.columns - 1) * checks.columnSpacing) / checks.columns
                }
            }
        }
        Row {
            id: tables
            visible: card.console_.tables.length > 0
            width: parent.width
            spacing: 32
            Repeater {
                model: 2
                Column {
                    id: side
                    required property int index
                    width: (tables.width - tables.spacing) / 2
                    spacing: 16
                    Repeater {
                        model: card.console_.tables.filter((t, i) => i % 2 === side.index)
                        Column {
                            required property var modelData
                            width: side.width
                            spacing: 4
                            Label { text: parent.modelData.title; strong: true }
                            Rows { width: parent.width; rows: parent.modelData.rows; labelWidth: Math.min(150, width * 0.45) }
                        }
                    }
                }
            }
        }
        Row {
            visible: card.console_.link === "ssh"
            spacing: 10
            Button { text: "Read again"; icon: "refresh-cw"; enabled: !root.page.connecting; onClicked: root.page.look() }
            Button { text: "Remove"; icon: "x"; onClicked: root.page.forgetHandheld() }
        }

        // A card or an album: what can be copied.
        Column {
            visible: card.console_.space !== undefined
            width: parent.width
            spacing: 8
            Label { text: card.console_.space || ""; color: Theme.ink2; font.pixelSize: Theme.small }
            Meter { width: parent.width; value: card.console_.used || 0 }
        }
        Column {
            visible: card.holds
            width: parent.width
            spacing: 0
            Repeater {
                model: card.console_.parts
                Part { required property var modelData; title: modelData.title; detail: modelData.detail; note: modelData.note; icon: modelData.icon; onWanted: root.page.copy(card.console_.key, modelData.id) }
            }
            Part { visible: card.console_.album; onWanted: root.page.copy(card.console_.key, "album"); title: "Screenshots and videos"; note: "Only new ones are copied, in a folder for each game. Nothing is deleted from the console." }
        }
        Row {
            visible: card.holds
            width: parent.width
            spacing: 10
            Icon { y: 9; name: "folder"; color: Theme.ink3 }
            Label { width: parent.width - 18 - change.width - show.width - 30; topPadding: 9; text: root.page.folder; elide: Text.ElideMiddle; color: Theme.ink2 }
            Button { id: change; text: "Change"; onClicked: folders.open() }
            Button { id: show; text: "Open folder"; onClicked: root.page.openFolder() }
        }
        Label { visible: text; width: parent.width; wrapMode: Text.Wrap; text: card.console_.result; font.weight: Font.Medium }
        Column {
            id: saves
            property bool all: false
            readonly property int few: 5
            visible: card.console_.saves.length > 0
            width: parent.width
            spacing: 8
            Label { text: card.console_.saves.length + (card.console_.saves.length === 1 ? " save on the card" : " saves on the card"); strong: true }
            Repeater {
                model: saves.all ? card.console_.saves : card.console_.saves.slice(0, saves.few)
                Item {
                    id: save
                    required property var modelData
                    width: saves.width
                    height: 46
                    Rectangle {
                        id: frame
                        width: 72; height: 40; radius: 7
                        anchors.verticalCenter: parent.verticalCenter
                        color: Theme.well
                        clip: true
                        Image { id: art; anchors.fill: parent; source: save.modelData.icon; sourceSize: Qt.size(144, 80); fillMode: Image.PreserveAspectFit; asynchronous: true }
                        Icon { visible: art.status !== Image.Ready; anchors.centerIn: parent; name: "save"; size: 16; color: Theme.ink3 }
                    }
                    Column {
                        anchors { left: frame.right; leftMargin: 14; right: size.left; rightMargin: 12; verticalCenter: parent.verticalCenter }
                        spacing: 1
                        Label { width: parent.width; text: save.modelData.title; font.weight: Font.Medium }
                        Label { visible: text; width: parent.width; text: save.modelData.detail; color: Theme.ink3; font.pixelSize: Theme.small }
                    }
                    Label { id: size; anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: save.modelData.size; color: Theme.ink3; font.pixelSize: Theme.small }
                }
            }
            Button { visible: card.console_.saves.length > saves.few; text: saves.all ? "Show fewer" : "Show all"; onClicked: saves.all = !saves.all }
        }
    }

    ScrollPage {
        anchors.fill: parent
        visible: root.visible
        maximumWidth: 860

        Item {
            width: parent.width
            height: 36
            Label {
                anchors { left: parent.left; leftMargin: 4; right: search.left; rightMargin: 12; verticalCenter: parent.verticalCenter }
                readonly property int count: root.page.consoles.length
                text: !root.page.looked ? "Looking on USB, on memory cards and on the local network…"
                    : count ? (count === 1 ? "1 console found" : count + " consoles found") : "No console found"
                color: Theme.ink2
            }
            Button { id: search; anchors.right: parent.right; text: root.page.scanning ? "Looking…" : "Look again"; icon: "refresh-cw"; enabled: !root.page.scanning; onClicked: root.page.look() }
        }

        Repeater {
            model: root.page.consoles.length
            ConsoleCard {
                required property int index
                width: parent.width
                console_: root.page.consoles[index] || { name: "", facts: [], options: [], finishes: [], checks: [], tables: [], parts: [], saves: [], private: [], hint: "", result: "", status: "", title: "", link: "", album: false, known: false }
            }
        }

        Pane {
            width: parent.width
            visible: !root.page.connected
            title: "Add a Steam Deck"
            icon: "plug-zap"
            spacing: 16
            Label {
                width: parent.width
                wrapMode: Text.Wrap
                color: Theme.ink2
                text: "It is read over SSH, which is off until you turn it on. In Desktop Mode open Konsole, choose a password with “passwd”, then start SSH with “sudo systemctl start sshd”. The address is in Settings › Internet, next to the network."
            }
            Flow {
                width: parent.width
                spacing: 10
                Field { id: address; width: 210; placeholder: "IP address"; text: root.page.address; onAccepted: password.forceActiveFocus() }
                Field { id: user; width: 120; placeholder: "User"; text: root.page.user }
                Field { id: password; width: 170; placeholder: "Password"; secret: true; onAccepted: go.clicked() }
                Button {
                    id: go
                    height: 38
                    text: root.page.connecting ? "Connecting…" : "Connect"
                    kind: "accent"
                    enabled: address.text.trim() !== "" && !root.page.connecting
                    onClicked: if (enabled) { root.page.connectHandheld(address.text, user.text, password.text); password.text = "" }
                }
            }
            Row {
                visible: root.page.connectError
                width: parent.width
                spacing: 10
                Icon { y: 2; name: "triangle-alert"; color: Theme.warning; size: 17 }
                Label { width: parent.width - 27; text: root.page.connectError; wrapMode: Text.Wrap }
            }
            Label { width: parent.width; wrapMode: Text.Wrap; color: Theme.ink3; font.pixelSize: Theme.small; text: "mobidiag only reads, and forgets the password when it closes. With an SSH key, leave the password empty." }
        }

        Pane {
            width: parent.width
            title: "What each console allows"
            icon: "info"
            spacing: 0
            Repeater {
                model: root.page.guide
                Item {
                    id: line
                    required property var modelData
                    required property int index
                    width: parent.width
                    height: explained.height + 34
                    Rectangle { visible: line.index > 0; width: parent.width; height: 1; color: Theme.hairline }
                    Column {
                        id: explained
                        y: 17
                        width: parent.width
                        spacing: 12
                        Label { text: line.modelData.title; strong: true }
                        Row {
                            id: models
                            width: parent.width
                            spacing: 14
                            Repeater {
                                model: line.modelData.models
                                Column {
                                    id: kind
                                    required property var modelData
                                    width: Math.min(118, (models.width - 5 * models.spacing) / 6)
                                    spacing: 8
                                    ConsoleFigure { width: parent.width; height: 74; model: kind.modelData.id; photos: app.prefs.photos; revision: root.page.photos }
                                    Label {
                                        width: parent.width
                                        text: kind.modelData.name
                                        horizontalAlignment: Text.AlignHCenter
                                        wrapMode: Text.Wrap
                                        lineHeight: 1.05
                                        color: Theme.ink3
                                        font.pixelSize: Theme.tiny
                                    }
                                }
                            }
                        }
                        Label { width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2; text: line.modelData.text }
                    }
                }
            }
        }
    }

    Sheet {
        id: picker
        property string key: ""
        readonly property var target: root.page.consoles.find(c => c.key === key) || { options: [], model: "", known: false }
        function show(console_) { key = console_; open = true }
        title: "Which one is it?"
        text: "The console does not say its model over this connection. Your choice is remembered."
        sheetWidth: 640
        Grid {
            id: options
            width: parent.width
            columns: Math.min(4, Math.max(2, Math.floor(width / 140)))
            spacing: 10
            // All at the same scale, so that they can be told apart by size too.
            function span(shape) { return Math.max(...picker.target.options.map(o => Math.max(o.size[1], o.size[0] / shape))) * 1.03 }
            Repeater {
                model: picker.target.options
                Press {
                    id: option
                    required property var modelData
                    readonly property bool chosen: picker.target.known && modelData.id === picker.target.model
                    width: (options.width - (options.columns - 1) * options.spacing) / options.columns
                    height: 158
                    focusRadius: 16
                    label: modelData.name
                    onClicked: { root.page.setModel(picker.key, modelData.id); picker.open = false }
                    Rectangle {
                        anchors.fill: parent
                        radius: 16
                        color: option.hovered ? Theme.hover : Theme.well
                        border { width: option.chosen ? 2 : 1; color: option.chosen ? Theme.accent : Theme.hairline }
                    }
                    ConsoleFigure { id: drawn; x: 10; y: 10; width: parent.width - 20; height: 98; model: option.modelData.id; photos: app.prefs.photos; revision: root.page.photos; span: options.span(width / height) }
                    Label {
                        anchors { left: parent.left; right: parent.right; margins: 8; bottom: parent.bottom; bottomMargin: 8 }
                        height: 36
                        text: option.modelData.name
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        wrapMode: Text.Wrap
                        lineHeight: 1.05
                        font.pixelSize: Theme.tiny
                        font.weight: Font.Medium
                    }
                }
            }
        }
    }
    FolderDialog { id: folders; title: "Choose where the copies go"; onAccepted: root.page.setFolder(selectedFolder) }
}
