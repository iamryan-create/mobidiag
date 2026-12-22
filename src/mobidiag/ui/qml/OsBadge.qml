import QtQuick
import "."

// The number of a system on its background: the maker's picture when there is one, else drawn here.
Item {
    id: root
    property string version: ""
    property url source: ""
    property bool dimmed: false
    readonly property string number: (version.match(/\d+/) || [""])[0]
    // Far apart from one number to the next, and always the same for each.
    readonly property real hue: (0.58 + Number(number) * 0.137) % 1
    width: 36
    height: width
    visible: number !== ""
    opacity: dimmed ? 0.45 : 1
    Accessible.role: Accessible.Graphic
    Accessible.name: "Version " + number

    Image {
        id: picture
        anchors.fill: parent
        source: root.source
        sourceSize: Qt.size(352, 352)
        mipmap: true
        asynchronous: true
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: parent.width * 0.045
        visible: picture.status !== Image.Ready
        radius: width * 0.25
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.hsla(root.hue, 0.62, 0.56, 1) }
            GradientStop { position: 1; color: Qt.hsla((root.hue + 0.10) % 1, 0.60, 0.34, 1) }
        }
        Label {
            anchors.centerIn: parent
            text: root.number
            color: "#ffffff"
            font.pixelSize: parent.width * 0.54
            font.weight: Font.Medium
        }
    }
}
