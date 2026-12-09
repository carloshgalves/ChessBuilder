import chess
import pytest

from chessbuilder.db import connect,migrate
from chessbuilder.endgame_motifs import endgame_move,endgame_position
from chessbuilder.explorer import theme_catalog
from chessbuilder.importer import parse,store
from chessbuilder.positional_themes import ANALYSIS_THEMES,BOARD_THEMES,MOVE_THEMES,POSITIONAL_LABELS,analysed_position,featured,played_position
from chessbuilder.thematic_games import find_games,index_batch,initialize


@pytest.fixture
def local(tmp_path,monkeypatch):
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR',str(tmp_path));migrate()


def test_catalog_topics_have_a_detection_route():
    groups=theme_catalog()['groups']
    assert set(POSITIONAL_LABELS)==BOARD_THEMES|MOVE_THEMES|ANALYSIS_THEMES
    assert set(POSITIONAL_LABELS)<=groups['strategy'].keys()
    assert {'opposition','triangulation','lucena','philidor','wrong_bishop'}<=groups['endgame_technique'].keys()
    assert sum('doubled_rooks' in group for group in groups.values())==1


def test_batteries_witness_the_actual_order_and_clear_file():
    b=chess.Board('7k/8/8/8/1R6/8/1R6/1Q5K w - - 0 1')
    hits=featured(b,chess.WHITE,{'doubled_rooks','alekhine_gun','file_battery','connected_rooks','closed_file'})
    assert hits['alekhine_gun']==[chess.B1,chess.B2,chess.B4]
    assert hits['doubled_rooks']==[chess.B2,chess.B4]
    assert 'closed_file' not in hits
    b.set_piece_at(chess.B3,chess.Piece(chess.PAWN,chess.WHITE))
    assert 'alekhine_gun' not in featured(b,chess.WHITE,{'alekhine_gun'})


def test_minority_attack_requires_contact_by_a_smaller_pawn_group():
    b=chess.Board('6k1/1p6/p1p5/8/8/1P6/P7/6K1 w - - 0 1')
    m=b.parse_san('b4');after=b.copy();after.push(m)
    assert not played_position(b,m,after,{'minority_attack'})
    after.push_san('Kf7');step=after.parse_san('b5');later=after.copy();later.push(step)
    assert played_position(after,step,later,{'minority_attack'})['minority_attack']==[chess.B5,chess.A6,chess.C6]


def test_pawn_greed_requires_a_saved_inferior_capture():
    b=chess.Board('4k3/8/8/8/1p6/8/P7/R3K3 w - - 0 1')
    # Move the white pawn to a3 to create a real capture of b4.
    b.remove_piece_at(chess.A2);b.set_piece_at(chess.A3,chess.Piece(chess.PAWN,chess.WHITE))
    analysis={'perspective':'white','best':{'cp':60,'mate':None,'depth':17,'pv':['a1b1']},
              'played':{'cp':-80,'mate':None,'depth':17,'pv':['a3b4']}}
    assert analysed_position(b,analysis,{'pawn_greed'})=={'pawn_greed':([chess.A3,chess.B4],'a1b1')}
    analysis['played']['cp']=55
    assert not analysed_position(b,analysis,{'pawn_greed'})


def test_endgame_structures_and_stalemate_are_measurable():
    lucena=chess.Board('1K6/1P1k4/8/8/8/8/r7/7R w - - 0 1')
    assert 'lucena' in endgame_position(lucena,chess.WHITE,{'lucena'})
    ending=chess.Board('7k/5K2/6Q1/8/8/8/8/8 w - - 0 1')
    ending.push_san('Qf5')
    assert endgame_move(ending,{'stalemate'})=={'stalemate':[chess.F5,chess.H8]}


def test_theme_search_after_version_upgrade_keeps_previous_hits(local):
    g,pgn=next(parse('[White "Alice"]\n[Black "Bob"]\n[SetUp "1"]\n[FEN "7k/7p/8/8/1R6/8/1R6/1Q5K w - - 0 18"]\n\n18. Kg2 *'))
    assert store(g,pgn,username='Alice')
    assert index_batch()==1
    result=find_games('any','alekhine_gun',scope='personal')
    assert result['games'][0]['squares']==['b1','b2','b4']
    with connect() as c:
        c.execute('UPDATE study_version SET version=2')
        c.commit()
        initialize(c)
    upgrading=find_games('any','alekhine_gun',scope='personal')
    assert upgrading['indexing'] and upgrading['total']==1
    assert index_batch()==1
    assert not find_games('any','alekhine_gun',scope='personal')['indexing']
