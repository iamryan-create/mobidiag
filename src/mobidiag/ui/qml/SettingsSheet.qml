import QtQuick
import "."

Sheet {
    id: root
    title: "Settings"
    sheetWidth: 640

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
        text: "Background"
        Segmented {
            options: [{ value: "system", text: "System" }, { value: "dark", text: "Black" }, { value: "light", text: "White" }]
            value: app.prefs.theme
            onPicked: value => app.prefs.theme = value
        }
    }
    Line {
        text: "Colour"
        detail: app.prefs.accent === "phone" ? "That of the selected phone" : app.prefs.accents.find(a => a.value === app.prefs.accent).text
        Row {
            spacing: 4
            Repeater {
                model: app.prefs.accents
                Press {
                    id: swatch
                    required property var modelData
                    readonly property bool chosen: modelData.value === app.prefs.accent
                    label: modelData.text
                    width: 32; height: 32
                    onClicked: app.prefs.accent = modelData.value
                    Accessible.role: Accessible.RadioButton
                    Accessible.checked: chosen
                    Rectangle {
                        anchors.fill: parent; radius: width / 2; color: "transparent"
                        border.width: 2; border.color: swatch.chosen ? Theme.ink : "transparent"
                    }
                    Rectangle {
                        anchors.centerIn: parent; width: 22; height: 22; radius: 11
                        color: swatch.modelData.color || "transparent"
                        border.color: swatch.modelData.color ? "transparent" : Theme.ink3
                        Icon { visible: !swatch.modelData.color; anchors.centerIn: parent; name: "smartphone"; size: 14; color: Theme.ink2 }
                    }
                }
            }
        }
    }
    Line {
        text: "Glass"
        detail: Theme.shaders ? "What passes behind the bars shows through. Turn it off on slow graphics cards." : "Not available: the window is drawn without a graphics card."
        Toggle { checked: Theme.glass; enabled: Theme.shaders; label: "Glass"; onToggled: value => app.prefs.glass = value }
    }
    Line {
        text: "Movement"
        detail: "Transitions between pages and controls."
        Toggle { checked: app.prefs.motion; label: "Movement"; onToggled: value => app.prefs.motion = value }
    }
    Line {
        text: "Photos"
        detail: "Of the phone, the controller and each iOS version, where there are any. The Apple ones come from AppleDB, which sees the model."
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
            + "“Check for updates” asks GitHub for the newest version, and only when you press it. The Consoles page asks the local network which consoles are there, and nothing beyond it."
    }
    Label {
        width: parent.width
        wrapMode: Text.Wrap
        color: Theme.ink3
        font.pixelSize: Theme.small
        text: "Jailbreak and colour data: AppleDB (MIT). Photos of Apple devices and iOS pictures: Apple, through AppleDB. Nexus and Pixel frames, wallpapers and easter eggs of Android: Android Open Source Project (Apache 2.0). Photos of other phones, controllers and consoles: Wikimedia Commons, author and licence below each. Icons: Lucide (ISC). Typeface: Instrument Sans (OFL). Each ringtone shows its author and licence."
    }
    Row {
        spacing: 10
        Button { text: "Source code"; icon: "arrow-up-right"; onClicked: app.openUrl(app.repositoryUrl) }
        Button { text: "Report a problem"; icon: "arrow-up-right"; onClicked: app.openUrl(app.repositoryUrl + "/issues") }
    }
    Button { anchors.right: parent.right; text: "Done"; kind: "accent"; onClicked: root.open = false }
}
