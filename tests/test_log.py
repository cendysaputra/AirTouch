import logging

import pytest

from airtouch.log import get_logger, setup_logging


@pytest.fixture(autouse=True)
def restore_logger():
    yield
    logger = get_logger()
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()


def test_child_logger_names():
    assert get_logger().name == "airtouch"
    assert get_logger("camera").name == "airtouch.camera"


def test_level_and_single_console_handler():
    setup_logging("debug")
    logger = setup_logging("warning")
    assert logger.level == logging.WARNING
    assert len(logger.handlers) == 1


def test_log_file_gets_timestamps(tmp_path):
    path = tmp_path / "logs" / "airtouch.log"
    setup_logging("info", path)
    get_logger("test").info("hello")
    for handler in get_logger().handlers:
        handler.flush()
    text = path.read_text(encoding="utf-8")
    assert "INFO" in text and "airtouch.test: hello" in text


def test_invalid_level():
    with pytest.raises(ValueError):
        setup_logging("loud")
