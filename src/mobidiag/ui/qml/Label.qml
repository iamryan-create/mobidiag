import QtQuick
import "."

Text {
    property bool strong: false
    color: Theme.ink
    font.family: Theme.font
    font.pixelSize: Theme.body
    font.weight: strong ? Font.DemiBold : Font.Normal
    font.features: ({ "tnum": 1 })
    renderType: Text.QtRendering
    textFormat: Text.PlainText
    elide: wrapMode === Text.NoWrap ? Text.ElideRight : Text.ElideNone
    lineHeight: wrapMode === Text.NoWrap ? 1 : 1.25
}
