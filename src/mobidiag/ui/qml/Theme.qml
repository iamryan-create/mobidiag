pragma Singleton
import QtQuick

// Colours, sizes and timings. Plain black or plain white, with one colour for what can be used or measured:
// the one chosen in the settings, or that of the selected phone.
QtObject {
    readonly property bool dark: app.prefs.dark
    // Set by the window: false on the software renderer, which cannot run shaders.
    property bool shaders: true
    readonly property bool glass: shaders && app.prefs.glass
    readonly property bool motion: app.prefs.motion

    property Item scene: null
    // Where sheets go: above the scene, or the glass would look at itself.
    property Item overlay: null
    property Item sheet: null

    readonly property color device: app.bodyColor
    // Grey, black and white phones say nothing about hue: sea green then.
    readonly property bool coloured: device.hslSaturation > 0.10 && device.hslLightness > 0.06 && device.hslLightness < 0.95
    readonly property real hue: coloured ? device.hslHue : 0.49
    readonly property color ground: dark ? "#000000" : "#ffffff"

    readonly property color ink: dark ? "#f5f5f5" : "#111111"
    readonly property color ink2: dark ? "#bdbdbd" : "#454545"
    readonly property color ink3: dark ? "#9c9c9c" : "#5e5e5e"
    readonly property color hairline: dark ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(0, 0, 0, 0.09)
    readonly property color hover: dark ? Qt.rgba(1, 1, 1, 0.07) : Qt.rgba(0, 0, 0, 0.05)
    readonly property color chosen: faint(accent, dark ? 0.20 : 0.13)
    readonly property color chosenEdge: faint(accent, dark ? 0.45 : 0.35)
    readonly property color well: dark ? Qt.rgba(1, 1, 1, 0.06) : Qt.rgba(0, 0, 0, 0.045)
    function faint(color, share) { return Qt.rgba(color.r, color.g, color.b, share) }

    readonly property color accent: app.prefs.accentColor !== "" ? app.prefs.accentColor
        : dark ? Qt.hsla(hue, 0.55, 0.72, 1) : Qt.hsla(hue, 0.62, 0.27, 1)
    readonly property color accentInk: dark ? "#0b0b0b" : "#ffffff"

    readonly property color pane: dark ? "#0d0d0d" : "#fafafa"
    readonly property color edge: faint(accent, dark ? 0.50 : 0.40)
    // Laid over what passes behind the glass.
    readonly property color barTint: dark ? Qt.rgba(0.04, 0.04, 0.04, 0.62) : Qt.rgba(1, 1, 1, 0.55)
    readonly property color sheetTint: dark ? Qt.rgba(0.05, 0.05, 0.05, 0.88) : Qt.rgba(1, 1, 1, 0.90)

    readonly property color good: dark ? "#2fc54a" : "#0a7a1a"
    readonly property color warning: dark ? "#fbb315" : "#8f5d00"
    readonly property color critical: dark ? "#f26d6e" : "#cf2f30"
    function status(name) {
        return name === "ok" ? good : name === "warning" ? warning : name === "critical" ? critical : ink3
    }
    function statusIcon(name) {
        return name === "ok" ? "circle-check" : name === "warning" ? "triangle-alert" : name === "critical" ? "octagon-alert" : "info"
    }

    // Parts of a whole, in a fixed order that stays apart for colour-blind readers.
    readonly property var series: dark ? ["#338ced", "#e76624", "#00a888", "#d28e05", "#7d8890"]
                                       : ["#257de0", "#f47230", "#00b894", "#f2a600", "#87939a"]

    readonly property string font: "Instrument Sans"
    readonly property int title: 32
    readonly property int heading: 19
    readonly property int body: 14
    readonly property int small: 13
    readonly property int tiny: 12

    readonly property int paneRadius: 22
    readonly property int quick: motion ? 140 : 0
    readonly property int normal: motion ? 260 : 0
    readonly property int slow: motion ? 900 : 0

    // Focus rings are shown once the keyboard is used.
    property bool keyboard: false

    // "#rrggbb" of any colour, for addresses of icons.
    function hex(color) {
        const part = v => Math.round(v * 255).toString(16).padStart(2, "0")
        return part(color.r) + part(color.g) + part(color.b)
    }
}
