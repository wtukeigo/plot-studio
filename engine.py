"""HEP Plot Studio • data checks, drawing and export. No window code."""
import csv
import json
import textwrap
from pathlib import Path

import numpy as np
import matplotlib as mpl
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg

from contextlib import contextmanager
from matplotlib import font_manager

# Skill imports
from research_plot import PRESETS, plot_style, series_style

# Plot Studio styles
DEFAULT = "paper-hep"
STYLES = {"Paper, HEP":DEFAULT, "Paper, modern":"paper-modern", "Paper, black and white":"paper-mono",
          "Slides 16:9":"slides", "Quick check":"diagnostic", "Paper, first version":"paper"}
MODES = ("steps","points","line")
# Words that version 1 files stored in Japanese.
OLD = {"階段":"steps","散布":"points","折れ線":"line","なし":"none","自動":"auto"}
FONTS = {f.name for f in font_manager.fontManager.ttflist}


@contextmanager
def theme(p):
    key = p.get("preset", "paper")
    check(key in STYLES.values(), "Unknown style")
    with plot_style(key):
        rc = mpl.rcParams
        family = p.get("font", "auto")
        if family == "auto":
            family = rc["font.family"][0]
        if family == "sans-serif":
            family = next((x for x in rc["font.sans-serif"] if x in FONTS), "DejaVu Sans")
        jp = "BIZ UDMincho" if family == "STIXGeneral" else "BIZ UDGothic"
        fonts = [family] + [x for x in (jp,"Arial Unicode MS","Hiragino Sans","Noto Sans CJK JP") if x in FONTS][:1]
        size = float(p.get("fontsize", rc["font.size"]))
        line = float(p.get("linewidth", rc["lines.linewidth"]))
        check(4 <= size <= 60 and .1 <= line <= 10, "Text must be 4 to 60 pt and lines 0.1 to 10 pt")
        rc.update({"font.family":fonts, "font.size":size, "axes.labelsize":size,
                   "xtick.labelsize":size, "ytick.labelsize":size, "legend.fontsize":size*.9,
                   "lines.linewidth":line})
        yield


def assign(s,i,key):
    check(i < 7,"A figure can hold 7 series. Split it into two figures")
    with plot_style(key):
        style = series_style(i,markers=True)
    s.update(color=style["color"],line=style["linestyle"],
             marker=style["marker"] if s["mode"]=="points" else "none")


def preset(p,key):
    spec = PRESETS[key]
    width,height = (round(v*25.4,3) for v in spec["size"])
    for i,s in enumerate(p["series"]):
        assign(s,i,key)
    p.update(preset=key,width=width,height=height,fontsize=spec["font"],linewidth=spec["line"],
             font="auto",auto=True,bw=False)
    return p


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def numbers(x, n=None):
    check(isinstance(x, list) and x and (n is None or len(x) == n)
          and all(type(v) in (int, float) and np.isfinite(float(v)) for v in x),
          "The file has a wrong number of values or a value that is not finite")
    return np.array(x, float)


def style(i):
    s = dict(mode="steps")
    assign(s,i,DEFAULT)
    return s


def hist(d):
    check(d["schema"] == "hep-hist/v1", "This file is not a histogram from ROOT Studio")
    x = d["x"]
    e = numbers(x["edges"])
    check(np.all(np.diff(e) > 0), "Bin edges must be in increasing order")
    check(d["series"] and isinstance(d["selection"], str), "The file has no series or a broken selection")
    out = []
    for i, s in enumerate(d["series"]):
        check(all(isinstance(t, str) for t in (x["label"], x["unit"], s["name"])), "Names and units must be text")
        numbers(s["sumw"], len(e)-1)
        check(min(numbers(s["sumw2"], len(e)-1)) >= 0, "Squared weights cannot be negative")
        for k in ("underflow", "overflow"):
            check(numbers(s[k], 2)[1] >= 0, "Squared weights cannot be negative")
        out.append(dict(name=s["name"], edges=x["edges"], unit=x["unit"], label=x["label"],
                        selection=str(s.get("selection",d["selection"])),
                        source=str(d.get("source","")), **{k:s[k] for k in
                        ("sumw","sumw2","underflow","overflow")}, **style(i)))
    return out


def csvdata(path, cols, unit, yunit):
    a = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        for row in r:
            try:
                v = [float(row[k]) if k else 0 for k in cols]
                check(np.isfinite(v).all() and min(v[2:]) >= 0, "a value is not finite or an error is negative")
                a.append(v)
            except Exception as exc:
                raise ValueError(f"CSV line {r.line_num}: {exc}") from exc
    check(a and all(cols[:2]), "The CSV needs X, Y and at least one row")
    x,y,lo,hi = map(list,zip(*a))
    return dict(style(0), mode="points", marker="o", source=Path(path).name, name=cols[1], label=cols[0],
                x=x,y=y,err=[lo,hi],unit=unit,yunit=yunit)


