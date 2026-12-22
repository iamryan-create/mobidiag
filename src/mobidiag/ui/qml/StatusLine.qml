import QtQuick
import "."

// One check: its state as icon and colour, its name and what was found.
Item {
    id: root
    property var check: ({})
    height: Math.max(40, texts.height + 18)
    Icon { id: mark; y: 11; name: Theme.statusIcon(root.check.status); color: Theme.status(root.check.status); size: 18 }
    Column {
        id: texts
        y: 10
        anchors { left: mark.right; leftMargin: 12; right: parent.right }
        spacing: 2
        Label { width: parent.width; text: root.check.name; font.weight: Font.Medium }
        Label { width: parent.width; text: root.check.message; color: Theme.ink2; font.pixelSize: Theme.small; wrapMode: Text.Wrap }
    }
}
