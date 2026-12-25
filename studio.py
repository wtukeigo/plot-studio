"""HEP Plot Studio: turn histograms and CSV files into figures for papers and slides."""
import copy
import csv
import json
import os
import subprocess
import sys
import tempfile
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import ttk, filedialog, colorchooser

from PIL import Image, ImageTk
import desk
import engine as e
from desk import tr, explain

RED = "#b3261e"
MODE_TEXT = {"steps":"Steps","points":"Points","line":"Connected"}
LINE_TEXT = {"-":"───  Solid","--":"– – –  Dashed",":":"· · ·  Dotted","-.":"– · –  Dash-dot"}
MARKERS = ["none","o","s","^","D","v","P","X","x","+"]
LEGEND_TEXT = {"best":"Automatic","upper right":"Upper right","upper left":"Upper left",
               "lower right":"Lower right","lower left":"Lower left","none":"No legend"}
FONT_NAMES = [x for x in ("STIXGeneral","Helvetica","Arial","DejaVu Sans") if x in e.FONTS]
SERIES = ("name","mode","color","line","marker")
# Page: key, label, kind. A dict is a menu; its values are translated.
PAGES = [("Series",[("name","Legend",str),("mode","Form",MODE_TEXT),("color","Color","color"),
                    ("line","Line",LINE_TEXT),("marker","Marker",{k:k for k in MARKERS})]),
         ("Axes",[("xlabel","X label",str),("xmin","X minimum",str),("xmax","X maximum",str),("xlog","X log scale",bool),
                  ("ylabel","Y label",str),("ymin","Y minimum",str),("ymax","Y maximum",str),("ylog","Y log scale",bool),
                  ("density","Divide by bin width",bool),("legend","Legend position",LEGEND_TEXT)]),
         ("Ratio",[("show","Show the ratio",bool),("num","Numerator","series"),("den","Denominator","series"),
                   ("rmin","Ratio minimum",str),("rmax","Ratio maximum",str),("independent","Independent samples",bool)]),
         ("Size",[("width","Width mm",str),("height","Height mm",str),("auto","Automatic margins",bool),
                  ("left","Left %",str),("right","Right %",str),("bottom","Bottom %",str),("top","Top %",str)]),
         ("Fonts",[("font","Font",{"auto":"From the style",**{k:k for k in FONT_NAMES}}),("fontsize","Text pt",str),("linewidth","Line pt",str)])]
FILES = "*.json *.csv"


@dataclass
class Document:
    """The project file behind a figure. Undo returns to the file together with its figure."""
    clean: str            # content on disk, or of a figure that needs no saving
    path: Path = None
    stem: str = "figure"  # suggested file name


