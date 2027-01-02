"""A pluggable, unprivileged testimony compiler. No base model is a world oracle."""
from hashlib import sha256

CODES=("Y","N","U","C")

def accepted(text):
    if type(text) is not str or not text.strip() or len(text)>320 or not text.isprintable():
        raise ValueError("expected one short printable statement")
    return sha256(text.encode("utf-8")).hexdigest()

def valid(code):
    if type(code) is not str or code not in CODES:
        raise ValueError("unknown testimony code")
    return code

def abstain(text):
    accepted(text)
    return "U"

def simple(text):
    """A fixed lexical baseline with no claim to resolve quotation or reference."""
    accepted(text)
    if any(x in text for x in ("坚持","各执一词","却说","分歧","争执","两说","坚称","不认同")):
        return "C"
    if any(x in text for x in ("听说","转述","计划","不确定","还没","昨天","明天","邻站","没开门")):
        return "U"
    if any(x in text for x in ("只","不再","改卖","改做","改办","换成","变成","停办","取消","改成")):
        return "N"
    if any(x in text for x in ("还","仍","照常","一样","没变","依旧","照旧","如常","就是")):
        return "Y"
    return "U"

class Compiled234:
    """Exact frozen replay. No nearest-match guessing for unknown inputs."""
    def __init__(self,pairs):
        self.codes={}
        for text,code in pairs:
            sig=accepted(text)
            if sig in self.codes:
                raise ValueError("duplicate statement")
            self.codes[sig]=valid(code)
    def __call__(self,text):
        return self.codes.get(accepted(text),"U")

def packet(text,compiler):
    # Run the untrusted compiler outside of the persistent individual. Neither
    # an address, confidence nor a second instruction can be returned by it.
    digest=accepted(text)
    return digest,valid(compiler(text))
