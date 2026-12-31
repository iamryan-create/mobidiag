package io.github.iamryan_create.mobidiag

/**
 * Where the keys of a keyboard are and what is printed on them. The numbers are Linux's, which Android passes on as scan
 * codes. The same drawing as in the desktop app's keymap.py: a test there compares the texts.
 */
object Keymap {
    const val ESC = 1
    const val BACKSPACE = 14
    const val TAB = 15
    const val ENTER = 28
    const val LEFT_CTRL = 29
    const val LEFT_SHIFT = 42
    const val BACKSLASH = 43
    const val RIGHT_SHIFT = 54
    const val LEFT_ALT = 56
    const val SPACE = 57
    const val CAPS_LOCK = 58
    const val BESIDE_SHIFT = 86
    const val RIGHT_CTRL = 97
    const val PRINT = 99
    const val RIGHT_ALT = 100
    const val UP = 103
    const val LEFT = 105
    const val RIGHT = 106
    const val DOWN = 108
    const val DELETE = 111
    const val LEFT_META = 125
    const val RIGHT_META = 126
    const val MENU = 127

    /** It never says that it was pressed: the keyboard keeps it for itself. */
    const val FN = 0

    private val function = (59..68) + listOf(87, 88)
    private val numbers = listOf(41) + (2..13)
    private val upper = (16..27).toList()
    private val middle = (30..40).toList()
    private val lower = (44..53).toList()

    /** The keys that write, in the order of the texts below. */
    val typing = numbers + upper + middle + BACKSLASH + BESIDE_SHIFT + lower

    /** What each of them writes, alone and with Shift. [iso]: Enter is high, and there is a key more beside the left Shift. */
    enum class Language(val title: String, val plain: String, val shifted: String, val iso: Boolean = true) {
        Us("English (US)", "`1234567890-=" + "qwertyuiop[]" + "asdfghjkl;'" + "\\" + "\\" + "zxcvbnm,./", "~!@#\$%^&*()_+" + "QWERTYUIOP{}" + "ASDFGHJKL:\"" + "|" + "|" + "ZXCVBNM<>?", iso = false),
        Uk("English (UK)", "`1234567890-=" + "qwertyuiop[]" + "asdfghjkl;'" + "#" + "\\" + "zxcvbnm,./", "¬!\"£\$%^&*()_+" + "QWERTYUIOP{}" + "ASDFGHJKL:@" + "~" + "|" + "ZXCVBNM<>?"),
        It("Italian", "\\1234567890'ì" + "qwertyuiopè+" + "asdfghjklòà" + "ù" + "<" + "zxcvbnm,.-", "|!\"£\$%&/()=?^" + "QWERTYUIOPé*" + "ASDFGHJKLç°" + "§" + ">" + "ZXCVBNM;:_"),
        De("German", "^1234567890ß´" + "qwertzuiopü+" + "asdfghjklöä" + "#" + "<" + "yxcvbnm,.-", "°!\"§\$%&/()=?`" + "QWERTZUIOPÜ*" + "ASDFGHJKLÖÄ" + "'" + ">" + "YXCVBNM;:_"),
        Fr("French", "²&é\"'(-è_çà)=" + "azertyuiop^\$" + "qsdfghjklmù" + "*" + "<" + "wxcvbn,;:!", " 1234567890°+" + "AZERTYUIOP¨£" + "QSDFGHJKLM%" + "µ" + ">" + "WXCVBN?./§"),
        Es("Spanish", "º1234567890'¡" + "qwertyuiop`+" + "asdfghjklñ´" + "ç" + "<" + "zxcvbnm,.-", "ª!\"·\$%&/()=?¿" + "QWERTYUIOP^*" + "ASDFGHJKLÑ¨" + "Ç" + ">" + "ZXCVBNM;:_"),
        ;

        companion object {
            fun of(language: String, country: String): Language = when (language) {
                "en" -> if (country == "GB" || country == "IE") Uk else Us
                "it" -> It
                "de" -> De
                "fr" -> Fr
                "es" -> Es
                else -> Us
            }
        }
    }

