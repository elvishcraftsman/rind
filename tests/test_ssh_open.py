import asyncio, os, sys, tempfile
from pathlib import Path
home = Path(tempfile.mkdtemp())
for k, v in {"HOME": home, "XDG_DATA_HOME": home/"data", "XDG_STATE_HOME": home/"state", "XDG_CONFIG_HOME": home/"cfg",
             "XDG_CACHE_HOME": home/"cache", "XDG_DATA_DIRS": str(home/"share2")}.items():
    os.environ[k] = str(v)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from rind import launcher as L, openwith as O
from rind.app import RindApp
from rind.screens import OpenWithScreen
w = home/"w"; w.mkdir()
(w/"notes.txt").write_text("hello\n"); (w/"pic.png").write_bytes(b"\x89PNG\0\0data")
assert O.is_text(w/"notes.txt") and not O.is_text(w/"pic.png")
assert L.needs_terminal(["fresh", "x"]) and L.needs_terminal(["/usr/bin/nvim"]) and not L.needs_terminal(["gedit"])
assert L.needs_terminal(["emacs", "-nw"]) and not L.needs_terminal(["emacs"])
b = home/"bin"; b.mkdir(); (b/"fresh").write_text("#!/bin/sh\n"); os.chmod(b/"fresh", 0o755); os.environ["PATH"] = f"{b}:{os.environ['PATH']}"
os.environ["EDITOR"] = "fresh"
async def main():
    app = RindApp(w); ran, started = [], []
    app._run_in_terminal = lambda cmd: ran.append(cmd)
    app._start = lambda c, what: started.append(c)
    async with app.run_test(size=(140, 40)) as pilot:
        await pilot.pause()
        # no display (SSH): text -> terminal editor, binary -> warning, never xdg-open
        os.environ.pop("DISPLAY", None); os.environ.pop("WAYLAND_DISPLAY", None)
        app.open_file(w/"notes.txt"); assert ran[-1][-1] == str(w/"notes.txt") and ran[-1][0] == "fresh", ran
        n = len(ran); app.open_file(w/"pic.png"); await pilot.pause()
        assert len(ran) == n and not started and any("No graphical display" in x.message for x in app._notifications)
        # remembered GUI app is skipped over SSH
        O.remember("txt", {"cmd": "gedit"}); ran.clear()
        app.open_file(w/"notes.txt"); assert ran[-1][0] == "fresh", ran
        # with a display: typed 'fresh {}' runs in the terminal, a GUI app is started detached
        os.environ["DISPLAY"] = ":0"; ran.clear()
        app._launch(*O.resolve({"cmd": "fresh {}"}, w/"notes.txt"), "notes.txt"); assert ran == [["fresh", str(w/"notes.txt")]]
        app.open_file(w/"notes.txt"); assert started and started[-1][0][0] == "gedit", started
        # Open with dialog: typing fresh ticks the terminal box and the spec keeps it
        res = []
        app.push_screen(OpenWithScreen(w/"notes.txt", []), res.append); await pilot.pause()
        app.screen.query_one("#owcmd").focus()
        for ch in "fresh {}": await pilot.press("space" if ch == " " else ("left_curly_bracket" if ch == "{" else ("right_curly_bracket" if ch == "}" else ch)))
        await pilot.press("enter"); await pilot.pause()
        assert res == [("cmd", {"cmd": "fresh {}", "terminal": True}, False)], res
    print("all ok")
asyncio.run(main())
