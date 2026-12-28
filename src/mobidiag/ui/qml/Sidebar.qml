import QtQuick
import Mobidiag
import "."

GlassBar {
    id: root
    property var tabs: []
    property string tab: ""
    readonly property int gap: 17
    signal opened(string tab)
    signal settingsWanted()
    radius: 26

    Item {
        id: head
        x: 20; y: 16
        width: parent.width - 32
        height: 34
        Label { text: "mobidiag"; strong: true; font.pixelSize: 17; font.letterSpacing: -0.2; anchors.verticalCenter: parent.verticalCenter }
        Rectangle {
            visible: app.demo
            x: 88
            anchors.verticalCenter: parent.verticalCenter
            width: demo.implicitWidth + 14; height: 20; radius: 10
            color: Theme.warning
            Label { id: demo; anchors.centerIn: parent; text: "Demo"; font.pixelSize: Theme.tiny; font.weight: Font.DemiBold; color: Theme.dark ? "#1b1300" : "#ffffff" }
        }
        IconButton { anchors.right: parent.right; icon: "settings-2"; label: "Settings"; onClicked: root.settingsWanted() }
    }

    Flickable {
        id: list
        y: 60
        width: parent.width
        height: parent.height - y - 78
        contentHeight: navigation.y + navigation.height
        interactive: contentHeight > height + 1
        boundsBehavior: Flickable.StopAtBounds
        clip: interactive
        // The chosen page stays in view.
        function follow() {
            const top = navigation.y + navigation.place(navigation.current)
            if (navigation.current >= 0) contentY = Math.max(0, Math.min(contentHeight - height, Math.max(top + navigation.row + 8 - height, Math.min(contentY, top - 8))))
        }
        onHeightChanged: follow()
        onContentHeightChanged: follow()
        Column {
            id: devices
            x: 10
            width: parent.width - 20
            spacing: 2
            Repeater {
                model: app.devices
                Press {
                    id: entry
                    required property var modelData
                    readonly property bool chosen: modelData.key === app.selected
                    width: devices.width
                    height: 52
                    focusRadius: 14
                    label: modelData.title + ", " + (modelData.ready ? modelData.detail : modelData.stateTitle)
                    onClicked: app.selected = modelData.key
                    Rectangle {
                        anchors.fill: parent
                        radius: 16
                        color: entry.chosen ? Theme.chosen : Theme.hover
                        border.width: entry.chosen ? 1 : 0
                        border.color: Theme.chosenEdge
                        visible: entry.chosen || entry.hovered
                    }
                    PhoneFigure {
                        visible: entry.modelData.shape !== undefined && entry.modelData.shape !== null
                        x: 10
                        width: 26; height: 40
                        anchors.verticalCenter: parent.verticalCenter
                        shape: entry.modelData.shape
                        color: entry.modelData.color
                        photo: entry.modelData.photo
                        android: entry.modelData.platform === "android"
                    }
                    Icon {
                        visible: !entry.modelData.shape
                        x: 13
                        anchors.verticalCenter: parent.verticalCenter
                        name: "smartphone"; size: 20; color: Theme.ink3
                    }
                    Column {
                        anchors { left: parent.left; leftMargin: 46; right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                        spacing: 1
                        Label { width: parent.width; text: entry.modelData.title; font.weight: Font.Medium }
                        Label {
                            width: parent.width
                            text: !entry.modelData.ready ? entry.modelData.stateTitle
                                : entry.modelData.level >= 0 ? entry.modelData.level + "%  ·  " + entry.modelData.detail : entry.modelData.detail
                            color: entry.modelData.ready ? Theme.ink3 : Theme.warning
                            font.pixelSize: Theme.tiny
                        }
                    }
                }
            }
            Label {
                visible: app.devices.length === 0
                x: 10
                width: parent.width - 20
                topPadding: 6
                text: app.loading && !app.loaded ? "Looking for devices…"
                    : app.recovery.name !== undefined ? (app.recovery.name || "A device") + " in " + app.recovery.mode + " mode" : "No device connected"
                wrapMode: Text.Wrap
                color: Theme.ink3
                font.pixelSize: Theme.small
            }
        }

        Rectangle { x: 20; width: parent.width - 40; height: 1; y: devices.y + devices.height + 13; color: Theme.hairline }

        Item {
            id: navigation
            x: 10
            y: devices.y + devices.height + 26
            width: parent.width - 20
            height: place(root.tabs.length)
            onCurrentChanged: list.follow()
            readonly property int current: root.tabs.findIndex(t => t.id === root.tab)
            // Lower rows before the list has to scroll.
            readonly property real room: list.height - y - root.gap
            readonly property int row: Math.max(33, Math.min(40, Math.floor(room / root.tabs.length)))
            // The pages that are not about the phone stand apart.
            function place(index) { return index * row + (root.tabs.slice(0, index + 1).some(t => t.apart) ? root.gap : 0) }
            // The lens that travels to the chosen page.
            Rectangle {
                visible: navigation.current >= 0
                width: parent.width
                height: navigation.row - 2
                y: navigation.place(navigation.current)
                radius: height / 2
                color: Theme.chosen
                border.color: Theme.chosenEdge
                Behavior on y { NumberAnimation { duration: Theme.motion ? 340 : 0; easing.type: Easing.OutBack; easing.overshoot: 0.9 } }
            }
            Repeater {
                model: root.tabs
                Press {
                    id: tabItem
                    required property var modelData
                    required property int index
                    readonly property bool chosen: modelData.id === root.tab
                    y: navigation.place(index)
                    width: navigation.width
                    height: navigation.row - 2
                    label: modelData.text
                    Accessible.role: Accessible.PageTab
                    Accessible.selected: chosen
                    onClicked: root.opened(modelData.id)
                    Rectangle { visible: tabItem.modelData.apart === true; x: 10; y: -root.gap / 2 - 1; width: parent.width - 20; height: 1; color: Theme.hairline }
                    Rectangle { anchors.fill: parent; radius: height / 2; color: Theme.hover; visible: tabItem.hovered && !tabItem.chosen }
                    Icon { x: 13; anchors.verticalCenter: parent.verticalCenter; name: tabItem.modelData.icon; color: tabItem.chosen ? Theme.accent : Theme.ink2 }
                    Label {
                        x: 42
                        anchors.verticalCenter: parent.verticalCenter
                        text: tabItem.modelData.text
                        font.weight: tabItem.chosen ? Font.DemiBold : Font.Medium
                        color: tabItem.chosen ? Theme.ink : Theme.ink2
                    }
                }
            }
        }
    }

    Press {
        readonly property bool found: app.updates.url !== ""
        anchors { left: parent.left; leftMargin: 12; bottom: parent.bottom; bottomMargin: 41 }
        width: Math.min(update.implicitWidth + 24, parent.width - 24)
        height: 28
        enabled: !app.updates.checking
        label: app.updates.text
        onClicked: found ? app.openUrl(app.updates.url) : app.updates.check()
        Rectangle { anchors.fill: parent; radius: 14; color: Theme.hover; visible: parent.hovered }
        Row {
            id: update
            anchors.centerIn: parent
            spacing: 7
            Icon { name: parent.parent.found ? "arrow-down-to-line" : app.updates.current ? "check" : "refresh-cw"; size: 13; color: parent.parent.found ? Theme.accent : Theme.ink3; anchors.verticalCenter: parent.verticalCenter }
            Label { text: app.updates.text; color: parent.parent.found ? Theme.accent : Theme.ink2; font.pixelSize: Theme.tiny; font.weight: Font.Medium }
        }
    }
    Press {
        anchors { left: parent.left; leftMargin: 12; bottom: parent.bottom; bottomMargin: 12 }
        width: version.implicitWidth + 24
        height: 28
        label: "mobidiag " + app.version + " on GitHub"
        onClicked: app.openUrl(app.repositoryUrl)
        Rectangle { anchors.fill: parent; radius: 14; color: Theme.hover; visible: parent.hovered }
        Row {
            id: version
            anchors.centerIn: parent
            spacing: 6
            Label { text: "Version " + app.version; color: Theme.ink3; font.pixelSize: Theme.tiny }
            Icon { name: "arrow-up-right"; size: 12; color: Theme.ink3; anchors.verticalCenter: parent.verticalCenter }
        }
    }
}
