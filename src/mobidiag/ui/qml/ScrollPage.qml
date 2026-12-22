import QtQuick
import QtQuick.Controls.Basic as Basic
import "."

// A page that scrolls under the floating bars.
Flickable {
    id: root
    default property alias content: column.data
    property alias spacing: column.spacing
    property real side: 28
    property real maximumWidth: 1040
    contentWidth: width
    contentHeight: column.height + topInset + bottomInset
    readonly property real topInset: 88
    readonly property real bottomInset: 104
    boundsBehavior: Flickable.StopAtBounds
    clip: false
    onContentYChanged: if (visible) Theme.scroll = contentY
    onVisibleChanged: if (visible) Theme.scroll = contentY

    Column {
        id: column
        y: root.topInset
        x: root.side
        width: Math.min(root.width - 2 * root.side, root.maximumWidth)
        spacing: 18
    }
    Basic.ScrollBar.vertical: Basic.ScrollBar {
        id: bar
        topPadding: 90
        bottomPadding: 16
        rightPadding: 5
        policy: root.contentHeight > root.height ? Basic.ScrollBar.AsNeeded : Basic.ScrollBar.AlwaysOff
        contentItem: Rectangle {
            implicitWidth: 5
            radius: 2.5
            color: Theme.ink3
            opacity: bar.active ? 0.6 : 0
            Behavior on opacity { NumberAnimation { duration: Theme.normal } }
        }
    }
}
