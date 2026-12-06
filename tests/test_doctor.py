from airtouch import doctor
from airtouch.config import Config


def test_report_lists_every_check_and_passes_when_all_ok():
    text, code = doctor.report([doctor.Check("Camera 0", doctor.OK, "640x480")])
    assert "[ok]   Camera 0: 640x480" in text
    assert "All set" in text
    assert code == 0


def test_report_fails_when_anything_fails_but_not_on_warnings():
    results = [
        doctor.Check("Desktop", doctor.WARN, "Wayland"),
        doctor.Check("Camera 0", doctor.FAIL, "Cannot open camera 0"),
    ]
    text, code = doctor.report(results)
    assert "[FAIL] Camera 0" in text
    assert "1 problem(s) found" in text
    assert code == 1
    assert doctor.report(results[:1])[1] == 0


def test_missing_package_is_a_failure_with_the_fix():
    def importer(name):
        if name == "mediapipe":
            raise ModuleNotFoundError("No module named 'mediapipe'", name="mediapipe")

    results = list(doctor.check_packages(Config(), importer=importer, installed=lambda dist: "1.0"))
    by_name = {r.name: r for r in results}
    assert by_name["mediapipe"].status == doctor.FAIL
    assert "pip install -r requirements.txt" in by_name["mediapipe"].detail
    assert by_name["numpy"].status == doctor.OK


def test_both_opencv_packages_installed_is_flagged():
    versions = {"opencv-python": "4.10", "opencv-contrib-python": "4.10"}
    results = list(doctor.check_packages(Config(), importer=lambda name: None, installed=versions.get))
    assert any(r.name == "OpenCV" and r.status == doctor.WARN for r in results)


def test_a_crashing_check_does_not_hide_the_others():
    def broken(cfg):
        raise RuntimeError("boom")

    def fine(cfg):
        yield doctor.Check("fine", doctor.OK, "")

    results = doctor.run_checks(Config(), [broken, fine])
    assert [r.status for r in results] == [doctor.FAIL, doctor.OK]
    assert "boom" in results[0].detail


def test_python_check():
    (result,) = doctor.check_python(Config())
    assert result.status == doctor.OK


def test_check_flag_runs_the_checks(monkeypatch, capsys):
    from airtouch import app

    seen = []

    def fake_run_checks(cfg):
        seen.append(cfg.camera_index)
        return [doctor.Check("Camera 2", doctor.OK, "640x480")]

    monkeypatch.setattr(doctor, "run_checks", fake_run_checks)
    assert app.main(["--check", "--camera", "2"]) == 0
    assert seen == [2]
    assert "[ok]   Camera 2" in capsys.readouterr().out
