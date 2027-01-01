import QtQuick
import QtQuick.Window
import Mobidiag
import ".."

Item {
    id: root
    property bool active: false
    readonly property var page: app.keyboards
    onActiveChanged: page.active = active
    Component.onDestruction: if (root.page) root.page.active = false

    ScrollPage {
        anchors.fill: parent

        Pane {
            id: test
            width: parent.width
            padding: 24
            spacing: 18
            Item {
                width: parent.width
                height: Math.max(words.height, buttons.height)
                Column {
                    id: words
                    width: parent.width - buttons.width - 20
                    spacing: 4
                    Label {
                        width: parent.width
                        strong: true
                        font.pixelSize: 22
                        wrapMode: Text.Wrap
                        text: !root.page.running ? "Test every key"
                            : root.page.left > 0 ? root.page.left + (root.page.left === 1 ? " key" : " keys") + " still to press" : "They all answer"
                    }
                    Label {
                        width: parent.width
                        wrapMode: Text.Wrap
                        color: Theme.ink2
                        text: root.page.running ? "The keys only light up now. Hold Esc for two seconds to stop."
                            : "Press each key once and it lights up. What you type is not kept."
                    }
                }
                Row {
                    id: buttons
                    anchors { right: parent.right; top: parent.top }
                    spacing: 6
                    IconButton { visible: root.page.tried.length > 0 || root.page.absent.length > 0; icon: "rotate-ccw"; label: "Start over"; onClicked: root.page.startOver() }
                    Button {
                        text: root.page.running ? "Stop" : root.page.tried.length ? "Go on" : "Start"
                        icon: root.page.running ? "square" : "keyboard"
                        kind: root.page.running ? "plain" : "accent"
                        onClicked: root.page.running ? root.page.stop() : root.page.start(root.Window.window)
                    }
                }
            }
            KeyboardFigure {
                id: figure
                width: Math.min(parent.width, ratio * 340)
                height: width / ratio
                anchors.horizontalCenter: parent.horizontalCenter
                language: root.page.language
                size: root.page.size
                pressed: root.page.pressed
                tried: root.page.tried
                bounced: root.page.bounced
                absent: root.page.absent
                family: Theme.font
                ink: Theme.ink
                quiet: Theme.ink3
                edge: Theme.dark ? Qt.rgba(1, 1, 1, 0.16) : Qt.rgba(0, 0, 0, 0.16)
                well: Theme.well
                lit: Theme.faint(Theme.accent, Theme.dark ? 0.26 : 0.18)
                accent: Theme.accent
                accentInk: Theme.accentInk
                mark: Theme.warning
                Accessible.role: Accessible.Graphic
                Accessible.name: "Drawing of the keyboard, " + root.page.tried.length + " keys have answered"
                TapHandler { onTapped: point => root.page.toggle(figure.keyAt(point.position.x, point.position.y)) }
            }
            Label {
                width: parent.width
                wrapMode: Text.Wrap
                color: Theme.ink3
                font.pixelSize: Theme.small
                text: "Click a key that your keyboard does not have, and it is left out. Fn, Print Screen, Scroll Lock and Pause are not drawn: the keyboard or the system keeps them for itself."
            }
        }

        Pane {
            width: parent.width
            title: "What it found"
            icon: "list-checks"
            visible: root.page.findings.length > 0
            Grid {
                id: findings
                width: parent.width
                columns: width > 640 ? 2 : 1
                columnSpacing: 30
                Repeater {
                    model: root.page.findings
                    StatusLine {
                        required property var modelData
                        check: modelData
                        width: (findings.width - (findings.columns - 1) * findings.columnSpacing) / findings.columns
                    }
                }
            }
        }

        Pane {
            width: parent.width
            title: "Your keyboard"
            icon: "keyboard"
            spacing: 18
            Column {
                width: parent.width
                spacing: 12
                Segmented { options: root.page.sizes; value: root.page.size; onPicked: value => root.page.size = value }
                Flow {
                    width: parent.width
                    spacing: 6
                    Repeater {
                        model: root.page.languages
                        Chip {
                            required property var modelData
                            text: modelData.text
                            on: modelData.value === root.page.language
                            onClicked: root.page.language = modelData.value
                        }
                    }
                }
            }
            Grid {
                id: connected
                width: parent.width
                visible: root.page.keyboards.length > 0
                columns: width > 640 && root.page.keyboards.length > 1 ? 2 : 1
                columnSpacing: 40
                rowSpacing: 18
                Repeater {
                    model: root.page.keyboards
                    Column {
                        required property var modelData
                        width: (connected.width - (connected.columns - 1) * connected.columnSpacing) / connected.columns
                        spacing: 6
                        Label { width: parent.width; text: modelData.name; strong: true; wrapMode: Text.Wrap }
                        Rows { width: parent.width; rows: modelData.rows; labelWidth: 112 }
                    }
                }
            }
            Label {
                visible: root.page.keyboards.length > 1
                width: parent.width
                wrapMode: Text.Wrap
                color: Theme.ink3
                font.pixelSize: Theme.small
                text: "Keys of all of them count in the test: the system does not say which keyboard a key belongs to."
            }
        }
    }
}
