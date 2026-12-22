import QtQuick
import QtQuick.Dialogs
import ".."

Item {
    id: root
    property bool active: false
    readonly property var page: app.copies
    readonly property bool ios: app.device.platform === "ios"

    component Place: Rectangle {
        id: place
        property string path: ""
        signal change()
        width: parent.width
        height: 48
        radius: 14
        color: Theme.well
        Icon { x: 15; name: "folder"; color: Theme.ink3; anchors.verticalCenter: parent.verticalCenter }
        Label { anchors { left: parent.left; leftMargin: 43; right: button.left; rightMargin: 10; verticalCenter: parent.verticalCenter } text: place.path; elide: Text.ElideMiddle }
        Button { id: button; anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter } text: "Change"; onClicked: place.change() }
    }

    ScrollPage {
        anchors.fill: parent
        maximumWidth: 720
        visible: app.device.ready === true && root.visible

        Pane {
            width: parent.width
            title: "Photos and videos"
            icon: "images"
            spacing: 16
            Label {
                width: parent.width
                wrapMode: Text.Wrap
                color: Theme.ink2
                text: "Copies the camera folder with its dates. Files that are already on this computer are skipped, so you can run it again to add only the new ones. Nothing is deleted from the phone."
                    + (root.ios ? " Photos kept only in iCloud are not on the device and cannot be copied." : "")
            }
            Place { path: root.page.photosFolder; onChange: photosFolder.open() }
            Row {
                spacing: 10
                Button { text: "Copy photos"; icon: "download"; kind: "accent"; enabled: !app.activity.running; onClicked: root.page.copyPhotos() }
                Button { text: "Open folder"; icon: "folder-open"; onClicked: root.page.openFolder("photos") }
            }
            Label { visible: text; width: parent.width; wrapMode: Text.Wrap; text: root.page.result; font.weight: Font.Medium }
        }

        Pane {
            width: parent.width
            visible: root.ios
            title: "Full backup"
            icon: "archive"
            corner: Label { text: root.page.lastBackup ? "Last one: " + root.page.lastBackup : ""; color: Theme.ink2; font.pixelSize: Theme.small }
            spacing: 16
            Label {
                width: parent.width
                wrapMode: Text.Wrap
                color: Theme.ink2
                text: "Everything Apple includes in a local backup: messages, settings, photos, app data. It is in Apple's own format, so Finder or iTunes can put it back. The first one takes a while; the next ones add only what changed."
            }
            Row {
                width: parent.width
                spacing: 10
                Icon { y: 1; name: root.page.encrypted ? "lock" : "lock-open"; size: 17; color: root.page.encrypted ? Theme.good : Theme.ink3 }
                Label {
                    width: parent.width - 27
                    wrapMode: Text.Wrap
                    color: Theme.ink2
                    text: root.page.encrypted ? "This device encrypts its backups: they include saved passwords and Health data, and can be opened only with the backup password you chose."
                        : "This device does not encrypt its backups: saved passwords and Health data are left out, and anyone who can read the folder can read the rest."
                }
            }
            Place { path: root.page.backupFolder; onChange: backupFolder.open() }
            Row {
                spacing: 10
                Button { text: "Back up now"; icon: "archive"; kind: "accent"; enabled: !app.activity.running; onClicked: root.page.backUp() }
                Button { text: "Open folder"; icon: "folder-open"; onClicked: root.page.openFolder("backup") }
            }
        }
    }
    FolderDialog { id: photosFolder; title: "Choose where the photos go"; onAccepted: root.page.setFolder("photos", selectedFolder) }
    FolderDialog { id: backupFolder; title: "Choose where the backups go"; onAccepted: root.page.setFolder("backup", selectedFolder) }
    NeedsDevice {}
}
