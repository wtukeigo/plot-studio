import json
import tempfile
import runpy
from pathlib import Path
import numpy as np
import engine as e

example = '{"schema":"hep-hist/v1","x":{"label":"Energy","unit":"MeV","edges":[0,1,3]},"series":[{"name":"Demo","sumw":[2,1],"sumw2":[4,5],"underflow":[0,0],"overflow":[1,1]}],"selection":"quality == 1"}'


def rendered(p,**kwargs):
    fig,_ = e.render(dict(p,**kwargs))
    return fig.axes[0]


def test_log():
    """Empty and one-event bins are normal in the tail of a histogram."""
    a = dict(e.sample()["series"][1],sumw=[9,5,1,0,0,2,1,0,1],sumw2=[9,5,1,0,0,2,1,0,1])
    p = e.project([a])
    ax = rendered(p,ylog=True)
    assert ax.get_yscale()=="log" and 0 < ax.get_ylim()[0] < 1 < 9 < ax.get_ylim()[1]
    np.testing.assert_allclose(ax.patches[0].get_data().values,a["sumw"])
    # The lower error, not the upper one, decides what fits on a log axis.
    c = dict(e.style(0),mode="points",marker="o",name="c",label="x",x=[1,2],y=[5,6],err=[[1,1],[10,10]],unit="",yunit="")
    rendered(e.project([c]),ylog=True)
    with np.testing.assert_raises(ValueError):
        rendered(e.project([dict(a,sumw=[0]*9)]),ylog=True)
    assert any("Negative" in n for n in e.render(dict(e.project([dict(a,sumw=[-1]+a["sumw"][1:])]),ylog=True))[1])


def test_checks():
    p = e.sample()
    for bad in [dict(xmin="inf"),dict(xmin="nan"),dict(xmin="a"),dict(xmin=3,xmax=1),dict(ymin=0,ylog=True),
                dict(auto=False,left=60,right=50),dict(auto=False,left=-1),dict(width=10),dict(width="")]:
        with np.testing.assert_raises(ValueError):
            rendered(p,**bad)
    fig,_ = e.render(dict(p,rmin="0.5",rmax="1.5"))
    np.testing.assert_allclose(fig.axes[1].get_ylim(),[.5,1.5])
    # Steps with a marker show both in the legend.
    s = [dict(p["series"][1],marker="s")]
    legend = rendered(e.project(s)|dict(series=s)).get_legend()
    assert len(legend.legend_handles)==1 and type(legend.legend_handles[0]).__name__!="StepPatch"


def test_upgrade():
    """Projects saved by the first version used Japanese words and had no ratio limits."""
    old = e.sample()
    new = json.dumps(old)
    for k in ("rmin","rmax"):
        old.pop(k)
    old.update(font="自動",legend="なし")
    for s,mode in zip(old["series"],["散布","階段"]):
        s.pop("source")
        s["mode"] = mode
    p = e.upgrade(json.loads(json.dumps(old)))
    assert (p["font"],p["legend"],[s["mode"] for s in p["series"]])==("auto","none",["points","steps"])
    e.render(p)
    assert json.dumps(e.upgrade(json.loads(new)))==new
    first = {k:v for k,v in old.items() if k not in ("preset","font","fontsize","linewidth","auto")}
    assert e.upgrade(json.loads(json.dumps(first)))["preset"]=="paper"
    for bad in ({},[],{"schema":"hep-plot/v1","series":[]},dict(p,num=5)):
        with np.testing.assert_raises(ValueError):
            e.upgrade(bad)
    csv = dict(e.style(0),name="c",label="x",x=[1],y=[5],err=[[1],[1]],unit="MeV",yunit="")
    with np.testing.assert_raises(ValueError):
        e.upgrade(dict(p,series=[p["series"][0],csv]))


def test_selection():
    d = json.loads(example)
    d["source"] = "a.root:events/energy"
    d["series"].append(dict(d["series"][0],name="Demo (before cuts)",selection=""))
    a,b = e.hist(d)
    assert (a["selection"],b["selection"],b["source"])==("quality == 1","",d["source"])


def test_all():
    for key in e.STYLES.values():
        demo = e.preset(e.sample(),key)
        fig,_ = e.render(demo)
        spec = e.PRESETS[key]
        np.testing.assert_allclose(fig.get_size_inches(),spec["size"])
        assert fig.axes[0].patches[0].get_linewidth() == spec["line"]
        assert fig.axes[0].yaxis.label.get_fontsize() == spec["font"]
    assert e.sample()["preset"] == "paper-hep"
    assert e.sample()["series"][1]["color"] == "#244F78"
    a = e.hist(json.loads(example))[0]
    np.testing.assert_allclose(e.values(a,True),[[2,.5],[2,np.sqrt(5)/2]])
    b = dict(a,sumw=[0,-2])
    r,err = e.ratio(a,b,True)
    assert np.isnan(r[0]) and r[1]==-.5 and np.isclose(err[1],1.25)
    assert e.ratio(a,b,False)[1] is None
    with np.testing.assert_raises(ValueError):
        e.ratio(a,dict(b,edges=[0,1,4]),True)
    for bad in ["[4,-5]","[4]","[4,NaN]"]:
        with np.testing.assert_raises(ValueError):
            e.hist(json.loads(example.replace("[4,5]",bad)))
    b.update(name="負の重みを含む予測ヒストグラムの長い日本語の凡例です",color="#D55E00")
    p = dict(e.project([a,b]),show=True,den=1,density=True,xlabel="エネルギー $E$")
    with np.testing.assert_raises(ValueError):
        e.render(dict(p,ylog=True))
    fig,note = e.render(p)
    assert any("zero" in n for n in note)
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp)/"demo.py"
        e.export(f,p)
        output = runpy.run_path(str(f))
        assert output["p"]==p
        np.testing.assert_allclose(output["fig"].get_size_inches(),[3.5,2.6])
        for x,y in zip(fig.axes,output["fig"].axes):
            assert x.get_xlabel()==y.get_xlabel()
            assert x.get_ylabel()==y.get_ylabel()
            np.testing.assert_allclose(x.get_ylim(),y.get_ylim())
            for u,v in zip(x.collections,y.collections):
                for j,k in zip(u.get_segments(),v.get_segments()):
                    np.testing.assert_allclose(j,k)
        csv = f.with_suffix(".csv")
        csv.write_text("x,y\n1,2\n3,a\n")
        with np.testing.assert_raises_regex(ValueError,"line 3"):
            e.csvdata(csv,["x","y","",""],"","")


if __name__=="__main__":
    for test in (test_all,test_log,test_checks,test_upgrade,test_selection):
        test()
    print("engine OK")
