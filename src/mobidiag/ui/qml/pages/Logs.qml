import QtQuick
import QtQuick.Dialogs
import ".."

Item {
    id: root
    property bool active: false
    readonly property var page: app.logs
    readonly property bool ready: app.device.ready === true
    readonly property var crashes: page.crashes
    function look() { if (active && ready) page.loadCrashes() }
    onActiveChanged: { look(); if (!active) page.stop() }
    onReadyChanged: look()
    Connections { target: app; function onDevicesChanged() { root.look() } }

    Item {
        visible: root.ready
        anchors { fill: parent; topMargin: 88; leftMargin: 28; rightMargin: 28; bottomMargin: 24 }

        GlassPane {
            id: live
            width: parent.width - side.width - 18
            height: parent.height
            Row {
                id: tools
                x: 16; y: 16
                width: parent.width - 32
                spacing: 6
                Button {
                    id: run
                    text: root.page.running ? "Stop" : "Start"
                    icon: root.page.running ? "square" : "play"
                    kind: root.page.running ? "plain" : "accent"
                    onClicked: root.page.running ? root.page.stop() : root.page.start()
                }
                SearchField { width: parent.width - run.width - 34 * 2 - 18; placeholder: "Show only lines with…"; icon: "list-filter"; onEdited: text => root.page.query = text }
                IconButton { icon: "save"; label: "Save"; enabled: root.page.count > 0; onClicked: saveLog.open() }
                IconButton { icon: "eraser"; label: "Clear"; enabled: root.page.count > 0; onClicked: root.page.clear() }
            }
            ListView {
                id: list
                anchors { fill: parent; topMargin: 66; leftMargin: 18; rightMargin: 12; bottomMargin: 38 }
                clip: true
                model: root.page.lines
                boundsBehavior: Flickable.StopAtBounds
                // Follow the end unless the reader scrolled up.
                property bool follow: true
                onMovementEnded: follow = atYEnd
                onCountChanged: if (follow) Qt.callLater(positionViewAtEnd)
                delegate: Text {
                    required property string display
                    width: list.width
                    text: display
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: /<(Error|Fault)>| [EF] /.test(display) ? Theme.critical : Theme.ink2
                    font.family: "monospace"
                    font.pixelSize: 12
                    lineHeight: 1.35
                    TapHandler { acceptedButtons: Qt.RightButton; onTapped: app.copy(parent.display) }
                }
            }
            Label { x: 18; anchors { bottom: parent.bottom; bottomMargin: 12 } color: Theme.ink3; font.pixelSize: Theme.tiny; text: root.page.count ? root.page.count + " lines" + (root.page.query ? ", " + list.count + " shown" : "") : "" }
            Button { anchors { bottom: parent.bottom; bottomMargin: 14; horizontalCenter: parent.horizontalCenter } visible: !list.follow && root.page.running; text: "Follow"; icon: "arrow-down-to-line"; onClicked: { list.follow = true; list.positionViewAtEnd() } }
            Empty {
                anchors.centerIn: parent
                width: Math.min(parent.width - 60, 380)
                visible: root.page.count === 0
                icon: "scroll-text"
                title: root.page.running ? "Waiting for the first lines…" : "What the phone is doing, line by line"
                text: root.page.running ? "" : "Start it, make the problem happen, then stop and save. The log can contain private details: read it before sending it to anyone."
            }
        }

        Pane {
            id: side
            anchors.right: parent.right
            width: Math.max(260, Math.min(340, parent.width * 0.36))
            title: "Crash reports"
            icon: "file-warning"
            readonly property bool loaded: root.page.crashState === "ready"
            Label {
                visible: !side.loaded
                width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2
                text: root.page.crashState === "loading" || !root.page.crashState ? "Reading…" : root.page.crashState
            }
            Label { visible: side.loaded; text: root.crashes.total === undefined ? "" : root.crashes.total === 0 ? "None on the phone" : root.crashes.total + " on the phone"; font.pixelSize: 20; font.weight: Font.Medium }
            Rows {
                visible: side.loaded
                width: parent.width
                labelWidth: width - 50
                rows: (root.crashes.names || []).map(n => ({ label: n.name, value: String(n.count) }))
            }
            Column {
                visible: (root.crashes.panicCount || 0) > 0
                width: parent.width
                spacing: 8
                Row {
                    spacing: 9
                    Icon { name: "triangle-alert"; color: Theme.warning; anchors.verticalCenter: parent.verticalCenter }
                    Label { text: root.crashes.panicCount === 1 ? "The system crashed once" : "The system crashed " + root.crashes.panicCount + " times"; font.weight: Font.Medium }
                }
                Label {
                    width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2; font.pixelSize: Theme.small
                    text: (root.crashes.panics || []).join(", ") + ((root.crashes.sensors || []).length ? "\nThe last report says this did not answer: " + root.crashes.sensors.join(", ") + ". Start a repair from there." : "")
                }
                Rectangle {
                    visible: !!root.crashes.panicText
                    width: parent.width
                    height: panic.height + 20
                    radius: 12
                    color: Theme.well
                    Text { id: panic; x: 12; y: 10; width: parent.width - 24; text: root.crashes.panicText || ""; textFormat: Text.PlainText; wrapMode: Text.WrapAnywhere; maximumLineCount: 6; elide: Text.ElideRight; color: Theme.ink2; font.family: "monospace"; font.pixelSize: 11 }
                }
            }
            Button { visible: side.loaded && root.crashes.total > 0; text: "Save them all"; icon: "download"; enabled: !app.activity.running; onClicked: saveCrashes.open() }
        }
    }
    FileDialog { id: saveLog; title: "Save the log"; fileMode: FileDialog.SaveFile; nameFilters: ["Text (*.txt *.log)"]; onAccepted: root.page.save(selectedFile) }
    FolderDialog { id: saveCrashes; title: "Choose where to save the crash reports"; onAccepted: root.page.saveCrashes(selectedFolder) }
    NeedsDevice {}
}
