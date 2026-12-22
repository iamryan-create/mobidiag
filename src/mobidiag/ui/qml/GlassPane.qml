import QtQuick
import "."

// Glass resting on the page: it refracts the backdrop, which is smooth, so one shared picture of
// it serves every pane.
Item {
    id: root
    property real radius: Theme.paneRadius
    property color tint: Theme.paneTint
    default property alias content: inner.data

    property point origin: Qt.point(0, 0)
    function place() {
        if (Theme.scene)
            origin = mapToItem(Theme.scene, 0, 0)
    }
    Connections { target: Theme; function onScrollChanged() { root.place() } }
    onXChanged: Qt.callLater(place)
    onYChanged: Qt.callLater(place)
    onWidthChanged: Qt.callLater(place)
    onHeightChanged: Qt.callLater(place)
    onVisibleChanged: Qt.callLater(place)
    Component.onCompleted: Qt.callLater(place)

    Loader {
        anchors.fill: parent
        active: Theme.glass && Theme.backdrop !== null
        sourceComponent: ShaderEffect {
            property variant source: Theme.backdrop
            property real radius: root.radius
            property real bezel: 16
            property real strength: 26
            property real dispersion: 0.14
            property real frost: 0
            property real lod: 0
            property real shine: Theme.dark ? 0.85 : 1.2
            property size size: Qt.size(width, height)
            property point origin: root.origin
            property size extent: Theme.scene ? Qt.size(Theme.scene.width, Theme.scene.height) : Qt.size(1, 1)
            property color tint: root.tint
            fragmentShader: "../shaders/glass.frag.qsb"
        }
    }
    Rectangle {
        anchors.fill: parent
        visible: !Theme.glass
        radius: root.radius
        color: Theme.paneFlat
        border.color: Theme.hairline
    }
    Item { id: inner; anchors.fill: parent }
}
