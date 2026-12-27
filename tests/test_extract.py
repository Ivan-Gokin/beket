from cti.extract import defang, extract

IGNORE = frozenset({"microsoft.com", "github.com", "8.8.8.8"})


def by_status(text, **kw):
    out = {"ioc": set(), "review": set(), "mention": set()}
    for row in extract(text, IGNORE, **kw)["iocs"]:
        out[row["status"]].add(row["value"])
    return out


def test_lookalike_domain_is_kept():
    assert "login-microsoft.com.evil.ru" in by_status("login-microsoft.com.evil[.]ru")["ioc"]


def test_url_keeps_its_case():
    url = "https://evil-update.com/AbC/X9?t=QwE"
    assert url in by_status("hxxps://evil-update[.]com/AbC/X9?t=QwE")["ioc"]


def test_malware_on_a_trusted_host_goes_to_review():
    assert "https://github.com/bad/Payload.exe" in by_status("hxxps://github[.]com/bad/Payload.exe")["review"]


def test_cloud_and_vps_addresses_go_to_review():
    got = by_status("104.16.1[.]1 52.95.110[.]1 45.77.12[.]9")
    assert {"104.16.1.1", "52.95.110.1", "45.77.12.9"} <= got["review"]


def test_noise_is_dropped():
    got = by_status("8.8.8[.]8 10.0.0[.]5 docs.microsoft[.]com d41d8cd98f00b204e9800998ecf8427e")
    assert not got["ioc"] | got["review"] | got["mention"]


def test_file_names_and_plain_links_are_only_mentions():
    got = by_status("Run main.py, see README.md and https://vendor.com/report, build 5.6.7.8")
    assert not got["ioc"] | got["review"]
    assert {"main.py", "readme.md", "https://vendor.com/report"} <= got["mention"]


def test_defanged_once_is_enough():
    text = "evil-c2-panel.com was first seen as evil-c2-panel[.]com"
    assert "evil-c2-panel.com" in by_status(text)["ioc"]


def test_own_site_is_skipped():
    got = by_status("more at blog.vendor.com and hxxps://blog.vendor[.]com/x", own_hosts=["vendor.com"])
    assert not got["ioc"] and not got["mention"]


def test_ids():
    got = extract("CVE-2026-12569, T1204.004 and T1190 by UAC-0277")
    assert got["cves"] == ["CVE-2026-12569"] and got["uacs"] == ["UAC-0277"]
    assert {"T1190", "T1204.004"} <= set(got["ttps"])


def test_defang():
    assert defang("https://a.evil.com/x.php?y=1.2") == "hxxps://a[.]evil[.]com/x.php?y=1.2"
    assert defang("1.2.3.4") == "1[.]2[.]3[.]4"
