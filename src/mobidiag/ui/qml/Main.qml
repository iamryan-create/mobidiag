import QtQuick
import QtQuick.Window
import QtQuick.Dialogs
import "."

Window {
    id: window
    width: 1180
    height: 780
    minimumWidth: 900
    minimumHeight: 600
    visible: true
    title: app.device.title ? app.device.title + " – mobidiag" : "mobidiag"
    color: Theme.ground

    property string tab: "overview"
    readonly property bool ready: app.device.ready === true
    // Pages that have nothing to do with the selected phone.
    readonly property bool gaming: tab === "controllers" || tab === "consoles"
    function reread() { if (tab === "consoles") app.consoles.look(); else if (tab === "controllers") app.controllers.look(); else app.refresh() }
    readonly property var tabs: [
        { id: "overview", text: "Overview", icon: "smartphone" },
        { id: "diagnosis", text: "Diagnosis", icon: "stethoscope" },
        { id: "apps", text: "Apps", icon: "layout-grid" },
        { id: "backup", text: "Backup", icon: "archive" },
        { id: "ringtones", text: "Ringtones", icon: "bell-ring" },
        { id: "firmware", text: "Firmware", icon: "cpu" },
        { id: "logs", text: "Logs", icon: "scroll-text" },
        { id: "controllers", text: "Controllers", icon: "gamepad-2", apart: true },
        { id: "consoles", text: "Consoles", icon: "joystick" }
    ]
    function open(id) {
        if (id === tab) return
        const from = tabs.findIndex(t => t.id === tab), to = tabs.findIndex(t => t.id === id)
        tab = id
        backdrop.phase += (to > from ? 1 : -1) * 0.55
    }

    Component.onCompleted: {
        Theme.scene = scene
        Theme.overlay = overlay
        Theme.backdrop = picture
    }
    Item {
        id: probe
        GraphicsInfo.onApiChanged: Theme.shaders = GraphicsInfo.api !== GraphicsInfo.Software
        Component.onCompleted: Theme.shaders = GraphicsInfo.api !== GraphicsInfo.Software
    }

    // What the floating glass looks through.
    Item {
        id: scene
        anchors.fill: parent
        Backdrop { id: backdrop; anchors.fill: parent }
        ShaderEffectSource {
            id: picture
            visible: false
            sourceItem: Theme.glass ? backdrop : null
            textureSize: Qt.size(Math.ceil(scene.width), Math.ceil(scene.height))
            width: scene.width; height: scene.height
            smooth: true
        }
        Item {
            id: pages
            anchors { fill: parent; leftMargin: sidebar.x + sidebar.width }
            Repeater {
                model: window.tabs
                Loader {
                    id: page
                    required property var modelData
                    readonly property bool current: modelData.id === window.tab
                    property bool visited: false
                    onCurrentChanged: if (current) visited = true
                    Component.onCompleted: if (current) visited = true
                    anchors.fill: parent
                    active: visited
                    source: "pages/" + modelData.id[0].toUpperCase() + modelData.id.slice(1) + ".qml"
                    visible: opacity > 0
                    opacity: current ? 1 : 0
                    enabled: current
                    transform: Translate { y: page.current ? 0 : 10; Behavior on y { NumberAnimation { duration: Theme.normal; easing.type: Easing.OutCubic } } }
                    Behavior on opacity { NumberAnimation { duration: page.current ? Theme.normal : Theme.quick } }
                    onLoaded: item.active = Qt.binding(() => page.current)
                }
            }
        }
        // What scrolls up dissolves before the edge of the window.
        Item {
            x: pages.x
            width: scene.width - x
            height: 84
            Loader {
                anchors.fill: parent
                active: Theme.glass
                sourceComponent: ShaderEffect {
                    property variant source: picture
                    property real solid: 0.22
                    property point origin: Qt.point(pages.x, 0)
                    property size size: Qt.size(width, height)
                    property size extent: Qt.size(scene.width, scene.height)
                    fragmentShader: "../shaders/fade.frag.qsb"
                }
            }
            Rectangle {
                anchors.fill: parent
                visible: !Theme.glass
                gradient: Gradient {
                    GradientStop { position: 0.22; color: Theme.ground }
                    GradientStop { position: 1; color: Qt.rgba(Theme.ground.r, Theme.ground.g, Theme.ground.b, 0) }
                }
            }
        }
    }

    Sidebar {
        id: sidebar
        x: 14; y: 14
        width: 236
        height: parent.height - 28
        tabs: window.tabs
        tab: window.tab
        onOpened: id => window.open(id)
        onSettingsWanted: settings.open = true
    }

    // Title of the page and what can be done from anywhere.
    GlassBar {
        id: titleBar
        x: sidebar.x + sidebar.width + 28
        y: 20
        width: pageTitle.implicitWidth + 40
        height: 46
        radius: 23
        frost: 9
        Label { id: pageTitle; anchors.centerIn: parent; strong: true; font.pixelSize: 16; text: window.tabs.find(t => t.id === window.tab).text }
    }
    GlassBar {
        anchors { right: parent.right; rightMargin: 28 }
        y: 20
        width: actions.width + 12
        height: 46
        radius: 23
        frost: 9
        Row {
            id: actions
            anchors.centerIn: parent
            spacing: 2
            IconButton { visible: !window.gaming; icon: "camera"; label: "Screenshot"; enabled: window.ready; onClicked: app.screenshot() }
            IconButton { visible: !window.gaming; icon: "file-down"; label: "Export report"; enabled: window.ready; onClicked: { exportDialog.currentFile = exportDialog.currentFolder + "/" + encodeURIComponent(app.reportName()); exportDialog.open() } }
            IconButton { icon: "refresh-cw"; label: window.gaming ? "Look again" : "Read again"; spinning: window.tab === "consoles" ? app.consoles.scanning : app.loading && !window.gaming; onClicked: window.reread() }
        }
    }

    Island {
        id: island
        anchors { left: titleBar.left; right: parent.right; rightMargin: 28; bottom: parent.bottom; bottomMargin: 20 }
    }
    Connections { target: app; function onNotice(kind, text) { island.show(kind, text) } }

    Item { id: overlay; anchors.fill: parent; z: 50 }
    // The Tab key must not leave an open sheet.
    onActiveFocusItemChanged: {
        if (!Theme.sheet || !activeFocusItem) return
        for (let item = activeFocusItem; item; item = item.parent)
            if (item === Theme.sheet) return
        Theme.sheet.forceActiveFocus()
    }

    SettingsSheet { id: settings }
    Sheet {
        id: leaving
        title: "Firmware is being installed"
        text: "Closing mobidiag does not stop it, but you will no longer see its progress. Do not disconnect the device until it has restarted."
        confirm: "Close anyway"
        property bool sure: false
        onAccepted: { sure = true; window.close() }
    }
    onClosing: event => {
        if (app.firmware.restoring && !leaving.sure) {
            event.accepted = false
            leaving.open = true
        }
    }

    FileDialog {
        id: exportDialog
        title: "Export report"
        fileMode: FileDialog.SaveFile
        nameFilters: ["JSON (*.json)"]
        onAccepted: app.exportReport(selectedFile)
    }

    Shortcut { sequences: [StandardKey.Refresh, "Ctrl+R"]; onActivated: window.reread() }
    Shortcut { sequence: "Ctrl+,"; onActivated: settings.open = !settings.open }
    Shortcut { sequences: [StandardKey.Quit]; onActivated: window.close() }
    Repeater {
        model: window.tabs
        Item {
            required property var modelData
            required property int index
            Shortcut { sequence: "Ctrl+" + (index + 1); onActivated: window.open(modelData.id) }
        }
    }
    // Focus rings appear with the Tab key and go with the mouse.
    Shortcut { sequence: "Tab"; enabled: !Theme.keyboard; onActivated: { Theme.keyboard = true; window.contentItem.nextItemInFocusChain().forceActiveFocus(Qt.TabFocusReason) } }
    PointHandler { onActiveChanged: if (active) Theme.keyboard = false }
}
