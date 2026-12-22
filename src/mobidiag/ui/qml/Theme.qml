pragma Singleton
import QtQuick

// Colours, sizes and timings. The palette follows the colour of the selected phone.
QtObject {
    readonly property bool dark: app.prefs.dark
    // Set by the window: false on the software renderer, which cannot run shaders.
    property bool shaders: true
    readonly property bool glass: shaders && app.prefs.glass
    readonly property bool motion: app.prefs.motion

    // The page's scroll position: panes read it to know where they are over the backdrop.
    property real scroll: 0
    property Item scene: null
    property var backdrop: null
    // Where sheets go: above the scene, or the glass would look at itself.
    property Item overlay: null
    property Item sheet: null

    readonly property color device: app.bodyColor
    // Grey, black and white phones say nothing about hue: sea green then.
    readonly property bool coloured: device.hslSaturation > 0.10 && device.hslLightness > 0.06 && device.hslLightness < 0.95
    readonly property real hue: coloured ? device.hslHue : 0.49
    readonly property real chroma: coloured ? Math.min(0.55, Math.max(0.28, device.hslSaturation)) : 0.30

    readonly property color ground: dark ? Qt.hsla(hue, chroma * 0.8, 0.055, 1) : Qt.hsla(hue, chroma * 0.7, 0.955, 1)
    readonly property color sheet1: dark ? Qt.hsla((hue + 0.02) % 1, chroma * 0.9, 0.105, 1) : Qt.hsla((hue + 0.02) % 1, chroma, 0.88, 1)
    readonly property color sheet2: dark ? Qt.hsla(hue, chroma, 0.15, 1) : Qt.hsla(hue, chroma, 0.81, 1)
    readonly property color sheet3: dark ? Qt.hsla((hue + 0.97) % 1, chroma * 1.1, 0.20, 1) : Qt.hsla((hue + 0.97) % 1, chroma, 0.74, 1)

    // Stronger, and further apart: for the backdrops where colour is seen in soft light. Yellow and green
    // look much brighter than blue at the same lightness, so these are chosen by how bright they look.
    readonly property real depth: Math.max(0.42, chroma)
    readonly property color light1: tone(hue, depth, dark ? 0.036 : 0.63)
    readonly property color light2: tone((hue + 0.09) % 1, depth, dark ? 0.040 : 0.66)
    readonly property color light3: tone((hue + 0.90) % 1, depth, dark ? 0.036 : 0.62)

    // How bright a colour looks, from 0 to 1.
    function luminance(color) {
        const linear = v => v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)
        return 0.2126 * linear(color.r) + 0.7152 * linear(color.g) + 0.0722 * linear(color.b)
    }
    function tone(hue, saturation, bright) {
        let low = 0, high = 1
        for (let i = 0; i < 12; ++i) {
            const middle = (low + high) / 2
            if (luminance(Qt.hsla(hue, saturation, middle, 1)) < bright) low = middle
            else high = middle
        }
        return Qt.hsla(hue, saturation, low, 1)
    }

    readonly property color ink: dark ? "#f3f6f6" : "#10181a"
    readonly property color ink2: dark ? "#b7c0c1" : "#414c4f"
    readonly property color ink3: dark ? "#8f9a9c" : "#5d696c"
    readonly property color hairline: dark ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(0, 0, 0, 0.09)
    readonly property color hover: dark ? Qt.rgba(1, 1, 1, 0.07) : Qt.rgba(0, 0, 0, 0.05)
    readonly property color chosen: dark ? Qt.rgba(1, 1, 1, 0.13) : Qt.rgba(1, 1, 1, 0.88)
    readonly property color chosenEdge: dark ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(0, 0, 0, 0.07)
    readonly property color well: dark ? Qt.rgba(0, 0, 0, 0.24) : Qt.rgba(1, 1, 1, 0.5)

    readonly property color accent: dark ? Qt.hsla(hue, 0.55, 0.72, 1) : Qt.hsla(hue, 0.62, 0.27, 1)
    readonly property color accentInk: dark ? "#0b1112" : "#ffffff"

    // Laid over the refracted backdrop.
    readonly property color paneTint: dark ? Qt.rgba(0.17, 0.20, 0.21, 0.42) : Qt.rgba(1, 1, 1, 0.48)
    readonly property color barTint: dark ? Qt.rgba(0.17, 0.20, 0.21, 0.50) : Qt.rgba(1, 1, 1, 0.40)
    readonly property color sheetTint: dark ? Qt.rgba(0.11, 0.135, 0.14, 0.80) : Qt.rgba(0.985, 0.99, 0.99, 0.84)
    // Without shaders.
    readonly property color paneFlat: dark ? Qt.hsla(hue, chroma * 0.35, 0.13, 1) : Qt.hsla(hue, chroma * 0.4, 0.985, 1)
    readonly property color barFlat: dark ? Qt.hsla(hue, chroma * 0.35, 0.16, 1) : Qt.hsla(hue, chroma * 0.4, 0.995, 1)

    readonly property color good: dark ? "#2fc54a" : "#0a8a1d"
    readonly property color warning: dark ? "#fbb315" : "#b97800"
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
