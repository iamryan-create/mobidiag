import QtQuick
import QtQuick.Dialogs
import ".."

Item {
    id: root
    property bool active: false
    readonly property var page: app.firmware
    readonly property var device: app.device
    readonly property bool recovering: device.ready !== true && app.recovery.name !== undefined
    readonly property bool ios: device.ready === true ? device.platform === "ios" : recovering
    readonly property bool android: device.ready === true && device.platform === "android"
    readonly property bool hasFile: page.file.name !== undefined
    function look() { if (active && ios) page.open() }
    onActiveChanged: look()
    onIosChanged: look()
    Connections { target: app; function onDevicesChanged() { root.look() } }

    ScrollPage {
        anchors.fill: parent
        visible: root.visible && (root.ios || root.android || root.page.restoring)

        // --- while firmware is being written ---
        Pane {
            width: parent.width
            visible: root.page.restoring
            title: "Installing"
            icon: "cpu"
            Label { width: parent.width; text: root.page.step || "Preparing"; font.pixelSize: 24; strong: true; wrapMode: Text.Wrap }
            Meter { width: parent.width; height: 10; value: Math.max(0, app.activity.progress) }
            Label { width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2; text: "Keep the cable connected and this window open. The device restarts more than once; that is expected. If it asks for its code, enter it." }
            Rectangle {
                width: parent.width; height: 170; radius: 14; color: Theme.well
                ListView {
                    id: log
                    anchors { fill: parent; margins: 12 }
                    clip: true
                    model: ListModel { id: lines }
                    delegate: Text { required property string line; width: log.width; text: line; textFormat: Text.PlainText; elide: Text.ElideRight; color: Theme.ink2; font.family: "monospace"; font.pixelSize: 11 }
                }
                Connections {
                    target: root.page
                    function onLogAdded(line) {
                        lines.append({ line: line })
                        if (lines.count > 600) lines.remove(0, 100)
                        log.positionViewAtEnd()
                    }
                    function onRestoreChanged() { if (!root.page.restoring) lines.clear() }
                }
            }
        }

        // --- recovery mode ---
        Pane {
            width: parent.width
            visible: root.recovering && !root.page.restoring
            title: (app.recovery.name || "A device") + " is in " + app.recovery.mode + " mode"
            icon: "life-buoy"
            Label {
                width: parent.width
                wrapMode: Text.Wrap
                color: Theme.ink2
                text: app.recovery.accessible === false
                    ? app.recovery.hint
                    : "Restart it normally first: if it comes back in this mode, the system needs to be installed again below."
            }
            Button { text: "Restart normally"; icon: "log-out"; kind: "accent"; enabled: app.recovery.accessible === true && !app.activity.running; onClicked: root.page.exitRecovery() }
        }

        // --- iOS ---
        Pane {
            width: parent.width
            visible: root.ios && !root.page.restoring
            title: root.page.updateState === "latest" ? "This is the newest version Apple signs"
                 : root.page.updateState ? "Version " + root.page.updateState + " is available" : "Versions from Apple"
            icon: "cpu"
            corner: IconButton { icon: "refresh-cw"; label: "Ask again"; spinning: root.page.loading; onClicked: root.page.reload() }
            Installed { visible: root.device.ready === true; source: root.page.pictures[number] || "" }
            Label {
                width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2
                text: root.page.old ? "This model is too old: mobidiag can show its versions but not install them."
                    : "An iPhone accepts only the versions Apple still signs, so going back to an older one is not possible once Apple stops signing it."
            }
            Label { visible: root.page.error; width: parent.width; wrapMode: Text.Wrap; text: root.page.error; color: Theme.critical }
            Label { visible: root.page.loading; text: "Asking which versions are signed…"; color: Theme.ink3 }
            Column {
                width: parent.width
                Repeater {
                    model: root.page.versions
                    Item {
                        id: line
                        required property var modelData
                        required property int index
                        width: parent.width
                        height: 52
                        Rectangle { width: parent.width; height: 1; color: Theme.hairline; visible: line.index > 0 }
                        OsBadge { id: badge; width: 34; anchors.verticalCenter: parent.verticalCenter; version: line.modelData.version; source: root.page.pictures[badge.number] || ""; dimmed: !line.modelData.signed }
                        Label { id: number; width: 74; anchors { left: badge.right; leftMargin: 12; verticalCenter: parent.verticalCenter } text: line.modelData.version; font.weight: Font.DemiBold; font.pixelSize: 16; color: line.modelData.signed ? Theme.ink : Theme.ink3 }
                        Column {
                            anchors { left: number.right; leftMargin: 8; right: tag.left; rightMargin: 10; verticalCenter: parent.verticalCenter }
                            Label { width: parent.width; text: line.modelData.build + (line.modelData.installed ? "  ·  installed now" : ""); color: Theme.ink2; font.pixelSize: Theme.small }
                            Label { width: parent.width; text: [line.modelData.released, line.modelData.size].filter(t => t).join("  ·  "); color: Theme.ink3; font.pixelSize: Theme.tiny }
                        }
                        Row {
                            id: tag
                            anchors { right: get.visible ? get.left : parent.right; rightMargin: get.visible ? 14 : 0; verticalCenter: parent.verticalCenter }
                            spacing: 6
                            Icon { name: line.modelData.signed ? "circle-check" : "lock"; size: 15; color: line.modelData.signed ? Theme.good : Theme.ink3; anchors.verticalCenter: parent.verticalCenter }
                            Label { text: line.modelData.signed ? "Signed" : "Not signed"; color: Theme.ink2; font.pixelSize: Theme.small }
                        }
                        Button {
                            id: get
                            visible: line.modelData.signed && !root.page.old
                            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                            text: line.modelData.saved ? "Use" : "Download"
                            icon: line.modelData.saved ? "check" : "download"
                            enabled: !app.activity.running
                            onClicked: root.page.download(line.modelData.build)
                        }
                    }
                }
            }
            Label { visible: !root.page.complete && root.page.versions.length > 0; width: parent.width; wrapMode: Text.Wrap; color: Theme.ink3; font.pixelSize: Theme.small; text: "ipsw.me did not answer: only the newest versions, from AppleDB, are listed." }
        }

        Pane {
            width: parent.width
            visible: root.ios && !root.page.restoring && !root.page.old
            title: root.hasFile ? "Install " + root.page.file.version : "Install from a file"
            icon: "hard-drive-download"
            Label {
                width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2
                text: root.hasFile ? root.page.file.name + "  ·  build " + root.page.file.build
                    : "Download a version above, or choose an IPSW file you already have."
            }
            Label { visible: root.hasFile && text; width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2; text: root.page.elsewhere }
            Flow {
                width: parent.width
                spacing: 10
                Button { visible: root.hasFile && root.page.elsewhere; text: "Show the file"; icon: "folder-open"; onClicked: root.page.showFile() }
                Button { visible: root.hasFile && !root.page.elsewhere; text: "Update, keep data"; icon: "arrow-up-from-line"; kind: "accent"; enabled: !app.activity.running; onClicked: install.show(false) }
                Button { visible: root.hasFile && !root.page.elsewhere; text: "Erase and install"; icon: "eraser"; enabled: !app.activity.running; onClicked: install.show(true) }
                Button { text: root.hasFile ? "Another file" : "Choose IPSW file"; icon: "folder-open"; onClicked: files.open() }
            }
        }

        Pane {
            width: parent.width
            visible: root.ios && !root.page.restoring && app.device.ready === true
            title: "Jailbreaks for this model and version"
            icon: "lock-open"
            Label {
                visible: text
                width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2
                text: root.page.jailbreakState === "loading" ? "Looking in AppleDB…"
                    : root.page.jailbreakState === "error" ? "AppleDB could not be reached."
                    : root.page.jailbreakState === "none" ? "AppleDB knows none for " + root.page.targetName + " on this build. Sites that promise one are usually scams."
                    : root.page.jailbreakState === "list" ? "mobidiag does not run them: follow the guide of the one you choose. A jailbreak lowers the protection of the phone, and bank apps may refuse to start." : ""
            }
            Column {
                width: parent.width
                Repeater {
                    model: root.page.jailbreaks
                    Item {
                        id: jail
                        required property var modelData
                        required property int index
                        width: parent.width
                        height: Math.max(56, jailTexts.height + 18)
                        Rectangle { width: parent.width; height: 1; color: Theme.hairline; visible: jail.index > 0 }
                        Column {
                            id: jailTexts
                            anchors { left: parent.left; right: links.left; rightMargin: 12; verticalCenter: parent.verticalCenter }
                            spacing: 2
                            Label { width: parent.width; text: jail.modelData.name; font.weight: Font.Medium }
                            Label {
                                width: parent.width; wrapMode: Text.Wrap; color: Theme.ink3; font.pixelSize: Theme.small
                                text: [jail.modelData.kind, jail.modelData.versions, jail.modelData.notes].filter(t => t).join("  ·  ")
                            }
                        }
                        Row {
                            id: links
                            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                            spacing: 8
                            Button { visible: jail.modelData.website; text: "Website"; onClicked: app.openUrl(jail.modelData.website) }
                            Button { visible: jail.modelData.guide; text: "Guide"; icon: "arrow-up-right"; onClicked: app.openUrl(jail.modelData.guide) }
                        }
                    }
                }
            }
        }

        // --- Android ---
        Pane {
            width: parent.width
            visible: root.android && !root.page.restoring
            title: "Android system"
            icon: "cpu"
            Installed { source: root.page.androidLogo }
            Rows {
                width: parent.width
                rows: {
                    const found = (root.device.facts || []).filter(f => f.label === "System" || f.label === "Build")
                    for (const section of root.device.sections || [])
                        if (section.name === "Security")
                            for (const row of section.rows)
                                if (/patch|bootloader|verified/i.test(row.label)) found.push(row)
                    return found
                }
            }
            Label {
                width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2
                text: "Each maker has its own firmware files and flashing tool, and the wrong one can leave a phone unusable, so mobidiag does not flash Android. It can start the modes those tools need."
            }
            Flow {
                width: parent.width
                spacing: 10
                Button { text: "Start bootloader"; icon: "terminal"; enabled: !app.activity.running; onClicked: reboot.show("bootloader") }
                Button { text: "Start recovery"; icon: "life-buoy"; enabled: !app.activity.running; onClicked: reboot.show("recovery") }
            }
        }
    }

    // The system on the device, with its badge.
    component Installed: Row {
        property alias source: large.source
        readonly property string number: large.number
        spacing: 14
        OsBadge { id: large; width: 64; version: root.device.os || "" }
        Column {
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2
            Label { text: root.device.os || ""; strong: true; font.pixelSize: 22 }
            Label { text: "Installed now"; color: Theme.ink2; font.pixelSize: Theme.small }
        }
    }

    FileDialog { id: files; title: "Choose an IPSW file"; nameFilters: ["Apple firmware (*.ipsw)"]; onAccepted: root.page.chooseFile(selectedFile) }
    Sheet {
        id: reboot
        property string action: ""
        function show(what) { action = what; open = true }
        title: action === "bootloader" ? "Start the bootloader?" : "Start recovery?"
        text: "The phone restarts. To get back, hold the power button or choose “Reboot” on its screen."
        confirm: "Restart the phone"
        onAccepted: app.power(action)
    }
    Sheet {
        id: install
        property bool erase: false
        property var plan: ({ problems: [], warnings: [] })
        function show(clear) { erase = clear; plan = root.page.plan(clear); open = true }
        sheetWidth: 520
        title: (erase ? "Erase and install " : "Update to ") + (root.page.file.version || "") + "?"
        text: erase ? "Everything on " + root.page.targetName + " is deleted: photos, messages, apps. This cannot be undone."
                    : "The data on " + root.page.targetName + " is kept, but make a backup first: if the update fails, the only way out may be to erase."
        confirm: plan.problems.length ? "" : erase ? "Erase and install" : "Update"
        kind: erase ? "danger" : "accent"
        typed: erase && !plan.problems.length ? "ERASE" : ""
        onAccepted: root.page.start(erase)
        Repeater {
            model: install.plan.problems.map(t => ({ status: "critical", text: t })).concat(install.plan.warnings.map(t => ({ status: "warning", text: t })))
            Row {
                id: point
                required property var modelData
                width: parent.width
                spacing: 10
                Icon { y: 1; name: Theme.statusIcon(point.modelData.status); color: Theme.status(point.modelData.status); size: 17 }
                Label { width: parent.width - 27; text: point.modelData.text; wrapMode: Text.Wrap }
            }
        }
        Button { visible: install.plan.problems.length > 0; anchors.right: parent.right; text: "Close"; onClicked: install.open = false }
    }
    NeedsDevice { wanted: !root.ios && !root.android && !root.page.restoring }
}
