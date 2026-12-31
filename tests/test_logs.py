import logging


def test_records_of_libraries_are_passed_on(logs):
    library = logging.getLogger("some.library")
    try:
        raise ValueError("HIDDEN")
    except ValueError:
        library.error("Failed with {braces} %s", "here", exc_info=True)
    library.warning("Careful")
    library.info("Ignored")
    first, second = logs()
    assert (first["level"], first["message"], first["logger"]) == (
        "ERROR", "Failed with {braces} here", "some.library"
    )
    assert "HIDDEN" not in str(first) and "Traceback" not in str(first)
    assert (second["level"], second["message"]) == ("WARNING", "Careful")