def values(s, density):
    w = np.diff(s["edges"]) if density else 1
    return np.array(s["sumw"])/w, np.sqrt(s["sumw2"])/w


def ratio(a,b,independent):
    check("edges" in a and a["edges"] == b.get("edges") and a["unit"] == b["unit"],
          "A ratio needs two histograms with the same bins and unit")
    n,en = values(a,False)
    d,ed = values(b,False)
    d = np.where(d == 0,np.nan,d)
    return n/d, np.hypot(en/d,n/d*ed/d) if independent else None


def project(series):
    return preset(dict(schema="hep-plot/v1", series=series, xlabel=series[0]["label"],
                ylabel=series[0].get("yunit") or "Events", width=150,height=115,
                left=16,right=5,top=6,bottom=15,xlog=False,ylog=False,
                xmin="",xmax="",ymin="",ymax="", density=False,bw=False,
                rmin="",rmax="",
                legend="best",show=False,num=0,den=0,independent=False),DEFAULT)


def upgrade(p):
    """Check a saved project and bring files from earlier versions up to date."""
    check(isinstance(p,dict) and p.get("schema")=="hep-plot/v1" and isinstance(p.get("series"),list) and p["series"],
          "This is not a Plot Studio project")
    base = project([dict(s) for s in p["series"]])
    if "preset" not in p:
        base.update(preset="paper",font="auto",fontsize=10,linewidth=1.5,auto=False)
    p = dict(base,**p)
    p["legend"],p["font"] = (OLD.get(p[k],p[k]) for k in ("legend","font"))
    p["series"] = [dict(s,mode=OLD.get(s.get("mode"),s.get("mode"))) for s in p["series"]]
    for s in p["series"]:
        s.setdefault("source","")
        check(s["mode"] in MODES and ("edges" in s or s["mode"]!="steps"),"A series has an unknown form")
    check(all(isinstance(p[k],int) and 0<=p[k]<len(p["series"]) for k in ("num","den")),"The ratio names a missing series")
    return p


def sample():
    s = hist(dict(schema="hep-hist/v1", x=dict(edges=list(range(1,11)),label=r"Energy $E$",unit="MeV"),
                  selection="",source="Sample",series=[dict(name=k,sumw=y,sumw2=y,underflow=[0,0],overflow=[1,1])
                  for k,y in [("Data",[4,8,15,24,23,17,10,6,2]),("Model",[3,7,14,21,25,19,12,5,3])]]))
    s[0].update(mode="points",marker="o")
    return dict(project(s),show=True,den=1,independent=True)


def render(p,dpi=130):
    with theme(p):
        return _draw(p,dpi)


def limits(p,lo,hi,log=False):
    try:
        out = [float(p.get(k)) if str(p.get(k,"")).strip() else None for k in (lo,hi)]
    except ValueError:
        raise ValueError("An axis limit is not a number") from None
    check(all(v is None or np.isfinite(v) for v in out),"An axis limit is not a number")
    check(not log or all(v is None or v>0 for v in out),"A log axis needs limits above zero")
    check(None in out or out[0]<out[1],"The axis minimum must be below the maximum")
    return out


def save_figure(fig,p,path,ext):
    with theme(p):
        fig.savefig(path,format=ext,dpi=300)


