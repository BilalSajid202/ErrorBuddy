"""Demonstrate a host-owned commit boundary without opening a database."""

import json
import logging

import errorbuddy


def commit_order(connection, logger):
    try:
        connection.commit()
    except TimeoutError as error:
        try:
            event = errorbuddy.diagnose(error, db_category="timeout", operation="commit")
            logger.error("%s", json.dumps(event, separators=(",", ":")),
                         exc_info=False, stack_info=False)
        except Exception:
            # Preserve the original failure even if the logging destination fails.
            pass
        raise


if __name__ == "__main__":
    class DemoConnection:
        def commit(self):
            raise TimeoutError()

    try:
        commit_order(DemoConnection(), logging.getLogger(__name__))
    except TimeoutError:
        # In a real service, reconcile the outcome at this boundary.
        pass
