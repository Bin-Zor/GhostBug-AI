"""Translate a deliberately small, typed C#-style expression subset into the interpreter."""
import re

TOKEN = re.compile(r'\s*(\d+|[A-Za-z_][A-Za-z_0-9]*|&&|\|\||==|!=|<=|>=|[()+*!<>?:-])')
PRECEDENCE = {'||':1,'&&':2,'==':3,'!=':3,'<':4,'>':4,'<=':4,'>=':4,'+':5,'-':5,'*':6}

def translate(source, names, expected_type=None):
    if not isinstance(source,str) or len(source)>2000: raise ValueError('Expression length exceeds limit')
    source=source.strip(); tokens=[]; pos=0
    while pos<len(source):
        m=TOKEN.match(source,pos)
        if not m: raise ValueError('Unsupported C# token (division, modulo, statements and calls are not supported)')
        tokens.append(m.group(1)); pos=m.end()
    if len(tokens)>150: raise ValueError('Expression too complex')
    index=0
    def peek(): return tokens[index] if index<len(tokens) else None
    def take():
        nonlocal index
        t=peek()
        if t is None: raise ValueError('Unexpected end of expression')
        index+=1; return t
    def need(t):
        if take()!=t: raise ValueError('Expected '+t)
    def parse(min_prec=0):
        t=take()
        if t=='(':
            left,kind=parse(); need(')')
        elif t in ('!','+','-'):
            x,kind=parse(7)
            if (t=='!' and kind!='bool') or (t!='!' and kind!='int'): raise ValueError('Invalid unary operand type')
            left='('+('not ' if t=='!' else t)+x+')'
        elif t in ('true','false'):
            left,kind=t.title(),'bool'
        elif t.isdecimal():
            left,kind=str(int(t)),'int'
        elif t in names:
            left,kind=t,'int'
        else: raise ValueError('Unknown or invalid C# token: '+t)
        while peek() in PRECEDENCE and PRECEDENCE[peek()]>=min_prec:
            op=take(); right,rkind=parse(PRECEDENCE[op]+1)
            if op in ('&&','||'):
                if kind!='bool' or rkind!='bool': raise ValueError('Boolean operator requires Boolean operands')
                kind='bool'
            elif op in ('==','!='):
                if kind!=rkind: raise ValueError('Equality requires matching types')
                kind='bool'
            else:
                if kind!='int' or rkind!='int': raise ValueError('Integer operands required')
                kind='bool' if op in ('<','>','<=','>=') else 'int'
            left='('+left+' '+{'&&':'and','||':'or'}.get(op,op)+' '+right+')'
        if min_prec==0 and peek()=='?':
            take()
            if kind!='bool': raise ValueError('Conditional requires Boolean condition')
            yes,yk=parse(); need(':'); no,nk=parse()
            if yk!=nk: raise ValueError('Conditional branches require matching types')
            left,kind='('+yes+' if '+left+' else '+no+')',yk
        return left,kind
    try: result,kind=parse()
    except RecursionError as exc: raise ValueError('Expression too complex') from exc
    if peek() is not None: raise ValueError('Unexpected C# token: '+peek())
    if expected_type is not None and kind != expected_type: raise ValueError('Return type mismatch')
    return result
