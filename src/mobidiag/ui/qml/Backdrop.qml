import QtQuick
import "."

// The picture behind everything. It shifts a little when the page changes, then rests.
Item {
    id: root
    property real phase: 0
    Behavior on phase { NumberAnimation { duration: Theme.slow * 1.4; easing.type: Easing.InOutCubic } }

    Loader {
        anchors.fill: parent
        active: Theme.glass
        sourceComponent: ShaderEffect {
            property real phase: root.phase
            property real aspect: width / Math.max(1, height)
            property real kind: Math.max(0, ["soft", "spheres", "waves"].indexOf(app.prefs.backdrop))
            property real light: Theme.dark ? 0 : 1
            property color ground: Theme.ground
            property color first: kind === 2 ? Theme.sheet1 : Theme.light1
            property color second: kind === 2 ? Theme.sheet2 : Theme.light2
            property color third: kind === 2 ? Theme.sheet3 : Theme.light3
            fragmentShader: "../shaders/backdrop.frag.qsb"
        }
    }
    Rectangle {
        anchors.fill: parent
        visible: !Theme.glass
        gradient: Gradient {
            GradientStop { position: 0; color: Theme.ground }
            GradientStop { position: 1; color: Theme.sheet1 }
        }
    }
}
