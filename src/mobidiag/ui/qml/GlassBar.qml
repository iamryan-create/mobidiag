import QtQuick
import "."

// Glass floating over the page: it takes a live picture of whatever passes behind it.
Item {
    id: root
    property real radius: 24
    property color tint: Theme.barTint
    property real frost: 14
    property real strength: 34
    property real bezel: 20
    property bool shadow: true
    default property alias content: inner.data

    // Kept around the picture so that the rim has something to bend.
    readonly property int margin: 28
    property point origin: Qt.point(0, 0)
    function place() {
        if (Theme.scene)
            origin = mapToItem(Theme.scene, 0, 0)
    }
    onXChanged: place()
    onYChanged: place()
    onWidthChanged: place()
    onHeightChanged: place()
    onVisibleChanged: place()
    Connections { target: Theme.scene; function onWidthChanged() { Qt.callLater(root.place) } function onHeightChanged() { Qt.callLater(root.place) } }
    Component.onCompleted: Qt.callLater(place)

    // A soft shadow from stacked outlines: cheap, and it needs no blur pass.
    Repeater {
        model: root.shadow ? 5 : 0
        Rectangle {
            required property int index
            anchors.fill: parent
            anchors.margins: -index * 2 - 1
            anchors.topMargin: -index * 2 + 5
            anchors.bottomMargin: -index * 2 - 7
            radius: root.radius + index * 2 + 1
            color: "transparent"
            border.width: 3
            border.color: Qt.rgba(0, 0, 0, (Theme.dark ? 0.085 : 0.028) * (1 - index / 5))
        }
    }
    Loader {
        anchors.fill: parent
        active: Theme.glass && root.visible && root.width > 1 && root.height > 1
        sourceComponent: Item {
            ShaderEffectSource {
                id: grab
                visible: false
                sourceItem: Theme.scene
                sourceRect: Qt.rect(root.origin.x - root.margin, root.origin.y - root.margin,
                                    root.width + 2 * root.margin, root.height + 2 * root.margin)
                textureSize: Qt.size(Math.max(1, Math.round(sourceRect.width)), Math.max(1, Math.round(sourceRect.height)))
                mipmap: true
                smooth: true
                live: true
            }
            ShaderEffect {
                anchors.fill: parent
                property variant source: grab
                property real radius: root.radius
                property real bezel: root.bezel
                property real strength: root.strength
                property real dispersion: 0.16
                property real frost: root.frost
                property real lod: root.frost > 0 ? 2.2 : 0
                property real shine: Theme.dark ? 1.0 : 1.35
                property size size: Qt.size(width, height)
                property point origin: Qt.point(root.margin, root.margin)
                property size extent: Qt.size(root.width + 2 * root.margin, root.height + 2 * root.margin)
                property color tint: root.tint
                fragmentShader: "../shaders/glass.frag.qsb"
            }
        }
    }
    Rectangle {
        anchors.fill: parent
        visible: !Theme.glass
        radius: root.radius
        color: Theme.pane
    }
    Rectangle { anchors.fill: parent; radius: root.radius; color: "transparent"; border.color: Theme.edge }
    Item { id: inner; anchors.fill: parent }
}
