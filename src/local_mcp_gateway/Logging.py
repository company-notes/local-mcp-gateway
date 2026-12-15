# SPDX-License-Identifier: Apache-2.0
import logging
from logging.handlers import RotatingFileHandler


class Logging:
    @classmethod
    def configure(cls, logPath=None):
        handlers = [logging.StreamHandler()]
        if logPath is not None:
            handlers.append(RotatingFileHandler(logPath, maxBytes=2_000_000, backupCount=3, encoding='utf-8'))

        logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s',
                            handlers=handlers)

    @classmethod
    def getLogger(cls, name):
        return logging.getLogger(name)
