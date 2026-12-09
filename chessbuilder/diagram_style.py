"""Foreground descriptors learned from four manually transcribed sample diagrams.

The two other diagrams from the supplied page were excluded from training.
This is a style-specific reference bank, not a universal piece classifier.
"""
import base64
import zlib
from functools import lru_cache

# 26 medoids (13 classes, two square backgrounds), 8x8 quantized ink features.
DATA="eJzFVAuyJCkIFMG/Zf27qu9/0UmwZyP2BGP4mqelCJkJzv3zEcK0Kc9lnBuRWUjXtUTbX0dyTnLpvSYhb0MPeD/vi5hhItvAVzbLbGsuBWtiKUWYHHnSqQ/Zc0QxYCkhlByCIJaEZ5P+mziIyynEjABqjanhq485B7IHaL7PbAsvkYh4rhnBaUDeBfHqBl5DUM/ECAw3JUULL0YW9RcZoQQn3gljZnXnfOCo7igZLhyy5aWZeU1GH44zT9EfDx86vRciRVHwa2DCh5tWcbEbM39HPxs8G5CBONi2N6tHLSPSq/gTkeAncr/8Jw8AdQZk02JRS7+T9k0tKf4gvwBX/EoBM5I55RRr8lT6siyVXM0plYooM4YyUhOm+/EHgzQUVkBEkQJ7AJ3YE26VgnNZ8VbYQgiaYQwsSWYsylxOJakwasmlwUoxmsGPTpxJYnqMJeUCRFvJuWZHAfnLDwfFnKNIVL9BONHM0fQnSqfyA7xYeYaNJk8/lSs88VuKmXydhvt1nJva9TyblcdYFP5c970g277UtmjAf3F3Lc37x6780TG2oeu+H1ZY3CrZ/XWUTD63CBy9m4zqKLYIsRXk0Y+tj3NIPa6x30O499GX5Ki13npwVNZ96/I//mVWAZTMJGOrdRtBxtk7/LhUGiAmF1POqv9Qx6jBcJmKPK9F9V+O9x7R+fN5zk/len/W57ukuObl+10AfH6+7wBUcV3XnoD7rMJ43FUDaPtzNXHhfu/rSrTce3ueIqnx9r76YHvep2oA0IcJOM++4e8xYXgu29i+r+lg+X60/+DZ7wW41y+G6mrbtlX+q3u9sM76uef9+r5GaHoe9cPX+544Wd731Y2A8AELyhvCYr/FFCG9FYGW0rBxXOd57Z62bVnUc6rQHcJPrdamuCV0IqtF6I9cC1kkSxMuKCYf/HJs+zG8W7dl7Btw/9UBmk9U/D36aPbaUqBc9beDUCBA4KlHC/g+rL3en8N01avyzQMK6PC3jjFWdDcvXhlsY122oPWTkvp14zytb4+pZ0aaikMplgf1hpHdH1HBHwI="
LABELS=".BKN PQRbknpqr".replace(" ","")

def ink_feature(pixels):
    import cv2
    import numpy as np
    a=np.asarray(pixels,dtype=np.float32).reshape(32,32)
    a=cv2.GaussianBlur(a,(5,5),.85)
    border=np.concatenate([a[:3,:].ravel(),a[-3:,:].ravel(),a[:,:3].ravel(),a[:,-3:].ravel()])
    bg=np.median(border)
    x=np.clip((bg-a-.06)/max(bg,.45),0,1)
    return cv2.resize(x,(8,8),interpolation=cv2.INTER_AREA)

def bank():
    import numpy as np
    values=np.frombuffer(zlib.decompress(base64.b64decode(DATA)),dtype=np.uint8).astype(np.float32).reshape(13,2,8,8)/31
    return values

@lru_cache(maxsize=1)
def augmented_bank():
    import cv2
    import numpy as np
    values=[];labels=[];parities=[];penalties=[]
    for i,by_parity in enumerate(bank()):
        for p,t in enumerate(by_parity):
            for dx in (-.4,0,.4):
                for dy in (-.4,0,.4):
                    for scale in (.9,1,1.1):
                        matrix=cv2.getRotationMatrix2D((3.5,3.5),0,scale)
                        matrix[:,2]+=[dx,dy]
                        values.append(cv2.warpAffine(t,matrix,(8,8),flags=cv2.INTER_LINEAR))
                        labels.append(i);parities.append(p)
                        penalties.append(.0004*(abs(dx)+abs(dy)+abs(scale-1)*4))
    values=np.asarray(values,dtype=np.float32)
    return values,np.asarray(labels),np.asarray(parities),np.asarray(penalties),(values*values).sum((1,2))

def rank_features(features):
    """Compare across small alignment, size and contrast variations."""
    import numpy as np
    if len(features)!=64:return None
    values,labels,parities,penalties,den=augmented_bank()
    rankings=[];best=[]
    for i,f in enumerate(features):
        f=np.asarray(f,dtype=np.float32).reshape(8,8)
        scale=np.clip((values*f).sum((1,2))/np.maximum(den,1e-8),.75,1.3)
        parity=(i//8+i%8)%2
        errors=((values*scale[:,None,None]-f)**2).mean((1,2))+.002*(parities!=parity)+penalties
        ds=[float(errors[labels==j].min()) for j in range(len(LABELS))]
        rankings.append(dict(zip(LABELS,ds)))
        best.append(min(ds))
    labels=[min(x,key=x.get) for x in rankings]
    occupied=[err for err,label in zip(best,labels) if label!="."]
    if len(occupied)<4 or float(np.mean(best))>.0035 or float(np.quantile(best,.9))>.008 or float(np.mean(occupied))>.006:return None
    return rankings

def rank_style(cells):
    """Accept a whole-board style match only when occupied and empty cells fit."""
    if len(cells)!=64:return None
    return rank_features([ink_feature(x) for x in cells])
