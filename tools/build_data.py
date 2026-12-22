"""Builds the John 1:1-18 data (const T) and inserts it into index.html. Run: python3 tools/build_data.py"""
import csv,json,re,unicodedata
from pathlib import Path
R=Path(__file__).resolve().parent.parent;D=str(R/'data')+'/'
nf=lambda x:unicodedata.normalize('NFC',x)
rows=[nf(l).rstrip('\n').split('\t') for l in open(D+'nestle1904-jan1.tsv',encoding='utf-8-sig')]
V={v:[r for r in rows if r[0]==f'John 1:{v}'] for v in range(1,19)}
C=dict(N='nominative',G='genitive',D='dative',A='accusative');NU=dict(S='singular',P='plural');GE=dict(M='masculine',F='feminine',N='neuter')
cng=lambda s:f'{C[s[0]]} {NU[s[1]]}, {GE[s[2]]}'
PC={nf('ἐν'):'dative',nf('πρός'):'accusative',nf('εἰς'):'accusative'}
PE={'1':'1st','2':'2nd','3':'3rd'}
def form(m,l):
    if m=='PREP' or l in(nf('χωρίς'),nf('ὀπίσω')):return 'preposition with '+PC.get(l,'genitive')
    if m in(F:={'CONJ':'conjunction','CONJ-N':'negative conjunction','PRT-N':'negative particle','ADV':'adverb'}):return F[m]
    p=m.split('-')
    if p[0]=='V':
        t,vo,mo=re.match(r'(2?[PIFAR])([AMPDN])([ISNP])$',p[1]).groups()
        T={'P':'present','I':'imperfect','A':'aorist' if vo=='P' else 'first aorist','2A':'second aorist','R':'perfect','2R':'perfect'}[t]
        W={'A':'active','P':'passive','D':'middle (deponent)','N':'middle-passive (deponent)'}[vo]
        s=T+('' if l==nf('εἰμί') else ' '+W)
        if mo=='N':return 'infinitive, '+s
        if mo=='P':return f'participle, {s}, {cng(p[2])}'
        return s+(', subjunctive' if mo=='S' else '')+f', {PE[p[2][0]]} person {NU[p[2][1]]}'
    if p[0]=='P' and p[1][0]=='1':return f'personal pronoun, 1st person, '+{'1DP':'dative plural','1GS':'genitive singular','1NP':'nominative plural'}[p[1]]
    K={'N':'noun','T':'article','A':'adjective','P':'personal pronoun','D':'demonstrative pronoun','R':'relative pronoun','K':'relative pronoun'}[p[0]]
    if l==nf('εἷς'):K='numeral'
    if l==nf('οὐδείς'):K='negative pronoun'
    return f'{K}, {cng(p[1])}'+(', superlative' if p[2:]==['S'] else '')
G=dict(nf(x).split('=') for x in """ἐν=in, on, among/ἀρχή=beginning/εἰμί=to be/ὁ=(article)/λόγος=word/καί=and, also/πρός=with, at, toward/θεός=God/οὗτος=this/πᾶς=every, all/διά=through/αὐτός=he, she, it/γίνομαι=to become, come into being/χωρίς=without/οὐδέ=nor, not even/εἷς=one/ὅς=who, which/ζωή=life/φῶς=light/ἄνθρωπος=man, human being/σκοτία=darkness/φαίνω=to shine/οὐ=not/καταλαμβάνω=to overcome, grasp/ἀποστέλλω=to send/παρά=from/ὄνομα=name/Ἰωάννης=John/ἔρχομαι=to come/εἰς=to, into, for/μαρτυρία=testimony/ἵνα=in order that/μαρτυρέω=to testify/περί=about/πιστεύω=to believe/ἐκεῖνος=that/ἀλλά=but/ἀληθινός=true/φωτίζω=to give light to/κόσμος=world/γινώσκω=to know/ἴδιος=one’s own/παραλαμβάνω=to receive/ὅσος=as many as, all who/δέ=but, and/λαμβάνω=to take, receive/δίδωμι=to give/ἐξουσία=authority, right, power/τέκνον=child/ἐκ=from, out of/αἷμα=blood/θέλημα=will/σάρξ=flesh/ἀνήρ=man, husband/γεννάω=to beget, give birth to/σκηνόω=to pitch a tent, dwell/ἐγώ=I/θεάομαι=to behold/δόξα=glory/ὡς=as, like/μονογενής=only begotten, one and only/πατήρ=father/πλήρης=full/χάρις=grace/ἀλήθεια=truth/κράζω=to cry out/λέγω=to say/ὀπίσω=after, behind/ἔμπροσθεν=before, ahead of/ὅτι=because, for, that/πρῶτος=first/πλήρωμα=fullness/ἀντί=instead of, for/νόμος=law/Μωϋσῆς=Moses/Ἰησοῦς=Jesus/Χριστός=Christ, Anointed One/οὐδείς=no one/ὁράω=to see/πώποτε=ever, at any time/κόλπος=bosom, side/ἐξηγέομαι=to explain, make known""".split('/'))
NOTE={(1,2):'No article after the preposition; it is still usually translated as definite.',(1,14):'No article and placed before the verb: this is the predicate. The subject is ὁ Λόγος.',(2,1):'Masculine because it refers to ὁ Λόγος.',(3,1):'A neuter plural subject takes a singular verb.',(3,12):'Some editions put a full stop before ὃ γέγονεν and join these words to verse 4.',(5,7):'The first present tense in this passage.',(5,11):'Neuter because it refers to τὸ φῶς.',(5,13):'Can mean “overcome” or “comprehend”. UBG has „ogarnęła”, BSB chooses “overcome”.',
(6,1):'“There appeared”, in contrast to ἦν in verse 1.',(6,3):'The perfect stresses the state: he was sent and is a messenger.',(9,10):'The masculine accusative (with ἄνθρωπον, so UBG) looks the same here as the neuter nominative (with φῶς, so BSB). Compare the two translations.',(11,3):'Neuter: “what is one’s own”.',(11,7):'Masculine: “his own people”. Compare τὰ ἴδια.',(12,8):'Literally “children”: so BSB, while UBG has „synami” (“sons”). The nominative and accusative look the same here.',(12,12):'A participle with the article works like a noun: “those who believe”.',(13,4):'Plural, literally “of bloods”.',(14,7):'From σκηνή, “tent”: literally “pitched his tent”.',(14,17):'UBG: „jednorodzony” (“only begotten”), BSB: “one and only”.',(15,6):'A perfect with present meaning: “cries out”.',(15,15):'With the article ὁ: “the one who comes”.',(15,20):'A superlative used as a comparative, with the genitive: “earlier than I”.',(16,1):'UBG begins with „A” (“and”) because it follows a text with καί.',(18,6):'UBG has „Syn” (“Son”) because it follows a text with υἱός. BSB renders Θεός as “Himself God”.',(18,8):'A participle of εἰμί, with the article: “the one who is”.'}
PL=open(D+'ubg-powiazania-jan1.txt').read().strip().split('\n')
ubg=open(D+'ubg-jan1.txt').read().strip().split('\n')[:18]
# BSB: manual Biblica/Clear alignments; neighbouring words with the same alignment are joined
rd=lambda f:csv.DictReader(open(D+f,encoding='utf-8'),delimiter='	',quoting=3)
T=[r for r in rd('bsb-jan1.tsv') if r['id'].startswith('43001')]
src=[r for r in rd('sblgnt-jan1.tsv') if r['id'].startswith('n43001')]
A=json.load(open(D+'bsb-powiazania-jan1.json'))
L={}
for r in A:
    for x in r['target']:
        if x.startswith('43001'):L.setdefault(x,set()).update(int(y[9:12]) for y in r['source'])
