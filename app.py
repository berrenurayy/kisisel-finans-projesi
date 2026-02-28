import logging

from db import init_db
from ui import render_app


logging.basicConfig(
    filename="app.log",
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def main():
    init_db()
    render_app()


if __name__ == "__main__":
    main()
