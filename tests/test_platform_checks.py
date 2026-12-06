from airtouch.platform_checks import check_environment


def test_x11_session_is_fine():
    assert check_environment("linux", {"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}) == []


def test_wayland_session_warns():
    warnings = check_environment("linux", {"XDG_SESSION_TYPE": "wayland", "DISPLAY": ":0"})
    assert len(warnings) == 1 and "Wayland" in warnings[0]


def test_wayland_without_session_type_warns():
    assert check_environment("linux", {"WAYLAND_DISPLAY": "wayland-0"})


def test_no_display_warns():
    assert "DISPLAY" in check_environment("linux", {})[0]


def test_mac_without_accessibility_warns():
    warnings = check_environment("mac", {}, accessibility_check=lambda: False)
    assert "Accessibility" in warnings[0]


def test_mac_with_accessibility_or_unknown_is_quiet():
    assert check_environment("mac", {}, accessibility_check=lambda: True) == []
    assert check_environment("mac", {}, accessibility_check=lambda: None) == []


def test_windows_has_no_checks():
    assert check_environment("windows", {}) == []