    enum class Size(val title: String) { Full("Full size"), Tenkeyless("No number pad"), Compact("Compact") }

    /** A key on the drawing. Places and sizes are in widths of a letter key; the high Enter is [notch] wider at the top. */
    data class Key(val code: Int, val x: Float, val y: Float, val width: Float, val height: Float, val text: String, val above: String, val notch: Float = 0f)

    /** Where the keys to the right of the letters begin. */
    const val SIDE = 15.35f

    /** The system often takes these before any app sees them. */
    val reserved = setOf(LEFT_META, RIGHT_META, PRINT)

    private val short = mapOf(
        ESC to "Esc", BACKSPACE to "Back", TAB to "Tab", ENTER to "Enter", LEFT_CTRL to "Ctrl", RIGHT_CTRL to "Ctrl", LEFT_SHIFT to "Shift",
        RIGHT_SHIFT to "Shift", LEFT_ALT to "Alt", CAPS_LOCK to "Caps", LEFT_META to "Win", RIGHT_META to "Win", MENU to "Menu", PRINT to "PrtSc",
        70 to "ScrLk", 119 to "Pause", 110 to "Ins", 102 to "Home", 104 to "PgUp", DELETE to "Del", 107 to "End", 109 to "PgDn", FN to "Fn",
        69 to "Num", 98 to "/", 55 to "*", 74 to "-", 78 to "+", 83 to ".", 96 to "Enter",
        71 to "7", 72 to "8", 73 to "9", 75 to "4", 76 to "5", 77 to "6", 79 to "1", 80 to "2", 81 to "3", 82 to "0",
    )
    private val keypad = setOf(71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 98, 55)
    private val long = mapOf(
        BACKSPACE to "Backspace", LEFT_CTRL to "Left Ctrl", RIGHT_CTRL to "Right Ctrl", LEFT_SHIFT to "Left Shift", RIGHT_SHIFT to "Right Shift",
        LEFT_ALT to "Left Alt", RIGHT_ALT to "Right Alt", CAPS_LOCK to "Caps Lock", LEFT_META to "Left Windows key", RIGHT_META to "Right Windows key",
        PRINT to "Print Screen", 70 to "Scroll Lock", 110 to "Insert", 104 to "Page Up", DELETE to "Delete", 109 to "Page Down", 69 to "Num Lock",
        96 to "Keypad Enter", UP to "Up", LEFT to "Left", DOWN to "Down", RIGHT to "Right", SPACE to "Space",
        89 to "Ro", 92 to "Henkan", 93 to "Katakana Hiragana", 94 to "Muhenkan", 113 to "Mute", 114 to "Volume down", 115 to "Volume up", 116 to "Power",
        117 to "Keypad =", 121 to "Keypad ,", 122 to "Hangul", 123 to "Hanja", 124 to "Yen", 140 to "Calculator", 142 to "Sleep", 143 to "Wake",
        150 to "Browser", 152 to "Lock screen", 155 to "Mail", 156 to "Bookmarks", 158 to "Back", 159 to "Forward", 161 to "Eject", 163 to "Next track",
        164 to "Play or pause", 165 to "Previous track", 166 to "Stop", 171 to "Media player", 172 to "Home page", 173 to "Reload", 217 to "Search",
        224 to "Darker display", 225 to "Brighter display", 228 to "Key lights", 229 to "Darker keys", 230 to "Brighter keys",
    )

    private fun printed(code: Int, language: Language): Pair<String, String> {
        if (code in function) return "F${function.indexOf(code) + 1}" to ""
        if (code == RIGHT_ALT) return (if (language.iso) "AltGr" else "Alt") to ""
        val place = typing.indexOf(code)
        if (place < 0) return short[code].orEmpty() to ""
        val plain = language.plain[place]
        val shifted = language.shifted[place]
        return if (plain.isLetter() && plain.uppercase() == shifted.toString()) shifted.toString() to "" else plain.toString() to shifted.toString().trim()
    }

