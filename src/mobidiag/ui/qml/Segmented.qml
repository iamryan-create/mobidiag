import QtQuick
import "."

// A few choices side by side, with a lens that slides to the chosen one.
Rectangle {
    id: root
    property var options: []   // [{ value, text }]
    property string value: ""
    signal picked(string value)
    implicitHeight: 34
    implicitWidth: row.implicitWidth + 6
    radius: height / 2
    color: Theme.well
    readonly property Item chosen: {
        for (let i = 0; i < repeater.count; ++i)
            if (options[i].value === value)
                return repeater.itemAt(i)
        return null
    }
    Rectangle {
        visible: root.chosen !== null
        x: row.x + (root.chosen ? root.chosen.x : 0)
        width: root.chosen ? root.chosen.width : 0
        y: 3
        height: parent.height - 6
        radius: height / 2
        color: Theme.dark ? Qt.rgba(1, 1, 1, 0.16) : "#ffffff"
        border.color: Theme.dark ? Qt.rgba(1, 1, 1, 0.14) : Qt.rgba(0, 0, 0, 0.05)
        Behavior on x { NumberAnimation { duration: Theme.normal; easing.type: Easing.OutBack; easing.overshoot: 0.7 } }
        Behavior on width { NumberAnimation { duration: Theme.normal; easing.type: Easing.OutCubic } }
    }
    Row {
        id: row
        x: 3
        height: parent.height
        Repeater {
            id: repeater
            model: root.options
            Press {
                required property var modelData
                label: modelData.text
                width: text.implicitWidth + 26
                height: row.height
                onClicked: root.picked(modelData.value)
                Accessible.role: Accessible.RadioButton
                Accessible.checked: modelData.value === root.value
                Label {
                    id: text
                    anchors.centerIn: parent
                    text: modelData.text
                    font.pixelSize: Theme.small
                    font.weight: Font.Medium
                    color: modelData.value === root.value ? Theme.ink : Theme.ink2
                }
            }
        }
    }
}
