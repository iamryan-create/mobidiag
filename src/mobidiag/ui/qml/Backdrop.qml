import QtQuick
import "."

// The coloured sheets behind everything. They shift a little when the page changes, then rest.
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
            property real glow: Theme.dark ? 0.75 : 0.06
            property real depth: Theme.dark ? 0.70 : 0.93
            property color ground: Theme.ground
            property color first: Theme.sheet1
            property color second: Theme.sheet2
            property color third: Theme.sheet3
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