def _draw(p,dpi):
    ss = p["series"]
    try:
        w,h,left,right,top,bottom = (float(p[k]) for k in ("width","height","left","right","top","bottom"))
    except ValueError:
        raise ValueError("Size and margins must be numbers") from None
    check(40 <= w <= 450 and 40 <= h <= 450, "The size must be 40 to 450 mm")
    check(p.get("auto") or (min(left,right,top,bottom)>=0 and left+right<=90 and top+bottom<=90),
          "Margins must be 0 or more and leave room for the plot")
    fig = Figure(figsize=(w/25.4,h/25.4), dpi=dpi,layout="constrained" if p.get("auto") else "none")
    FigureCanvasAgg(fig)
    ax = fig.add_subplot()
    notes = []
    if p.get("font","auto") not in FONTS|{"auto"}:
        notes.append("The font of this figure is not installed, so another one is used")
    unit = ss[0]["unit"]
    ratio_limits = limits(p,"rmin","rmax")
    if p["show"]:
        ax.remove()
        ax,bot = fig.subplots(2,sharex=True,height_ratios=[3,1],gridspec_kw=dict(hspace=.09))
        a,b = ss[p["num"]],ss[p["den"]]
        r,er = ratio(a,b,p["independent"])
        mid = np.array(a["edges"][:-1])+np.diff(a["edges"])/2
        bot.axhline(1,color=".55",ls="--")
        bot.errorbar(mid,r,yerr=er,fmt="ko",ms=.75*mpl.rcParams["lines.markersize"],elinewidth=.8*mpl.rcParams["lines.linewidth"])
        bot.set_ylabel("Ratio")
        if np.isnan(r).any():
            bot.plot(mid[np.isnan(r)], [0.12]*np.isnan(r).sum(),"kx",transform=bot.get_xaxis_transform())
            notes.append("× marks bins where the denominator is zero")
        bot.set_ylim(*ratio_limits)
    else:
        bot = ax
    handles,labels = [],[]
    for i,s in enumerate(ss):
        check(unit == s["unit"], "The series have different X units")
        if "edges" in s:
            e = np.array(s["edges"],float)
            x = e[:-1]+np.diff(e)/2
            y,err = values(s,p["density"])
        else:
            check(not p["density"], "Only histograms can be divided by the bin width")
            x,y,err = (np.asarray(s[k],float) for k in ("x","y","err"))
        if p["xlog"]:
            check(min(s.get("edges",x)) > 0,"A log X axis needs X values above zero")
        steps = y
        if p["ylog"]:
            # Empty bins are normal in a log plot: the steps fall to the axis and points are left out.
            check((y>0).any(),"A log Y axis needs at least one value above zero")
            if (y<0).any():
                notes.append("Negative values are not shown on the log axis")
            y = np.where(y>0,y,np.nan)
        color = "#111111" if p["bw"] else s["color"]
        ls = ["-","--","-.",":","--","-.","-"][i%7] if p["bw"] else s["line"]
        mk = s["marker"]
        if p["bw"] and s["mode"] != "steps":
            mk = "os^DvPX"[i%7]
        label = s["name"]
        if "$" not in label:
            label = textwrap.fill(label,max(8,int(w/6)))
        if s["mode"] == "steps":
            line = ax.stairs(steps,e,baseline=None,color=color,ls=ls,lw=mpl.rcParams["lines.linewidth"],label=label)
        artist = ax.errorbar(x,y,yerr=err,color=color,ls=ls if s["mode"]=="line" else "none",
                    marker=mk if mk!="none" or s["mode"]!="points" else "o",
                    capsize=2,label=label,elinewidth=.8*mpl.rcParams["lines.linewidth"])
        handles.append(artist if s["mode"]!="steps" else line if mk=="none" else (line,artist))
        labels.append(label)
    for k in "xy":
        if p[k+"log"]:
            getattr(ax,"set_"+k+"scale")("log")
        getattr(ax,"set_"+k+"lim")(*limits(p,k+"min",k+"max",p[k+"log"]))
    bot.set_xlabel(p["xlabel"] + (f" [{unit}]" if unit else ""))
    ax.set_ylabel(p["ylabel"] + (" / "+(unit or "bin width") if p["density"] else ""))
    if p["legend"]!="none":
        ax.legend(handles,labels,loc=p["legend"],frameon=False)
    if not p.get("auto"):
        fig.subplots_adjust(left=left/100,right=1-right/100,top=1-top/100,bottom=bottom/100)
    # MathText uses only the first text family outside the math spans.
    from matplotlib.text import Text
    for text in fig.findobj(Text):
        value = text.get_text()
        if "$" in value and any(ord(ch) >= 0x3000 for ch in value):
            text.set_fontfamily(mpl.rcParams["font.family"][-1])
    fig.canvas.draw()
    box = fig.get_tightbbox(fig.canvas.get_renderer())
    if min(box.x0,box.y0,w/25.4-box.x1,h/25.4-box.y1)<0:
        notes.append("Some text is outside the figure. Make the figure or its margins larger")
    return fig,list(dict.fromkeys(notes))


def export(path,p):
    # Freeze the same helper used by the GUI so the saved script works offline.
    import inspect
    import research_plot
    helper = inspect.getsource(research_plot).split("@dataclass",1)[0]
    source = Path(__file__).read_text(encoding="utf-8")
    code = source.split("# Skill imports",1)[0] + helper + source.split("# Plot Studio styles",1)[1].split("def export(",1)[0]
    Path(path).write_text(code+"\np = json.loads("+repr(json.dumps(p))+")\n"
        "fig, note = render(p)\nprint(*note)\nfor ext in ['pdf','svg','png']:\n"
        "    save_figure(fig,p,Path(__file__).with_suffix('.'+ext),ext)\n",encoding="utf8")
