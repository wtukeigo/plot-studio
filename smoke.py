"""Drive the real window with every dialog replaced."""
import json
import os
import tempfile
from tkinter import ttk
from pathlib import Path

import desk
import engine as e
import studio

os.environ["PATH"] += ":/opt/homebrew/bin:/usr/local/bin"
answers = []
desk.ask = lambda parent,text,*names: answers.pop(0)


def settle():
    app.update()
    if app.timer:
        app.apply()
    app.update()


def clipped():
    """Buttons too narrow for their text in the current language."""
    app.update()
    found = []
    def look(w):
        if isinstance(w,ttk.Button) and w.winfo_ismapped():
            probe = ttk.Button(app,text=w["text"],width=0)
            if w.winfo_width()<probe.winfo_reqwidth():
                found.append((w["text"],w.winfo_width(),probe.winfo_reqwidth()))
            probe.destroy()
        for child in w.winfo_children():
            look(child)
    look(app)
    return found


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    settings = desk.Settings("HEP Plot Studio",tmp/"settings.json")
    app = studio.Studio(settings)
    app.update()
    save = lambda name:setattr(studio.filedialog,"asksaveasfilename",lambda **kw:str(tmp/name))
    for i,key in enumerate(e.STYLES.values()):
        app.styles.current(i)
        app.set_style()
        assert app.p["preset"]==key,app.status["text"]
    while app.past:
        app.undo()
    assert app.p==e.sample() and not app.dirty()
    # A change appears without a button; a bad value changes nothing and is reported.
    app.vars["xlabel"].set("試験 $E$")
    settle()
    assert app.p["xlabel"]=="試験 $E$" and app.dirty()
    good = json.dumps(app.p)
    app.vars["xmin"].set("abc")
    settle()
    assert json.dumps(app.p)==good and str(app.status["foreground"])==studio.RED
    app.remove()
    assert len(app.p["series"])==2
    app.show()
    app.vars["ylog"].set(True)
    settle()
    assert app.p["ylog"]
    app.undo()
    assert json.dumps(app.p)==good
    app.redo()
    assert app.p["ylog"]
    app.undo()
    for name,run in [("plot.json",app.save_project),("plot.pdf",app.save_figure),("plot.py",app.save_script)]:
        save(name)
        run()
        assert (tmp/name).stat().st_size,app.status["text"]
    assert not app.dirty() and app.doc.path==tmp/"plot.json"
    # Unsaved changes: cancel keeps them, "do not save" lets them go, Undo brings them back.
    app.vars["xlabel"].set("changed")
    settle()
    answers[:] = [2]
    app.open_sample()
    assert app.p["xlabel"]=="changed"
    answers[:] = [1]
    app.open_sample()
    assert app.p==e.sample()
    app.undo()
    assert app.p["xlabel"]=="changed"
    app.doc.clean = json.dumps(app.p)
    app.opened([tmp/"plot.json"])
    assert app.p["xlabel"]=="試験 $E$",app.status["text"]
    # Undo leaves the opened file, so saving afterwards cannot overwrite it.
    on_disk = (tmp/"plot.json").read_bytes()
    app.replace(dict(e.sample(),xlabel="new figure"))
    app.opened([tmp/"plot.json"])
    app.undo()
    assert app.p["xlabel"]=="new figure" and app.doc.path is None
    save("other.json")
    app.save_project()
    assert (tmp/"plot.json").read_bytes()==on_disk and app.doc.path==tmp/"other.json"
    app.redo()
    assert app.p["xlabel"]=="試験 $E$" and app.doc.path==tmp/"plot.json" and not app.dirty()
    # A refused check box goes back and does not block later changes.
    negative = json.loads(json.dumps(app.p))
    for s in negative["series"]:
        s["edges"] = [v-5 for v in s["edges"]]
    app.replace(negative)
    app.vars["xlog"].set(True)
    app.after(50,lambda:app.vars["xlog"].get() or setattr(app,"went_back",True))
    app.after(80,app.quit)
    app.mainloop()
    assert app.went_back and str(app.status["foreground"])==studio.RED
    # Colours known to Matplotlib but not to Tk, and a font of another computer.
    app.vars["color"].set("tab:blue")
    settle()
    assert app.p["series"][0]["color"]=="tab:blue" and str(app.swatch["background"])=="#1f77b4"
    app.replace(dict(app.p,font="A font of another computer"))
    app.vars["xlabel"].set("font")
    settle()
    assert app.p["xlabel"]=="font" and app.p["font"].startswith("A font"),app.status["text"]
    # Typing and leaving at once still asks.
    app.vars["xlabel"].set("typed just now")
    answers[:] = [2]
    app.open_sample()
    assert app.p["xlabel"]=="typed just now" and not answers
    app.doc.clean = json.dumps(app.p)
    app.opened([tmp/"plot.json"])
    # Add a histogram without a unit, then a ratio, order and removal.
    hist = dict(schema="hep-hist/v1",x=dict(label="E",unit="",edges=list(range(1,11))),selection="",
                series=[dict(name="third",sumw=[1]*9,sumw2=[1]*9,underflow=[0,0],overflow=[0,0])])
    sent = tmp/"root-studio-x"/"hist.json"   # as handed over by ROOT Studio
    sent.parent.mkdir()
    sent.write_text(json.dumps(hist))
    answers[:] = [0,0]
    app.opened([str(sent)])
    assert not any("root-studio-" in r for r in settings.recent()) and settings["folder"]==str(tmp.resolve())
    assert len(app.p["series"])==3 and app.p["series"][2]["unit"]=="MeV",app.status["text"]
    assert app.p["series"][2]["color"]!=app.p["series"][1]["color"]
    app.move(-1)
    assert app.p["series"][1]["name"]=="third" and app.p["den"]==2
    app.remove()
    assert app.p["den"]==1 and app.p["show"]
    # The input file is protected.
    before = sent.read_text()
    app.doc.path = None
    save("root-studio-x/hist.json")
    app.save_project()
    assert sent.read_text()==before
    for _ in range(2):
        app.switch_language()
        assert not clipped() and app.entries["color"].winfo_width()>=72,(clipped(),app.entries["color"].winfo_width())
    for i in range(5):
        app.book.select(i)
        app.update()
    desk.missing.discard("")
    assert not desk.missing,desk.missing
    answers[:] = [1]
    app.quit_app()
print("GUI OK")
