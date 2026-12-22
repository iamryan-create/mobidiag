import QtQuick
import "."

Image {
    property string name: ""
    property color color: Theme.ink
    property int size: 18
    width: size
    height: size
    sourceSize: Qt.size(size, size)
    source: name ? "image://icons/" + name + "/" + Theme.hex(color) : ""
}