class Studio(desk.App):
    def __init__(self,settings=None,paths=()):
        super().__init__("HEP Plot Studio",settings if settings is not None else desk.Settings("HEP Plot Studio"))
        self.place(1280,780,(1040,620))
        self.p = e.sample()
        self.idx,self.doc = 0,Document(json.dumps(self.p))
        self.past,self.future = [],[]
        self.inputs = set()
        self.timer = self.redraw = self.photo = None
        self.quiet = False
        self.vars,self.menus_of,self.entries = {},{},{}
        self.build_menu()

        top = ttk.Frame(self,padding=(10,8))
        top.pack(fill="x")
        self.button(top,"Open…",self.open_file).pack(side="left")
        recent = self.say(ttk.Menubutton(top),"Recent")
        recent.configure(menu=self.recent_menu(recent))
        recent.pack(side="left",padx=4)
        self.button(top,"Add series…",self.add_files).pack(side="left",padx=(0,16))
        self.savefig = self.button(top,"Save figure…",self.save_figure)
        self.savefig.pack(side="left")
        self.format = ttk.Combobox(top,values=["pdf","svg","png"],state="readonly",width=4)
        self.format.set(self.settings.get("format") if self.settings.get("format") in ("pdf","svg","png") else "pdf")
        self.format.bind("<<ComboboxSelected>>",lambda ev:self.settings.save(format=self.format.get()))
        self.format.pack(side="left",padx=4)
        if desk.MAC:
            self.button(top,"Copy image",self.copy_image).pack(side="left",padx=(0,12))
        self.saveproj = self.button(top,"Save project",self.save_project)
        self.saveproj.pack(side="left")
        self.savepy = self.button(top,"Export Python…",self.save_script)
        self.savepy.pack(side="left",padx=4)
        self.button(top,"日本語 / English",self.switch_language).pack(side="right")
        self.button(top,"Sample",self.open_sample).pack(side="right",padx=4)

        self.status = ttk.Label(self,wraplength=1200,padding=(10,6))
        self.status.pack(side="bottom",fill="x")
        self.build_left()
        self.build_right()
        self.canvas = tk.Canvas(self,bg="#dce3eb",highlightthickness=0)
        self.canvas.pack(fill="both",expand=True)
        self.canvas.bind("<Configure>",self.resized)
        self.update_idletasks()
        self.show()
        if paths:
            self.after_idle(self.opened,paths)

    # Layout
    def build_left(self):
        left = ttk.Frame(self,padding=10,width=230)
        left.pack(side="left",fill="y")
        left.pack_propagate(False)
        self.label(left,"Series").pack(anchor="w")
        self.items = tk.Listbox(left,height=8,exportselection=False)
        self.items.pack(fill="x",pady=6)
        self.items.bind("<<ListboxSelect>>",self.pick)
        self.items.bind("<BackSpace>",lambda ev:self.remove())
        row = ttk.Frame(left)
        row.pack(fill="x")
        for text,fn in [("↑",lambda:self.move(-1)),("↓",lambda:self.move(1))]:
            ttk.Button(row,text=text,width=2,command=fn).pack(side="left")
        self.button(row,"Remove",self.remove).pack(side="left",fill="x",expand=True)
        self.info = ttk.Label(left,wraplength=205,justify="left")
        self.info.pack(anchor="w",pady=14)

    def build_right(self):
        right = ttk.Frame(self,padding=10,width=424)
        right.pack(side="right",fill="y")
        right.pack_propagate(False)
        row = ttk.Frame(right)
        row.pack(fill="x",pady=(0,8))
        self.label(row,"Style").pack(side="left",padx=(0,8))
        self.styles = ttk.Combobox(row,state="readonly")
        self.styles.pack(side="left",fill="x",expand=True)
        self.styles.bind("<<ComboboxSelected>>",self.set_style)
        self.book = ttk.Notebook(right)
        self.book.pack(fill="both",expand=True)
        for title,rows in PAGES:
            tab = ttk.Frame(self.book,padding=8)
            self.book.add(tab,text=tr(title))
            for key,text,form in rows:
                self.field(tab,key,text,form)
            if title=="Ratio":
                self.label(tab,"The ratio uses the raw sums. Turn on “Independent samples” only when the two do not share events; the errors are then propagated.",
                           wraplength=270,justify="left").pack(anchor="w",pady=12)
            if title=="Size":
                self.label(tab,"Margins are used when “Automatic margins” is off.",wraplength=270,justify="left").pack(anchor="w",pady=12)

    def field(self,tab,key,text,form):
        row = ttk.Frame(tab)
        row.pack(fill="x",pady=3)
        if form is bool:
            var = tk.BooleanVar()
            self.check(row,text,var).pack(anchor="w")
        else:
            var = tk.StringVar()
            self.label(row,text,width=12).pack(side="left")
            if form in (str,"color"):
                entry = self.entries[key] = ttk.Entry(row,textvariable=var,width=8)
                entry.bind("<Return>",lambda ev:self.apply())
                if form=="color":
                    self.swatch = tk.Label(row,width=3,relief="solid",borderwidth=1)
                    self.button(row,"Choose…",self.choose_color).pack(side="right")
                    self.swatch.pack(side="right",padx=4)
                    self.swatch.bind("<Button-1>",lambda ev:self.choose_color())
                entry.pack(side="left",fill="x",expand=True)
            else:
                box = ttk.Combobox(row,state="readonly",textvariable=var,width=10)
                box.pack(side="left",fill="x",expand=True)
                self.menus_of[key] = box,form
        self.vars[key] = var
        var.trace_add("write",lambda *_:self.edited(key))

    def menus(self):
        copy_row = [("Copy image","C",self.copy_image)] if desk.MAC else []
        return [("File",[("Open…","o",self.open_file),("Open recent","",None),("Add series…","l",self.add_files),
                         ("Sample","",self.open_sample),None,
                         ("Save project","s",self.save_project),("Save project as…","S",lambda:self.save_project(True)),None,
                         ("Save figure…","e",self.save_figure),*copy_row,("Export Python…","",self.save_script)]),
                ("View",[("日本語 / English","",self.switch_language)])]

    def edit_rows(self):
        return [("Undo","z",self.undo),("Redo","Z",self.redo)]

    def relabel(self):
        for i,(title,_) in enumerate(PAGES):
            self.book.tab(i,text=tr(title))
        self.show(draw=False)

    def note(self,text,bad=False):
        self.status.configure(text=str(text)[:350],foreground=RED if bad else "")

    # Showing the project
    def names(self):
        return [f"{i+1}. {s['name']}" for i,s in enumerate(self.p["series"])]

    def show(self,draw=True):
        """Put self.p into every widget."""
        p,s = self.p,self.p["series"][self.idx]
        self.quiet = True
        self.styles.configure(values=[tr(k) for k in e.STYLES])
        self.styles.set(tr(next(k for k,v in e.STYLES.items() if v==p["preset"])))
        names = self.names()
        self.items.delete(0,"end")
        self.items.insert("end",*names)
        self.items.selection_set(self.idx)
        for key,var in self.vars.items():
            v = s[key] if key in SERIES else p[key]
            if key in self.menus_of:
                box,form = self.menus_of[key]
                choices = names if form=="series" else [tr(t) if t!=k else t for k,t in form.items() if key!="mode" or k!="steps" or "edges" in s]
                box.configure(values=choices)
                v = names[v] if form=="series" else tr(form[v]) if form.get(v,v)!=v else v
            var.set(v)
        self.quiet = False
        for key in ("left","right","top","bottom"):
            self.entries[key].configure(state="disabled" if p["auto"] else "normal")
        self.swatch.configure(background=e.mpl.colors.to_hex(s["color"]))
        unit = f" [{s['unit']}]" if s["unit"] else ""
        lines = [f"X   {s['label']}{unit}"]
        if s.get("source"):
            lines.append(tr("From   {name}",name=s["source"]))
        if "edges" in s:
            lines += [tr("Cuts   {text}",text=s["selection"] or tr("none")),
                      tr("Below   {a} ± {b}",a=f"{s['underflow'][0]:g}",b=f"{s['underflow'][1]**.5:.3g}"),
                      tr("Above   {a} ± {b}",a=f"{s['overflow'][0]:g}",b=f"{s['overflow'][1]**.5:.3g}")]
        self.info.configure(text="\n".join(lines)[:400])
        name = self.doc.path.name if self.doc.path else tr("Untitled")
        self.title(f"{name}{' •' if self.dirty() else ''} — HEP Plot Studio")
        if draw:
            self.preview()

    def dirty(self):
        return json.dumps(self.p)!=self.doc.clean

    def scale(self,p):
        """Pixels per inch that fill the preview area."""
        w,h = self.canvas.winfo_width()-32,self.canvas.winfo_height()-32
        return max(40,min(400,w/float(p["width"])*25.4,h/float(p["height"])*25.4))

    def preview(self):
        fig,notes = e.render(self.p,self.scale(self.p))
        self.photo = ImageTk.PhotoImage(Image.fromarray(e.np.asarray(fig.canvas.buffer_rgba())).copy())
        self.canvas.delete("all")
        self.canvas.create_image(self.canvas.winfo_width()/2,self.canvas.winfo_height()/2,image=self.photo)
        size = f"{float(self.p['width']):g} × {float(self.p['height']):g} mm"
        self.note("   ".join([size]+[tr(n) for n in notes]))

    def resized(self,event=None):
        if self.redraw:
            self.after_cancel(self.redraw)
        self.redraw = self.after(120,self.preview)

    # Editing. Every change is made on a copy and kept only when it can be drawn.
    def change(self,fn):
        """fn edits a copy and may return the series to select. True when it was accepted."""
        self.cancel()
        draft = copy.deepcopy(self.p)
        try:
            idx = fn(draft)
            idx = self.idx if idx is None else idx
            e.render(draft,72)
        except Exception as exc:
            self.note(tr("Not applied: {why}",why=explain(exc)),True)
            return False
        if draft!=self.p:
            self.past = self.past[-99:]+[(self.p,self.idx,self.doc)]
            self.future = []
        self.p,self.idx = draft,idx
        self.show()
        return True

    def cancel(self):
        if self.timer:
            self.after_cancel(self.timer)
            self.timer = None

    def edited(self,key):
        if self.quiet:
            return
        self.cancel()
        # Typing waits for a pause; menus and check boxes act at once.
        self.timer = self.after(500,self.apply) if key in self.entries else self.after(1,self.chosen)

    def chosen(self):
        """Take over a menu or check box. A refused choice goes back, so it cannot block later changes."""
        if not self.apply():
            self.show(draw=False)

    def flush(self):
        """Do not lose what was typed a moment ago."""
        if self.timer:
            self.apply()

    def fields_into(self,draft):
        for key,var in self.vars.items():
            v = var.get()
            if key in self.menus_of:
                box,form = self.menus_of[key]
                if form=="series":
                    v = int(v.split(".")[0])-1
                else:
                    v = next((k for k,t in form.items() if v in (tr(t) if t!=k else t,k)),v)
            target = draft["series"][self.idx] if key in SERIES else draft
            # Text that still means the same number is not a change.
            if str(target[key])!=str(v):
                target[key] = v

    def apply(self):
        focus = self.focus_get()
        place = focus.index("insert") if isinstance(focus,ttk.Entry) and focus in self.entries.values() else None
        done = self.change(self.fields_into)
        if done and place is not None:
            focus.icursor(place)
        return done

    def settle(self):
        """Take over anything still being typed. False when it cannot be drawn."""
        return self.apply()

    def step(self,source,target):
        self.cancel()
        if source:
            target.append((self.p,self.idx,self.doc))
            self.p,self.idx,self.doc = source.pop()
            self.show()

    def undo(self):
        self.step(self.past,self.future)

    def redo(self):
        self.step(self.future,self.past)

    def pick(self,event):
        chosen = self.items.curselection()
        if chosen and chosen[0]!=self.idx:
            if self.settle():
                self.idx = chosen[0]
            self.show(draw=False)

    def move(self,delta):
        def swap(p):
            i,j = self.idx,self.idx+delta
            if not 0<=j<len(p["series"]):
                return i
            p["series"][i],p["series"][j] = p["series"][j],p["series"][i]
            for k in ("num","den"):
                p[k] = {i:j,j:i}.get(p[k],p[k])
            return j
        if self.settle():
            self.change(swap)

    def remove(self):
        def drop(p):
            e.check(len(p["series"])>1,"A figure needs at least one series")
            i = self.idx
            p["series"].pop(i)
            if i in (p["num"],p["den"]):
                p.update(show=False,num=0,den=0)
            else:
                p.update(num=p["num"]-(p["num"]>i),den=p["den"]-(p["den"]>i))
            return min(i,len(p["series"])-1)
        if self.settle():
            self.change(drop)

    def set_style(self,event=None):
        key = list(e.STYLES.values())[self.styles.current()]
        if not self.change(lambda p:e.preset(p,key) and None):
            self.show(draw=False)

    def choose_color(self):
        color = colorchooser.askcolor(e.mpl.colors.to_hex(self.p["series"][self.idx]["color"]),parent=self)[1]
        if color:
            self.vars["color"].set(color)

    # Opening
    def replace(self,p,path=None,stem="figure",saved=True):
        """Start another figure. The old one can still be reached with Undo."""
        e.render(p,72)
        self.cancel()
        self.past = self.past[-99:]+[(self.p,self.idx,self.doc)]
        self.future = []
        self.p,self.idx = p,0
        self.doc = Document(json.dumps(p) if saved else "",path,stem)
        self.show()

    def may_leave(self):
        """Offer to save before the figure goes away."""
        self.flush()
        if not self.dirty():
            return True
        answer = desk.ask(self,tr("Save the changes to this figure?"),tr("Save"),tr("Do not save"),tr("Cancel"))
        return self.save_project() if answer==0 else answer==1

    may_quit = may_leave

    def open_sample(self):
        if self.may_leave():
            self.replace(e.sample())

    def choose_files(self,**options):
        return filedialog.askopenfilenames(parent=self,filetypes=[("JSON / CSV",FILES)],**self.settings.folder(),**options)

    def open_file(self):
        self.opened(self.choose_files())

    def add_files(self):
        self.read(self.choose_files(),True)

    def opened(self,paths):
        paths = [Path(p) for p in paths]
        if not paths:
            return
        add = False
        self.flush()
        if self.p!=e.sample() and not self.is_project(paths[0]):
            answer = desk.ask(self,tr("Add “{name}” to this figure?",name=paths[0].name),
                              tr("Add to this figure"),tr("New figure"),tr("Cancel"))
            if answer==2:
                return
            add = answer==0
        if add or self.may_leave():
            self.read(paths,add)

    def is_project(self,path):
        try:
            return json.loads(path.read_text(encoding="utf-8")).get("schema")=="hep-plot/v1"
        except Exception:
            return False

    def read(self,paths,add):
        """Read one or more files. Nothing changes unless all of them can be used."""
        try:
            series = []
            for path in map(Path,paths):
                if path.suffix.lower()==".csv":
                    new = import_csv(self,path)
                    if not new:
                        return
                    series += new
                else:
                    d = json.loads(path.read_text(encoding="utf-8"))
                    e.check(isinstance(d,dict),"This file is not a histogram from ROOT Studio")
                    if d.get("schema")=="hep-plot/v1":
                        p = e.upgrade(d)
                        if not add:
                            self.replace(p,path)
                            self.settings.remember(path)
                            return
                        series += p["series"]
                    else:
                        series += e.hist(d)
                self.inputs.add(path.resolve())
                # A histogram sent by ROOT Studio sits in a temporary folder that macOS clears.
                if not path.parent.name.startswith("root-studio-"):
                    self.settings.remember(path)
            if not series:
                return
            if add:
                return self.join(series)
            e.check(len({s["unit"] for s in series})==1,"The series have different X units")
            for i,s in enumerate(series):
                e.assign(s,i,e.DEFAULT)
            self.replace(e.project(series),stem=Path(paths[0]).stem,saved=len(series)==1)
        except Exception as exc:
            self.note(tr("Could not open: {why}",why=explain(exc)),True)

    def join(self,series):
        unit = self.p["series"][0]["unit"]
        blank = [s for s in series if not s["unit"]]
        if unit and blank and desk.ask(self,tr("The new series has no X unit. Is it in {unit} like this figure?",unit=unit),
                                       tr("Yes, use {unit}",unit=unit),tr("Cancel"))==0:
            for s in blank:
                s["unit"] = unit

        def extend(p):
            for s in series:
                e.check(s["unit"]==unit,"The series have different X units")
                e.assign(s,len(p["series"]),p["preset"])
                p["series"].append(s)
            return len(p["series"])-1
        if self.settle():
            self.change(extend)

    # Saving
    def target(self,ext):
        """Ask where to save. Data files that were opened are never overwritten."""
        stem = self.doc.path.stem if self.doc.path else self.doc.stem
        chosen = filedialog.asksaveasfilename(parent=self,defaultextension="."+ext,filetypes=[(ext,"*."+ext)],
                                              initialfile=stem+"."+ext,**self.settings.folder())
        if not chosen:
            return None
        chosen = Path(chosen)
        e.check(chosen.resolve() not in self.inputs,"This is one of the input files. Choose another name")
        return chosen

    def saving(self,fn):
        """Run a save step with the newest settings and report the result."""
        if not self.settle():
            return False
        try:
            return bool(fn())
        except Exception as exc:
            self.note(tr("Could not save: {why}",why=explain(exc)),True)
            return False

    def save_project(self,ask=False):
        def run():
            path = self.doc.path if self.doc.path and not ask else self.target("json")
            if not path:
                return False
            desk.write(path,json.dumps(self.p,ensure_ascii=False,indent=1))
            self.doc.path,self.doc.clean = path,json.dumps(self.p)
            self.settings.remember(path)
            self.show(draw=False)
            self.note(tr("Saved {name}",name=path.name))
            return True
        return self.saving(run)

    def save_script(self):
        def run():
            path = self.target("py")
            if path:
                e.export(path,self.p)
                self.note(tr("Saved {name}. Running it writes PDF, SVG and PNG next to it.",name=path.name))
        self.saving(run)

    def save_figure(self):
        def run():
            ext = self.format.get()
            path = self.target(ext)
            if not path:
                return
            fig,_ = e.render(self.p)
            e.save_figure(fig,self.p,path,ext)
            self.note(tr("Saved {name}",name=path.name)+("   "+self.check_pdf(path) if ext=="pdf" else ""))
        self.saving(run)

    def check_pdf(self,path):
        import check_pdf
        try:
            check_pdf.check(path,float(self.p["width"]))
            return tr("Width and embedded fonts are correct")
        except FileNotFoundError:
            return tr("Install Poppler to check the width and fonts automatically")
        except Exception as exc:
            return tr("Check the PDF: {why}",why=explain(exc))

    def copy_image(self):
        def run():
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp)/"figure.png"
                fig,_ = e.render(self.p)
                e.save_figure(fig,self.p,path,"png")
                subprocess.run(["/usr/bin/osascript","-e","on run argv","-e",
                                "set the clipboard to (read (POSIX file (item 1 of argv)) as «class PNGf»)","-e","end run",str(path)],
                               check=True,capture_output=True,env=dict(os.environ,LANG="en_US.UTF-8"))
            self.note(tr("Copied. Paste it into slides or a document (300 dpi)."))
        self.saving(run)


