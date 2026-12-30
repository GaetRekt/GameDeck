"""Tiny dependency-free Ed25519 check (RFC 8032) for signed provider registries.

Verification only; GameDeck never contains or generates private registry keys.
"""
import hashlib

Q = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493
D = (-121665 * pow(121666, Q-2, Q)) % Q
I = pow(2, (Q-1)//4, Q)


def _inv(x): return pow(x, Q-2, Q)

def _xrecover(y):
    xx = (y*y - 1) * _inv(D*y*y + 1) % Q
    x = pow(xx, (Q+3)//8, Q)
    if (x*x - xx) % Q != 0: x = (x * I) % Q
    if x & 1: x = Q - x
    return x

B_Y = 4 * _inv(5) % Q
B = (_xrecover(B_Y), B_Y)


def _edwards(P, Qp):
    x1,y1=P; x2,y2=Qp
    denx=_inv(1 + D*x1*x2*y1*y2)
    deny=_inv(1 - D*x1*x2*y1*y2)
    return ((x1*y2+x2*y1)*denx % Q, (y1*y2+x1*x2)*deny % Q)


def _scalarmult(P, e):
    if e == 0: return (0,1)
    Qp = _scalarmult(P, e//2)
    Qp = _edwards(Qp,Qp)
    if e & 1: Qp = _edwards(Qp,P)
    return Qp


def _decodeint(s): return int.from_bytes(s,'little')

def _decodepoint(s):
    if len(s)!=32: raise ValueError('bad point length')
    y = _decodeint(s) & ((1<<255)-1)
    if y >= Q: raise ValueError('bad y')
    x = _xrecover(y)
    if bool(x & 1) != bool(_decodeint(s) >> 255): x = Q-x
    P=(x,y)
    # Curve check.
    if (-x*x + y*y - 1 - D*x*x*y*y) % Q != 0: raise ValueError('point off curve')
    return P


def _verify_digest(public_key: bytes, signature: bytes, digest: bytes) -> bool:
    try:
        if len(public_key)!=32 or len(signature)!=64 or len(digest)!=64:return False
        A=_decodepoint(public_key);R=_decodepoint(signature[:32]);S=_decodeint(signature[32:])
        if S>=L:return False
        h=_decodeint(digest) % L
        return _scalarmult(B,S) == _edwards(R,_scalarmult(A,h))
    except Exception:
        return False


def verify(public_key: bytes, message: bytes, signature: bytes) -> bool:
    if len(public_key)!=32 or len(signature)!=64:return False
    h=hashlib.sha512();h.update(signature[:32]);h.update(public_key);h.update(message)
    return _verify_digest(public_key,signature,h.digest())


def verify_file(public_key: bytes, path, signature: bytes, chunk_size=4*1024*1024) -> bool:
    """Verify Ed25519 without loading a release archive wholly in memory."""
    try:
        if len(public_key)!=32 or len(signature)!=64:return False
        h=hashlib.sha512();h.update(signature[:32]);h.update(public_key)
        with open(path,'rb') as fh:
            for chunk in iter(lambda:fh.read(max(64*1024,int(chunk_size))),b''):
                h.update(chunk)
        return _verify_digest(public_key,signature,h.digest())
    except (OSError,ValueError,TypeError):
        return False
