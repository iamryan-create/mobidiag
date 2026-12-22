import QtQuick
import QtQuick.Dialogs
import ".."

Item {
    id: root
    property bool active: false
    readonly property bool ready: app.device.ready === true
    readonly property var page: app.apps
    readonly property bool android: app.device.platform === "android"
    function look() { if (active && ready) page.open() }
    onActiveChanged: look()
    onReadyChanged: look()
    Connections { target: app; function onDevicesChanged() { root.look() } }

    Item {
        id: body
        visible: root.ready
        anchors { fill: parent; topMargin: 88; leftMargin: 28; rightMargin: 28; bottomMargin: 24 }

        Item {
            id: tools
            width: parent.width
            height: 36
            SearchField { id: search; width: Math.min(280, parent.width * 0.4); placeholder: "Search apps"; onEdited: text => root.page.query = text }
            Row {
                anchors { left: search.right; leftMargin: 16; verticalCenter: parent.verticalCenter }
                spacing: 9
                Toggle { id: system; checked: root.page.showSystem; label: "System apps"; onToggled: value => root.page.showSystem = value; anchors.verticalCenter: parent.verticalCenter }
                Label { text: "System apps"; color: Theme.ink2; anchors.verticalCenter: parent.verticalCenter }
            }
            Button {
                anchors.right: parent.right
                text: root.android ? "Install APK" : "Install IPA"
                icon: "package-plus"
                kind: "accent"
                enabled: !app.activity.running
                onClicked: files.open()
            }
        }

        GlassPane {
            id: pane
            anchors { top: tools.bottom; topMargin: 16; left: parent.left; right: parent.right; bottom: parent.bottom }
            Label { x: 22; y: 15; text: root.page.loading ? "Reading the list…" : root.page.summary; color: Theme.ink2; font.pixelSize: Theme.small }
            IconButton { anchors { right: parent.right; rightMargin: 14 } y: 7; icon: "refresh-cw"; label: "Read the list again"; spinning: root.page.loading; onClicked: root.page.reload() }
            ListView {
                id: list
                anchors { fill: parent; topMargin: 44; bottomMargin: 12; leftMargin: 12; rightMargin: 12 }
                clip: true
                model: root.page.items
                boundsBehavior: Flickable.StopAtBounds
                reuseItems: true
                delegate: Item {
                    id: row
                    required property var modelData
                    width: list.width
                    height: 54
                    HoverHandler { id: over }
                    Rectangle { anchors.fill: parent; radius: 12; color: Theme.hover; visible: over.hovered }
                    Rectangle {
                        x: 10; width: 34; height: 34; radius: 10
                        anchors.verticalCenter: parent.verticalCenter
                        color: Theme.dark ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(0, 0, 0, 0.06)
                        Label { anchors.centerIn: parent; text: row.modelData.initial; strong: true; color: Theme.ink2 }
                    }
                    Column {
                        anchors { left: parent.left; leftMargin: 56; right: size.left; rightMargin: 12; verticalCenter: parent.verticalCenter }
                        Label { width: parent.width; text: row.modelData.name; font.weight: Font.Medium }
                        Label { width: parent.width; text: row.modelData.detail; color: Theme.ink3; font.pixelSize: Theme.tiny }
                    }
                    Label { id: size; anchors { right: remove.left; rightMargin: 10; verticalCenter: parent.verticalCenter } text: row.modelData.size; color: Theme.ink2; font.pixelSize: Theme.small }
                    IconButton {
                        id: remove
                        anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
                        icon: "trash-2"
                        label: "Uninstall"
                        enabled: !row.modelData.system && !app.activity.running
                        opacity: row.modelData.system ? 0 : over.hovered || activeFocus ? 1 : 0.5
                        onClicked: { ask.target = row.modelData; ask.open = true }
                    }
                }
            }
            Empty {
                anchors.centerIn: parent
                visible: root.page.error || (!root.page.loading && !root.page.items.length)
                icon: root.page.error ? "triangle-alert" : "search-x"
                title: root.page.error ? "The list could not be read" : "No app matches"
                text: root.page.error || (root.page.query ? "Nothing contains “" + root.page.query + "”." : "Turn on “System apps” to see those that came with the phone.")
                action: root.page.error ? "Try again" : ""
                onActed: root.page.reload()
            }
        }
        DropArea {
            id: drop
            anchors.fill: parent
            keys: ["text/uri-list"]
            onDropped: event => { if (event.hasUrls) root.page.install(event.urls) }
            Rectangle {
                anchors.fill: parent
                visible: drop.containsDrag
                radius: Theme.paneRadius
                color: Theme.sheetTint
                border.width: 2
                border.color: Theme.accent
                Empty { anchors.centerIn: parent; icon: "package-plus"; title: "Drop to install"; text: root.android ? "APK files" : "IPA files signed for this device" }
            }
        }
    }

    FileDialog {
        id: files
        title: root.android ? "Choose APK files" : "Choose IPA files"
        fileMode: FileDialog.OpenFiles
        nameFilters: root.android ? ["Android apps (*.apk)"] : ["iOS apps (*.ipa)"]
        onAccepted: root.page.install(selectedFiles)
    }
    Sheet {
        id: ask
        property var target: ({})
        title: "Uninstall " + (target.name || "") + "?"
        text: "The app and everything it stored on the phone are deleted."
        confirm: "Uninstall"
        kind: "danger"
        onAccepted: root.page.uninstall(target.id, target.name)
    }
    NeedsDevice {}
}
