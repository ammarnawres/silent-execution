import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from silent_execution.app import compose


def wait_until(condition, seconds=15.0):
    """Laisse tourner la boucle Qt jusqu'à ce que la condition soit vraie."""
    limit = time.monotonic() + seconds
    while not condition() and time.monotonic() < limit:
        QTest.qWait(5)
    return condition()


@pytest.fixture(scope="session")
def qt():
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    return app


@pytest.fixture
def app(qt):
    application = compose()
    application.dashboard.confirm = lambda *_: True
    yield application
    for window in (application.calculator, application.dashboard):
        window.close()
        window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
