from mobidiag import appledb

COMPAT = [
    {
        "name": "opensn0w",
        "info": {"type": "Tethered", "firmwares": ["6.0", "7.1"], "wiki": {"url": "https://theapplewiki.com/x"}},
    },
    {
        "name": "Lyncis",
        "priority": 2,
        "info": {
            "type": "Untethered",
            "firmwares": ["7.1", "7.1.2"],
            "guide": [{"url": "/using-lyncis/", "validGuide": True}],
        },
    },
    {"name": "Odd", "info": {"type": "Semi-Untethered", "website": {"url": "javascript:alert(1)"}}},
]


def test_jailbreaks_with_a_guide_come_first():
    found = appledb.parse_jailbreaks(COMPAT, "iPhone3,1")
    assert [j.name for j in found] == ["Lyncis", "Odd", "opensn0w"]
    assert found[0].guide == "https://ios.cfw.guide/using-lyncis/"
    assert found[0].versions == "7.1 – 7.1.2"
    assert found[1].kind == "Semi-untethered"
    assert found[1].website is None


def test_ipswme():
    data = {
        "firmwares": [
            {
                "version": "27.3.1",
                "buildid": "24C101",
                "url": "https://updates.cdn-apple.com/a.ipsw",
                "signed": True,
                "releasedate": "2026-12-21T18:00:00Z",
                "filesize": 11,
                "sha256sum": "ab",
            }
        ]
    }
    (firmware,) = appledb.parse_ipswme(data)
    assert (firmware.released, firmware.checksum, firmware.signed) == ("2026-12-21", ("sha256", "ab"), True)


def test_build_from_appledb():
    data = {
        "version": "27.3.1",
        "build": "24C101",
        "signed": ["iPhone13,3"],
        "sources": [
            {"type": "ota", "deviceMap": ["iPhone13,3"], "links": [{"url": "x"}]},
            {
                "type": "ipsw",
                "deviceMap": ["iPhone13,3"],
                "links": [{"url": "a", "active": True}, {"url": "b", "preferred": True, "active": True}],
                "hashes": {"sha2-256": "cd"},
                "size": 5,
            },
        ],
    }
    firmware = appledb.parse_appledb_build(data, "iPhone13,3")
    assert (firmware.url, firmware.signed, firmware.checksum) == ("b", True, ("sha256", "cd"))
    assert appledb.parse_appledb_build(data, "iPhone14,2") is None


def test_newest_builds_leave_betas_out():
    index = ["iOS;24C101", "iOS;24C5089a", "iOS;24C69", "iPadOS;24C101", "iOS;22A3354", "tvOS;24K1"]
    assert appledb._newest_builds(index, "iOS") == ["iOS;24C101", "iOS;24C69", "iOS;22A3354"]