def import_csv(parent,path):
    with open(path,encoding="utf-8-sig",newline="") as f:
        keys = next(csv.reader(f),[])
    e.check(keys and all(keys) and len(set(keys))==len(keys),"The first row must hold column names, all different")
    win = tk.Toplevel(parent)
    win.transient(parent)
    win.title(path.name)
    form = ttk.Frame(win,padding=16)
    form.pack()
    errors = [k for k in keys[1:] if "err" in k.lower() or "sigma" in k.lower()]
    low = next((k for k in errors if any(t in k.lower() for t in ("lo","down","minus"))),errors[0] if errors else "")
    high = next((k for k in errors if any(t in k.lower() for t in ("hi","up","plus"))),low)
    guess = [keys[0],next((k for k in keys[1:] if k not in errors),keys[-1]),low,high,"",""]
    fields = []
    for text,value,choices in zip(["X","Y","Error down","Error up","X unit","Y unit"],guess,[keys,keys,[""]+keys,[""]+keys,None,None]):
        row = ttk.Frame(form)
        row.pack(fill="x",pady=3)
        ttk.Label(row,text=tr(text),width=12).pack(side="left")
        var = tk.StringVar(win,value)
        (ttk.Combobox(row,values=choices,state="readonly",textvariable=var) if choices else ttk.Entry(row,textvariable=var)).pack(fill="x")
        fields.append(var)
    problem = ttk.Label(form,foreground=RED,wraplength=320)
    problem.pack(anchor="w")
    result = []

    def read():
        vals = [v.get() for v in fields]
        try:
            result.append(e.csvdata(path,vals[:4],*vals[4:]))
            win.destroy()
        except Exception as exc:
            problem.configure(text=explain(exc))
    ttk.Button(form,text=tr("Read"),command=read,default="active").pack(side="right",pady=(10,0))
    ttk.Button(form,text=tr("Cancel"),command=win.destroy).pack(side="right",pady=(10,0),padx=6)
    win.bind("<Return>",lambda ev:read())
    win.bind("<Escape>",lambda ev:win.destroy())
    win.grab_set()
    parent.wait_window(win)
    return result


def main():
    os.environ["PATH"] = os.environ.get("PATH","")+":/opt/homebrew/bin:/usr/local/bin"
    Studio(paths=[p for p in sys.argv[1:] if Path(p).is_file()]).mainloop()


if __name__=="__main__":
    main()
