"""Compatibility entry point for the original demo command."""

from pipeline.jobs import export, ingest


def run():
    ingest()
    export()


if __name__ == "__main__":
    run()
