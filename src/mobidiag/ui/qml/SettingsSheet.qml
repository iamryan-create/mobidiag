import QtQuick
import "."

Sheet {
    id: root
    title: "Settings"
    sheetWidth: 580

    component Line: Item {
        property string text: ""
        property string detail: ""
        default property alias control: holder.data
        width: parent.width
        height: Math.max(38, texts.height + 8)
        Column {
            id: texts
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width - holder.width - 16
            Label { text: parent.parent.text; font.weight: Font.Medium }
            Label { visible: text; text: parent.parent.detail; color: Theme.ink3; font.pixelSize: Theme.small; width: parent.width; wrapMode: Text.Wrap }
        }
        Item { id: holder; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: childrenRect.width; height: childrenRect.height }
    }

    Line {
        text: "Appearance"
        Segmented {
            options: [{ value: "system", text: "System" }, { value: "light", text: "Light" }, { value: "dark", text: "Dark" }]
            value: app.prefs.theme
            onPicked: value => app.prefs.theme = value
        }
    }
    Line {
        text: "Background"
        Segmented {
            enabled: Theme.shaders
            options: [{ value: "soft", text: "Soft" }, { value: "spheres", text: "Spheres" }, { value: "waves", text: "Waves" }]
            value: app.prefs.backdrop
            onPicked: value => app.prefs.backdrop = value
        }
    }
    Line {
        text: "Glass"
        detail: Theme.shaders ? "Turn it off on slow graphics cards." : "Not available: the window is drawn without a graphics card."
        Toggle { checked: Theme.glass; enabled: Theme.shaders; label: "Glass"; onToggled: value => app.prefs.glass = value }
    }
    Line {
        text: "Movement"
        detail: "Transitions between pages and controls."
        Toggle { checked: app.prefs.motion; label: "Movement"; onToggled: value => app.prefs.motion = value }
    }
    Line {
        text: "Photos"
        detail: "Of the phone and of each iOS version, where there are any. The Apple ones come from AppleDB, which sees the model."
        Toggle { checked: app.prefs.photos; label: "Photos"; onToggled: value => app.prefs.photos = value }
    }
    Rectangle { width: parent.width; height: 1; color: Theme.hairline }
    Line {
        text: "Made by " + app.author
        detail: "mobidiag " + app.version
        Button { text: "GitHub profile"; icon: "arrow-up-right"; onClicked: app.openUrl(app.authorUrl) }
    }
    Label {
        width: parent.width
        wrapMode: Text.Wrap
        color: Theme.ink2
        font.pixelSize: Theme.small
        text: "mobidiag is free software under the GNU GPL, version 3 or later. It sends nothing about you or your phone. "
            + "With photos on, AppleDB is asked for the picture of your iPhone, and Wikimedia Commons for those of the consoles. The Firmware page asks ipsw.me and AppleDB about its model and build; the Ringtones page downloads the sound you choose from GitHub. "
            + "The Consoles page asks the local network which consoles are there, and nothing beyond it."
    }
    Label {
        width: parent.width
        wrapMode: Text.Wrap
        color: Theme.ink3
        font.pixelSize: Theme.small
        text: "Jailbreak and colour data: AppleDB (MIT). Photos of Apple devices and iOS pictures: Apple, through AppleDB. Pixel frames: Android Open Source Project (Apache 2.0). Photos of consoles: Wikimedia Commons, author and licence below each. Icons: Lucide (ISC). Typeface: Instrument Sans (OFL). Each ringtone shows its author and licence."
    }
    Row {
        spacing: 10
        Button { text: "Source code"; icon: "arrow-up-right"; onClicked: app.openUrl(app.repositoryUrl) }
        Button { text: "Report a problem"; icon: "arrow-up-right"; onClicked: app.openUrl(app.repositoryUrl + "/issues") }
    }
    Button { anchors.right: parent.right; text: "Done"; kind: "accent"; onClicked: root.open = false }
}
