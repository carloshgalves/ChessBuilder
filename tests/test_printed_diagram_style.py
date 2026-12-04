import base64,zlib
import pytest
np=pytest.importorskip("numpy")
pytest.importorskip("cv2")
from chessbuilder.diagram_style import rank_features

# Ink descriptors from the two held-out diagrams, not the four training diagrams.
DATA="eJzdV01PG1cUPW8+DN29sUFJunqeMbRNNzOegUpkM/aM2wq6cMBjhGABrTyQNouoSIaSLNKqbaLCoh8KVekqaZs2SVcFNjXLVFGxf1TvG9uR6IJBAhqlFz35a95799x77j0XcEC7s1ZV49jGbBNYeAbUG1AadXvwzto3+B9Y5p1ZrtUqHPX3gc0HYNE01MDDxcayn7qZUYAGbgCXKBQLfwHvPQXb+ptrnY6vH7Sr3QsW6ffbwPwecGUXbPMZ1w7attZq2ecKrG8KLVVgPKqXJu9tLo00GrYWVoS+3hRncr7mA69/CqyvAde+BEauIvfu504u8JwzOf9FmkIpGvgauLxLuaP8XtmH8jvljnLLokic+nzKC3J0h5kH7CzgmFC4wlUwoYQhT92v0943iX/XHwC3iFu39qB3Dvlgp22rcSN9f5op5J8q/SPf8jnyL0eUJ984BDPN1PMZPaKUixKmMBjPOzmu5LJQIWgZhpF6f8YHXiV8Cz918W3tE762yHQ6thJFXHGJfjtlZH78hU/8+cjeaLZKlTfa0/ioNQMvzJ8a/2lN9gcmAE5QOUsW672DcQbu9fmTN4k/JhjxR5X84YZQXJcn9xu0hNHzwQDr/nF2gvAn/Fd9wCom3MRIALy2iqF6o0j7u+cTGfrYjuB7GawfH+kt5734IIlP+mZ+7DNGKr/T9yuWxZWixZP8ytgWKb/FAldNS8hntNDjWlARrEyFIOj3WgCpZcNhaKfdzxhh1KTACzhuKW+rPFtwXVvzQqG5Yzy5n87R7t5dZFFFYP5XYG6b7iDtaMaLeiOqMnJL+WoJ6s2H4lJrx5ncbpVHRzszmGrXMB4nhY8MyeDkz8APv5E+3APGV1G4tl0q1Cql4+NzBia1jzAW3q75H25vfDy3/cnSheaynYnqQltvcjVnIbO8IliRamXjW2DlM1C8oUt9DCv20f6/T2vvaP+X2vcKaf/UXlf/F/ahkrbrnU5ViWOR4B+8neg+FvaS55SDQ0GzgS/717njTzNdkH4sdvVjS/bX3Z5+dIQWx+fvn9QX2ePnviN+fA/MrgKjV1FY+aKUdczz79+y2NVeD2D0QZbVWBV5r0xv/oMeJvkxRByjuobT13/GVaPXv6W+S/2bp/xc/4M0cA/awSHPtNqCecHpr/co/E+mceHJQ3vq8FFpZ609XZnoBNhqS/08/fwm8WmEwSJ8RcLnTQNvrcKqN8rP9YP19cP4lz6eQJ9eduvFx/TKpq0K1QoDR/UCW69VfGZkU/mnhaHsU4LNhNT/laT/q1GdD9ciX5Hz2QDF/jL135v3iTv3k/rOUH0PtFpyfkv3L9F/pzv7mTn5StNFb/47Rv/Rrx05OybzSfb5kvyWZyT7z9kK46P5D9whz4uj6sTjxzcuNmZ9+t+H6/WGYFY6vZXAFaQHQuJO8BVd+s4jfXR96b8SCiiOyVXBnbwiciTVWtaEDtccPcl8awWeWS4PWVY45gzHsa8Hnq9STrVgzE7ue8H2DyS+8Yg="

@pytest.mark.parametrize("index,fen",[(0,"r6r/1pp3k1/1b6/p2P1p2/P1N1pn2/2P2PP1/BP5P/4RR1K"),(1,"rnb3kr/ppp4p/3b3B/3Pp2n/2BP4/3K1Rp1/PPP3q1/RN1Q4")])
def test_reference_diagrams(index,fen):
    packed=np.frombuffer(zlib.decompress(base64.b64decode(DATA)),dtype=np.uint8)
    values=np.empty(packed.size*2,dtype=np.uint8)
    values[::2]=packed>>4;values[1::2]=packed&15
    features=values.astype(np.float32).reshape(2,64,8,8)[index]/15
    expected="".join("."*int(c) if c.isdigit() else c for c in fen if c!="/")
    rankings=rank_features(features)
    assert rankings is not None
    assert "".join(min(r,key=r.get) for r in rankings)==expected

def test_blank_not_recognized_as_printed_style():
    assert rank_features(np.zeros((64,8,8),dtype=np.float32)) is None
