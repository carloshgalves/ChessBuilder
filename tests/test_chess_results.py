import pytest
from chessbuilder.chess_results import Page, event_id, allowed, roster, standings, parse_detail, parse_fide_ratings

def table(rows):
    return "<table>"+"".join("<tr>"+"".join("<td>"+str(x)+"</td>" for x in row)+"</tr>" for row in rows)+"</table>"

def players():
    return roster(Page(table([["No.","Name","FideID","FED","RtgI","RtgN"],[1,"Pessoa, Ana","123456","BRA",1717,1800],[2,"Pessoa, Bia","","BRA",0,1750]])))

def test_urls():
    assert event_id("https://s2.chess-results.com/tnr973585.aspx?lan=10&art=9&snr=7")==973585
    for u in ["http://chess-results.com/tnr1.aspx","https://chess-results.com.evil.test/tnr1.aspx","https://chess-results.com@localhost/tnr1.aspx","https://chess-results.com:8080/tnr1.aspx","https://chess-results.com/SpielerSuche.aspx"]:
        with pytest.raises(ValueError): event_id(u)
    with pytest.raises(ValueError): allowed("https://ratings.fide.com/profile/123")
    allowed("https://ratings.fide.com/profile/123",fide=True)

def test_roster_standings_detail():
    p=players()
    assert p[1]["rating_international"] is None
    assert p[1]["fide_id"] is None
    standings(Page(table([["Rk.","SNo","Name","Pts.","TB1"],[1,1,"Pessoa, Ana","3,5",9],[2,2,"Pessoa, Bia",2,8]])),p)
    assert p[0]["rank"]==1 and p[0]["points"]==3.5
    details=table([["Name","Pessoa, Ana"],["Starting rank",1],["Rating international",1717],["Performance rating",1800],["FIDE rtg +/-","+23,6"],["Points","3,5"],["Rank",1]])
    rounds=table([["Rd.","Bo.","SNo","Name","Rtg","FED","Pts.","Res.","we","w-we","K","rtg+/-"],[1,1,2,"Pessoa, Bia",1750,"BRA",2,"w 1","0,45","0,55",20,11],[2,2,3,"Outra",1800,"BRA",2,"b ½","0,4","0,1",20,2],[3,"",0,"bye",0,"","","1","","","",""]])
    d=parse_detail(Page(details+rounds),p[0])
    assert d["performance"]==1800 and d["rating_change"]==23.6 and d["projected_rating"]==1740.6
    assert d["wins"]==1 and d["draws"]==1 and d["losses"]==0
    assert d["rounds"][0]["rating"]==1750 and d["rounds"][0]["rating_change"]==11
    assert d["rounds"][1]["color"]=="black"
    with pytest.raises(ValueError): parse_detail(Page(details),p[1])

def test_missing_delta_and_rating_modalities():
    p=players()[0]
    d=parse_detail(Page(table([["Name",p["name"]],["Starting rank",1],["Points",0]])),p)
    assert d["points"]==0 and d["rating_change"] is None and d["projected_rating"] is None
    assert parse_fide_ratings(Page(table([["Period","STD. RATING","STD GMS","RPD","RPD GMS","BLZ","BLZ GMS"],["2026-Nov",1700,3,1750,1,0,0]])))=={"period":"2026-Nov","standard":1700,"rapid":1750,"blitz":None}

def test_nested_tables():
    page=Page("<table><tr><td>"+table([["No.","Name"],[1,"Ana"]])+"</td></tr><tr><td>footer</td></tr></table>")
    assert roster(page)[0]["name"]=="Ana"

def test_public_search_form_and_identity_scoping():
    from chessbuilder.chess_results import search_form, search_results
    page=Page('<form action="SpielerSuche.aspx"><input name="__VIEWSTATE" type="hidden" value="state"><input name="txtFideId" type="text"><input name="btnSearch" type="submit" value="Search"></form>')
    action,data=search_form(page,"123456")
    assert action=="SpielerSuche.aspx" and data["txtFideId"]=="123456" and data["__VIEWSTATE"]=="state"
    result=Page(table([["Fide-ID","Tournament"],["123456",'<a href="/tnr123.aspx?art=9">A</a>'],["123456",'<a href="https://evil.test/tnr456.aspx">B</a>'],["999999",'<a href="/tnr789.aspx">C</a>']]))
    assert [x["event_id"] for x in search_results(result,"https://chess-results.com/SpielerSuche.aspx","123456")]==[123]

def test_import_persistence_and_history(tmp_path, monkeypatch):
    from chessbuilder import chess_results as cr
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path))
    def fake_page(client,url):
        if "art=0" in url:
            return Page("<h2>Evento de teste</h2>"+table([["No.","Name","FideID","RtgI"],[1,"Pessoa, Ana","123456",1717],[2,"Pessoa, Bia","654321",1800]]))
        return Page(table([["Rk.","SNo","Name","Pts."],[1,2,"Pessoa, Bia",3],[2,1,"Pessoa, Ana",2]]))
    monkeypatch.setattr(cr,"get_page",fake_page)
    monkeypatch.setattr(cr.time,"sleep",lambda _:None)
    first=cr.import_event(cr.ImportEvent(url="https://chess-results.com/tnr123.aspx",name="Ana Pessoa"))
    assert first["selected"]==1 and len(cr.events())==1
    cr.import_event(cr.ImportEvent(url="https://chess-results.com/tnr456.aspx",name=""))
    assert len(cr.history(123,1)["events"])==2
    cr.select_player(123,cr.Selection(snr=2))
    assert next(e for e in cr.events() if e["id"]==123)["selected"]==2
    cr.import_event(cr.ImportEvent(url="https://s1.chess-results.com/tnr123.aspx?lan=10",name=""))
    assert len(cr.events())==2
