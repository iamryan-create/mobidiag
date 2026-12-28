package io.github.iamryan_create.mobidiag.probe

/** Commercial names of some chips. Where makers sell several under one code, all of them are named. */
internal object ChipNames {
    private val names = mapOf(
        "SDM660" to "Snapdragon 660",
        "SDM710" to "Snapdragon 710",
        "SDM845" to "Snapdragon 845",
        "SM8150" to "Snapdragon 855, 855+ or 860",
        "SM8250" to "Snapdragon 865, 865+ or 870",
        "SM8350" to "Snapdragon 888 or 888+",
        "SM8450" to "Snapdragon 8 Gen 1",
        "SM8475" to "Snapdragon 8+ Gen 1",
        "SM8550" to "Snapdragon 8 Gen 2",
        "SM8635" to "Snapdragon 8s Gen 3",
        "SM8650" to "Snapdragon 8 Gen 3",
        "SM8735" to "Snapdragon 8s Gen 4",
        "SM8750" to "Snapdragon 8 Elite",
        "SM8850" to "Snapdragon 8 Elite Gen 5",
        "SM7125" to "Snapdragon 720G",
        "SM7225" to "Snapdragon 750G",
        "SM7435" to "Snapdragon 7s Gen 2",
        "SM7450" to "Snapdragon 7 Gen 1",
        "SM7475" to "Snapdragon 7+ Gen 2",
        "SM7550" to "Snapdragon 7 Gen 3",
        "SM7635" to "Snapdragon 7s Gen 3",
        "SM7675" to "Snapdragon 7+ Gen 3",
        "SM6115" to "Snapdragon 662",
        "SM6125" to "Snapdragon 665",
        "SM6375" to "Snapdragon 695 or 6s Gen 3",
        "SM6450" to "Snapdragon 6 Gen 1",
        "SM4350" to "Snapdragon 480 or 480+",
        "SM4375" to "Snapdragon 4 Gen 1",
        "SM4450" to "Snapdragon 4 Gen 2",
        "MT6983" to "Dimensity 9000 or 9000+",
        "MT6985" to "Dimensity 9200 or 9200+",
        "MT6989" to "Dimensity 9300, 9300+ or 9400e",
        "MT6991" to "Dimensity 9400 or 9400+",
        "S5E8825" to "Exynos 1280",
        "S5E8835" to "Exynos 1380",
        "S5E8845" to "Exynos 1480",
        "S5E9925" to "Exynos 2200",
        "S5E9945" to "Exynos 2400 or 2400e",
        "S5E9955" to "Exynos 2500",
        "GS101" to "Google Tensor",
        "GS201" to "Google Tensor G2",
        "ZUMA" to "Google Tensor G3",
    )

    /** Codes come with endings for the variant, such as SM8550-AB or MT6983Z/CZA. */
    fun of(code: String): String? {
        val plain = code.uppercase()
        return names[plain] ?: Regex("^(SM\\d{4}|SDM\\d{3}|MT\\d{4}|S5E\\d{4})").find(plain)?.let { names[it.value] }
            ?: code.takeIf { it.startsWith("Tensor") }?.let { "Google $it" }
    }
}