    /** What to call a key in a sentence. */
    fun name(code: Int, language: Language): String = when {
        code in keypad -> "Keypad ${short[code]}"
        code in long -> long.getValue(code)
        code in 183..194 -> "F${code - 170}"
        else -> printed(code, language).first.ifEmpty { "Key $code" }
    }

    fun plan(language: Language, size: Size): List<Key> {
        val keys = mutableListOf<Key>()
        fun put(code: Int, x: Float, y: Float, width: Float = 1f, height: Float = 1f, notch: Float = 0f): Float {
            val (text, above) = printed(code, language)
            keys += Key(code, x, y, width, height, text, above, notch)
            return x + width
        }
        fun row(codes: List<Int>, x: Float, y: Float): Float = codes.fold(x) { at, code -> put(code, at, y) }

        val compact = size == Size.Compact
        val top = if (compact) 1.1f else 1.35f
        if (compact) {
            (listOf(ESC) + function + DELETE).fold(0f) { at, code -> put(code, at, 0f, 15f / 14f) }
        } else {
            put(ESC, 0f, 0f)
            listOf(2f, 6.5f, 11f).forEachIndexed { group, start -> row(function.subList(group * 4, group * 4 + 4), start, 0f) }
        }
        put(BACKSPACE, row(numbers, 0f, top), top, 2f)
        val afterUpper = row(upper, put(TAB, 0f, top + 1, 1.5f), top + 1)
        val afterMiddle = row(middle, put(CAPS_LOCK, 0f, top + 2, 1.75f), top + 2)
        val beforeLower = if (language.iso) {
            put(ENTER, afterUpper + 0.25f, top + 1, 1.25f, 2f, notch = 0.25f)
            put(BACKSLASH, afterMiddle, top + 2)
            put(BESIDE_SHIFT, put(LEFT_SHIFT, 0f, top + 3, 1.25f), top + 3)
        } else {
            put(BACKSLASH, afterUpper, top + 1, 1.5f)
            put(ENTER, afterMiddle, top + 2, 2.25f)
            put(LEFT_SHIFT, 0f, top + 3, 2.25f)
        }
        put(RIGHT_SHIFT, row(lower, beforeLower, top + 3), top + 3, 2.75f)

        val bottom = top + 4
        if (compact) {
            listOf(LEFT_CTRL to 1.25f, FN to 1f, LEFT_META to 1f, LEFT_ALT to 1.25f, SPACE to 5.25f, RIGHT_ALT to 1.25f, RIGHT_CTRL to 1f)
                .fold(0f) { at, (code, width) -> put(code, at, bottom, width) }
            put(LEFT, 12f, bottom + 0.5f, 1f, 0.5f)
            put(UP, 13f, bottom, 1f, 0.5f)
            put(DOWN, 13f, bottom + 0.5f, 1f, 0.5f)
            put(RIGHT, 14f, bottom + 0.5f, 1f, 0.5f)
            return keys
        }
        listOf(LEFT_CTRL, LEFT_META, LEFT_ALT, SPACE, RIGHT_ALT, RIGHT_META, MENU, RIGHT_CTRL)
            .fold(0f) { at, code -> put(code, at, bottom, if (code == SPACE) 6.25f else 1.25f) }
        row(listOf(PRINT, 70, 119), SIDE, 0f)
        row(listOf(110, 102, 104), SIDE, top)
        row(listOf(DELETE, 107, 109), SIDE, top + 1)
        put(UP, SIDE + 1, top + 3)
        row(listOf(LEFT, DOWN, RIGHT), SIDE, bottom)
        if (size == Size.Full) {
            val pad = 18.7f
            row(listOf(69, 98, 55, 74), pad, top)
            put(78, row(listOf(71, 72, 73), pad, top + 1), top + 1, 1f, 2f)
            row(listOf(75, 76, 77), pad, top + 2)
            put(96, row(listOf(79, 80, 81), pad, top + 3), top + 3, 1f, 2f)
            put(83, put(82, pad, bottom, 2f), bottom)
        }
        return keys
    }
}
