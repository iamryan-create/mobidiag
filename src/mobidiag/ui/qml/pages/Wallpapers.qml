import QtQuick
import QtQuick.Dialogs
import Mobidiag
import ".."

Item {
    id: root
    property bool active: false
    readonly property var page: app.wallpapers
    readonly property bool ready: app.device.ready === true
    readonly property bool ios: app.device.platform === "ios"
    readonly property var picture: page.current
    readonly property bool chosen: picture.title !== undefined
    readonly property string phone: app.device.title || "the phone"
    onActiveChanged: if (active) page.look(); else page.stopSharing()

    Item {
        id: body
        anchors { fill: parent; topMargin: 88; leftMargin: 28; rightMargin: 28; bottomMargin: 24 }

        // --- the catalogue ---
        GlassPane {
            id: catalogue
            width: parent.width - side.width - 18
            height: parent.height
            Item {
                id: tools
                x: 16; y: 16
                width: parent.width - 32
                height: Math.max(own.height, filters.height)
                Button { id: own; anchors.right: parent.right; text: "Your picture"; icon: "folder-open"; onClicked: files.open() }
                Flow {
                    id: filters
                    width: parent.width - own.width - 10
                    topPadding: 5
                    spacing: 6
                    Repeater {
                        model: [{ value: "", text: "All" }, { value: "photo", text: "Photos" }, { value: "drawing", text: "Drawings" }, { value: "light", text: "Light" }, { value: "dark", text: "Dark" }]
                        Chip {
                            required property var modelData
                            text: modelData.text
                            on: root.page.kind === modelData.value
                            onClicked: root.page.kind = modelData.value
                        }
                    }
                }
            }
            GridView {
                id: grid
                anchors { top: tools.bottom; topMargin: 14; left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 12; rightMargin: 4; bottomMargin: 10 }
                readonly property int columns: Math.max(3, Math.floor(width / 132))
                cellWidth: Math.floor(width / columns)
                cellHeight: Math.round((cellWidth - 8) * 1.9) + 34
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                model: root.page.pictures
                delegate: Press {
                    id: cell
                    required property var modelData
                    readonly property bool current: root.picture.name === modelData.name
                    width: grid.cellWidth - 8
                    height: grid.cellHeight - 8
                    focusRadius: 16
                    label: modelData.title + ", " + modelData.author
                    onClicked: root.page.choose(modelData.name)
                    Item {
                        id: frame
                        width: parent.width
                        height: parent.height - 24
                        scale: cell.down ? 0.97 : 1
                        Behavior on scale { NumberAnimation { duration: Theme.quick } }
                        RoundImage { anchors.fill: parent; source: cell.modelData.small; radius: 14 }
                        Rectangle { anchors { fill: parent; margins: cell.current ? -2 : 0 } radius: cell.current ? 16 : 14; color: "transparent"; border { width: cell.current ? 3 : 1; color: cell.current ? Theme.accent : cell.hovered ? Theme.edge : Theme.hairline } }
                    }
                    Label { anchors { top: frame.bottom; topMargin: 5; left: parent.left; right: parent.right } horizontalAlignment: Text.AlignHCenter; text: cell.modelData.title; font.pixelSize: Theme.tiny; color: cell.current ? Theme.ink : Theme.ink2 }
                }
            }
            DropArea {
                anchors.fill: parent
                keys: ["text/uri-list"]
                onDropped: event => { if (event.hasUrls) root.page.chooseFile(event.urls[0]) }
            }
        }

        // --- the chosen picture, on the phone ---
        Flickable {
            id: side
            anchors.right: parent.right
            width: Math.max(270, Math.min(370, parent.width * 0.4))
            height: parent.height
            contentHeight: about.height
            boundsBehavior: Flickable.StopAtBounds
            clip: contentHeight > height
            Pane {
                id: about
                width: parent.width
                spacing: 14
                Item {
                    width: parent.width
                    height: Math.max(230, Math.min(400, side.height - 330))
                    PhoneFigure {
                        id: figure
                        anchors.fill: parent
                        shape: root.page.shape
                        color: root.ready ? app.bodyColor : "#3a3f45"
                        photo: root.ready ? app.photo : null
                        android: root.ready ? (root.ios ? "" : app.device.os || "Android 1") : "Android 1"
                        picture: root.page.preview
                        focusX: root.page.focusX
                        Column {
                            x: figure.screenRect.x
                            y: figure.screenRect.y + figure.screenRect.height * 0.12
                            width: figure.screenRect.width
                            Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: Qt.formatTime(new Date(), "h:mm"); color: "#ffffff"; font.pixelSize: Math.max(14, figure.screenRect.width * 0.24); font.weight: Font.Medium; style: Text.Raised; styleColor: "#50000000" }
                        }
                    }
                    // The picture follows the pointer.
                    DragHandler {
                        id: drag
                        target: null
                        enabled: root.page.ready && root.page.room > 0.02
                        property real from: 0
                        onActiveChanged: if (active) from = root.page.focusX
                        onTranslationChanged: if (active) root.page.slide(from - translation.x / (root.page.room * figure.screenRect.width))
                    }
                    HoverHandler { cursorShape: drag.enabled ? (drag.active ? Qt.ClosedHandCursor : Qt.OpenHandCursor) : Qt.ArrowCursor }
                }
                Column {
                    visible: !root.chosen
                    width: parent.width
                    spacing: 6
                    Label { text: "Pick a wallpaper"; strong: true; font.pixelSize: Theme.heading }
                    Label { width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2; text: "Photos and drawings that are free to use, from KDE and elementary OS. Each shows its author and licence. A picture of yours works too: drop it on the list." }
                }
                Column {
                    visible: root.chosen
                    width: parent.width
                    spacing: 3
                    Label { width: parent.width; text: root.picture.title || ""; strong: true; font.pixelSize: Theme.heading }
                    Label { width: parent.width; text: root.picture.credit || ""; color: Theme.ink2; font.pixelSize: Theme.small; wrapMode: Text.Wrap }
                    Press {
                        visible: !!root.picture.licence
                        width: licence.implicitWidth; height: 18
                        focusRadius: 4
                        label: "Licence: " + (root.picture.licence || "")
                        enabled: !!root.picture.licenceUrl
                        onClicked: app.openUrl(root.picture.licenceUrl)
                        Label { id: licence; text: root.picture.licence || ""; color: Theme.ink3; font.pixelSize: Theme.tiny; font.underline: parent.hovered }
                    }
                }
                Column {
                    visible: root.chosen && root.page.room > 0.02
                    width: parent.width
                    spacing: 2
                    Label { text: "Which part to show"; color: Theme.ink2; font.pixelSize: Theme.small }
                    Slide { width: parent.width; label: "Which part to show"; value: root.page.focusX; onMoved: value => root.page.slide(value) }
                }
                Segmented {
                    id: place
                    visible: root.chosen && root.ready && !root.ios
                    value: "both"
                    options: [{ value: "both", text: "Both" }, { value: "home", text: "Home" }, { value: "lock", text: "Lock screen" }]
                    onPicked: choice => value = choice
                }
                Button {
                    visible: root.chosen && root.ready
                    width: parent.width
                    text: root.page.preparing ? "Getting the picture…" : root.ios ? "Send to " + root.phone : "Put on " + root.phone
                    icon: "arrow-down-to-line"
                    kind: "accent"
                    enabled: root.page.ready && !app.activity.running
                    onClicked: root.ios ? root.page.share() : root.page.put(place.value)
                }
                Label { visible: root.ios && root.chosen && root.ready; width: parent.width; wrapMode: Text.Wrap; color: Theme.ink3; font.pixelSize: Theme.tiny; text: "An iPhone lets only you change its wallpaper, so the last taps are yours." }
                Label { visible: root.chosen && !root.ready; width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2; text: "Connect a phone to put it there." }
                Button { visible: root.page.earlier; width: parent.width; text: "Put the earlier one back"; icon: "rotate-ccw"; enabled: !app.activity.running; onClicked: root.page.restore() }
            }
        }
    }
    FileDialog {
        id: files
        title: "Choose a picture"
        nameFilters: ["Pictures (*.jpg *.jpeg *.png *.webp *.bmp)", "All files (*)"]
        onAccepted: root.page.chooseFile(selectedFile)
    }
    Sheet {
        id: hand
        open: root.page.code !== ""
        title: "On the " + (root.phone.startsWith("iPad") ? "iPad" : "iPhone")
        text: "It has to be on the same Wi-Fi as this computer."
        onClosed: root.page.stopSharing()
        Row {
            width: parent.width
            spacing: 22
            Rectangle {
                width: 176; height: 176; radius: 16
                color: "#ffffff"
                Image { anchors { fill: parent; margins: 6 } source: root.page.code; smooth: false; fillMode: Image.PreserveAspectFit; Accessible.name: "QR code of " + root.page.link }
            }
            Column {
                width: parent.width - 198
                spacing: 12
                Repeater {
                    model: ["Point the Camera at the code and open the page.", "Touch and hold the picture, then Save to Photos.", "In Photos: Share, then Use as Wallpaper."]
                    Row {
                        required property int index
                        required property string modelData
                        width: parent.width
                        spacing: 10
                        Label { width: 12; text: index + 1; color: Theme.accent; font.weight: Font.DemiBold }
                        Label { width: parent.width - 22; wrapMode: Text.Wrap; text: modelData }
                    }
                }
            }
        }
        Label { width: parent.width; wrapMode: Text.WrapAnywhere; color: Theme.ink3; font.pixelSize: Theme.tiny; text: "Or type " + root.page.link + ". The page closes with this window." }
        Button { anchors.right: parent.right; text: "Done"; kind: "accent"; onClicked: root.page.stopSharing() }
    }
}
