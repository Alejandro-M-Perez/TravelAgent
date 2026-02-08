import os
import unittest


class GuiSmokeTests(unittest.TestCase):
    def test_gui_imports(self):
        import flight_finder_gui  # noqa: F401

    def test_tkcalendar_dependency(self):
        if os.environ.get("REQUIRE_GUI_DEPS") != "1":
            self.skipTest("Set REQUIRE_GUI_DEPS=1 to enforce GUI dependency checks")
        try:
            import tkcalendar  # noqa: F401
        except Exception as exc:
            self.fail(f"tkcalendar not available: {exc}")

    def test_gui_builds_if_display(self):
        import tkinter
        import flight_finder_gui

        has_display = bool(os.environ.get("DISPLAY")) or os.name == "nt"
        if not has_display:
            self.skipTest("No display available")
        try:
            root = flight_finder_gui.build_app()
            root.update_idletasks()
            root.destroy()
        except tkinter.TclError as exc:
            if os.environ.get("REQUIRE_GUI_DISPLAY") == "1":
                self.fail(f"GUI failed to initialize: {exc}")
            self.skipTest(f"Display not usable: {exc}")


if __name__ == "__main__":
    unittest.main()