FIX={r['verse']:r['links'] or '' for r in rd('john/links-en/corrections.tsv') if r['chapter']=='1'}
EN=[]
for v in range(1,19):
    s=[nf(r['lemma']) for r in src if r['id'][1:9]==f'43001{v:03d}'];n=[r[5] for r in V[v]]
    assert len(s)==len(n),v
    if s!=n:print('SBLGNT/Nestle lemmas',v,[(a,b) for a,b in zip(s,n) if a!=b])
    txt=''.join(r['text']+('' if r['skip_space_after'] else ' ') for r in T if r['id'].startswith(f'43001{v:03d}')).strip();
    pos=0;sp=[]
    for r in [r for r in T if r['id'].startswith(f'43001{v:03d}')]:
        if not re.search(r'\w',r['text']):continue
        assert r['text'] in txt[pos:],(v,r['text'],txt[pos:])
        i=txt.index(r['text'],pos);lead=txt[pos:i]
        if sp and lead.strip():
            m=re.match(r'\S*',lead).group();sp[-1][0]+=m;lead=lead[len(m):]
        g=sorted(L.get(r['id'],[]));w=lead.strip()+r['text'];pos=i+len(r['text'])
        if sp and sp[-1][1]==g and g and re.search(r'\w$',sp[-1][0]) and not lead.strip():sp[-1][0]+=' '+w
        else:sp.append([w,g])
    sp[-1][0]+=txt[pos:];assert ' '.join(a for a,_ in sp)==txt,(v,sp)
    # Some published links are wrong at the source: a hand-corrected verse replaces them.
    c=FIX.get(str(v));assert c is None or ' '.join(x.rsplit('=',1)[0] for x in c.split('/'))==txt,(v,c)
    EN.append(c or '/'.join(a+'='+','.join(map(str,g)) for a,g in sp))
out=[]
for v in range(1,19):
    n=len(V[v]);gr=[]
    for i,r in enumerate(V[v],1):
        l=r[5];gr.append([r[1],'|'.join([('ὁ, ἡ, τό' if l=='ὁ' else l),form(r[2],l),G[l]]+([nf(NOTE[v,i])] if(v,i)in NOTE else []))])
    s=[x.rsplit('=',1) for x in PL[v-1].split('/')];assert ' '.join(a for a,_ in s)==ubg[v-1],v
    for k,X in(('UBG',PL),('BSB',EN)):
        u={int(x) for y in X[v-1].split('/') for x in y.rsplit('=',1)[1].split(',') if x};assert max(u)<=n
        m=[V[v][j-1][1] for j in range(1,n+1) if j not in u and V[v][j-1][5]!='ὁ']
        if m:print(k,v,'no counterpart',m)
    out.append('{gr:'+json.dumps(gr,ensure_ascii=False)+',\npl:'+json.dumps(PL[v-1],ensure_ascii=False)+',\nen:'+json.dumps(EN[v-1],ensure_ascii=False)+'}')
h=(R/'index.html').read_text();a=h.index('const T=[');b=h.index('const KEY=')
(R/'index.html').write_text(h[:a]+'const T=[\n'+',\n'.join(out)+'\n];\n'+h[b:])
print('Wrote',len(out),'verses')
