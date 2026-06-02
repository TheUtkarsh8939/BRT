def main():
    if __package__ in (None, ""):
        import os
        import sys

        sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from dr_alchemist.app import run
    else:
        from .app import run

    run()


if __name__ == "__main__":
    main()
