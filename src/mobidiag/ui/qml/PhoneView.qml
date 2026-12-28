import QtQuick
import Mobidiag
import "."

// The selected device to scale. A click turns it round.
Item {
    id: root
    property bool turned: false
    property var device: app.device
    readonly property bool hasBack: device.platform === "ios"
    onDeviceChanged: if (!hasBack) turned = false

    // Contact shadow on the page.
    Repeater {
        model: 7
        Rectangle {
            required property int index
            readonly property rect body: front.bodyRect
            x: front.x + body.x - index * 3 + 5
            y: front.y + body.y - index * 3 + 16
            width: body.width + index * 6 - 10
            height: body.height + index * 6 - 6
            radius: front.corner + index * 3
            color: Qt.rgba(0, 0, 0, Theme.dark ? 0.060 : 0.022)
        }
    }
    Flipable {
        id: flip
        anchors.fill: parent
        front: PhoneFigure {
            id: front
            anchors.fill: parent
            shape: app.shape
            color: app.bodyColor
            photo: app.photo
            android: root.device.platform === "android" ? root.device.os || "Android 1" : ""
            Item {
                x: front.screenRect.x
                y: front.screenRect.y
                width: front.screenRect.width
                height: front.screenRect.height
                visible: !!root.device.battery && root.device.battery.level >= 0
                Rectangle {
                    visible: front.wallpapered
                    anchors { fill: charge; leftMargin: -14; rightMargin: -14; topMargin: -4; bottomMargin: -8 }
                    radius: 18
                    color: Qt.rgba(0, 0, 0, 0.42)
                }
                Column {
                    id: charge
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: parent.height * (front.rear ? 0.46 : 0.17)
                    spacing: 0
                    Label {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: root.device.battery ? root.device.battery.level + "%" : ""
                        color: "#ffffff"
                        font.pixelSize: Math.max(12, front.screenRect.width * 0.25)
                        font.weight: Font.Medium
                    }
                    Label {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: Math.min(implicitWidth, front.screenRect.width * 0.86)
                        text: root.device.battery ? root.device.battery.power : ""
                        color: "#c9d3d4"
                        font.pixelSize: Math.max(9, front.screenRect.width * 0.062)
                    }
                }
            }
        }
        back: PhoneFigure {
            anchors.fill: parent
            shape: app.shape
            color: app.bodyColor
            back: true
        }
        transform: Rotation {
            id: turn
            origin.x: flip.width / 2
            origin.y: flip.height / 2
            axis { x: 0; y: 1; z: 0 }
            angle: root.turned ? 180 : 0
            Behavior on angle { NumberAnimation { duration: Theme.motion ? 620 : 0; easing.type: Easing.InOutCubic } }
        }
    }
    HoverHandler { cursorShape: root.hasBack ? Qt.PointingHandCursor : Qt.ArrowCursor }
    TapHandler { enabled: root.hasBack; onTapped: root.turned = !root.turned }
}
