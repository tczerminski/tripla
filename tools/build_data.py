"""Składa dane J 1,1-18 (const T) i wstawia je do index.html. Uruchom: python3 tools/build_data.py"""
import csv,json,re,unicodedata
from pathlib import Path
R=Path(__file__).resolve().parent.parent;D=str(R/'data')+'/'
nf=lambda x:unicodedata.normalize('NFC',x)
rows=[nf(l).rstrip('\n').split('\t') for l in open(D+'nestle1904-jan1.tsv',encoding='utf-8-sig')]
V={v:[r for r in rows if r[0]==f'John 1:{v}'] for v in range(1,19)}
C=dict(N='mianownik',G='dopełniacz',D='celownik',A='biernik');NU=dict(S='lp.',P='lm.');GE=dict(M='r. męski',F='r. żeński',N='r. nijaki')
cng=lambda s:f'{C[s[0]]} {NU[s[1]]}, {GE[s[2]]}'
PC={nf('ἐν'):'celownikiem',nf('πρός'):'biernikiem',nf('εἰς'):'biernikiem'}
def form(m,l):
    if m=='PREP' or l in(nf('χωρίς'),nf('ὀπίσω')):return 'przyimek z '+PC.get(l,'dopełniaczem')
    if m in(F:={'CONJ':'spójnik','CONJ-N':'spójnik przeczący','PRT-N':'partykuła przecząca','ADV':'przysłówek'}):return F[m]
    p=m.split('-')
    if p[0]=='V':
        t,vo,mo=re.match(r'(2?[PIFAR])([AMPDN])([ISNP])$',p[1]).groups()
        ma=t in('A','2A');T={'P':'praesens','I':'imperfectum','A':'aoryst' if vo=='P' else 'aoryst I','2A':'aoryst II','R':'perfectum','2R':'perfectum'}[t]
        e='y' if ma else 'e'
        W={'A':'czynn'+e,'P':'biern'+e,'D':'medialn'+e+' (deponens)','N':'medialno-biern'+e+' (deponens)'}[vo]
        s=T+('' if l==nf('εἰμί') else ' '+W)
        if mo=='N':return 'bezokolicznik, '+s
        if mo=='P':return f'imiesłów, {s}, {cng(p[2])}'
        return s+(', tryb łączący' if mo=='S' else '')+f', {p[2][0]} os. {NU[p[2][1]]}'
    if p[0]=='P' and p[1][0]=='1':return f'zaimek osobowy 1 os., '+{'1DP':'celownik lm.','1GS':'dopełniacz lp.','1NP':'mianownik lm.'}[p[1]]
    K={'N':'rzeczownik','T':'rodzajnik','A':'przymiotnik','P':'zaimek osobowy','D':'zaimek wskazujący','R':'zaimek względny','K':'zaimek względny'}[p[0]]
    if l==nf('εἷς'):K='liczebnik'
    if l==nf('οὐδείς'):K='zaimek przeczący'
    return f'{K}, {cng(p[1])}'+(', stopień najwyższy' if p[2:]==['S'] else '')
G=dict(nf(x).split('=') for x in '''ἐν=w, na, wśród/ἀρχή=początek/εἰμί=być/ὁ=(rodzajnik)/λόγος=słowo/καί=i, a/πρός=u, przy, ku/θεός=Bóg/οὗτος=ten/πᾶς=każdy, wszystek/διά=przez/αὐτός=on, ona, ono/γίνομαι=stawać się, powstawać/χωρίς=bez/οὐδέ=ani, nawet nie/εἷς=jeden/ὅς=który/ζωή=życie/φῶς=światło/ἄνθρωπος=człowiek/σκοτία=ciemność/φαίνω=świecić/οὐ=nie/καταλαμβάνω=ogarnąć, pochwycić/ἀποστέλλω=posyłać/παρά=od/ὄνομα=imię/Ἰωάννης=Jan/ἔρχομαι=przychodzić/εἰς=do, na, w/μαρτυρία=świadectwo/ἵνα=aby/μαρτυρέω=świadczyć/περί=o/πιστεύω=wierzyć/ἐκεῖνος=tamten, ów/ἀλλά=ale, lecz/ἀληθινός=prawdziwy/φωτίζω=oświecać/κόσμος=świat/γινώσκω=poznawać/ἴδιος=własny/παραλαμβάνω=przyjmować/ὅσος=ilu, którzykolwiek/δέ=zaś, lecz/λαμβάνω=brać, przyjmować/δίδωμι=dawać/ἐξουσία=władza, prawo, moc/τέκνον=dziecko/ἐκ=z/αἷμα=krew/θέλημα=wola/σάρξ=ciało/ἀνήρ=mężczyzna, mąż/γεννάω=rodzić/σκηνόω=rozbić namiot, zamieszkać/ἐγώ=ja/θεάομαι=oglądać/δόξα=chwała/ὡς=jak, jako/μονογενής=jednorodzony, jedyny/πατήρ=ojciec/πλήρης=pełny/χάρις=łaska/ἀλήθεια=prawda/κράζω=wołać/λέγω=mówić/ὀπίσω=za, po/ἔμπροσθεν=przed/ὅτι=bo, ponieważ, że/πρῶτος=pierwszy/πλήρωμα=pełnia/ἀντί=zamiast, za/νόμος=prawo/Μωϋσῆς=Mojżesz/Ἰησοῦς=Jezus/Χριστός=Chrystus, Pomazaniec/οὐδείς=nikt/ὁράω=widzieć/πώποτε=kiedykolwiek/κόλπος=łono/ἐξηγέομαι=objaśnić, opowiedzieć'''.split('/'))
NOTE={(1,2):'Brak rodzajnika po przyimku; mimo to zwykle tłumaczy się określenie.',(1,14):'Bez rodzajnika i przed czasownikiem: to orzecznik. Podmiotem jest ὁ Λόγος.',(2,1):'Rodzaj męski, bo odnosi się do ὁ Λόγος.',(3,1):'Podmiot w liczbie mnogiej rodzaju nijakiego łączy się z czasownikiem w liczbie pojedynczej.',(3,12):'Część wydań stawia kropkę przed ὃ γέγονεν i łączy te słowa z wersetem 4.',(5,7):'Pierwszy czas teraźniejszy w tym fragmencie.',(5,11):'Rodzaj nijaki, bo odnosi się do τὸ φῶς.',(5,13):'Może znaczyć „pokonać” albo „pojąć”. UBG ma „ogarnęła”, BSB wybiera „overcome”.',
(6,1):'„Pojawił się”, w kontraście do ἦν z wersetu 1.',(6,3):'Perfectum podkreśla stan: został posłany i jest posłańcem.',(9,10):'Biernik r. męskiego (przy ἄνθρωπον, tak UBG) wygląda tu tak samo jak mianownik r. nijakiego (przy φῶς, tak BSB). Porównaj oba języki.',(11,3):'Rodzaj nijaki: „to, co własne”.',(11,7):'Rodzaj męski: „swoi”, ludzie. Porównaj z τὰ ἴδια.',(12,8):'Dosłownie „dzieci”: tak BSB, a UBG ma „synami”. Mianownik i biernik brzmią tu tak samo.',(12,12):'Imiesłów z rodzajnikiem działa jak rzeczownik: „wierzący”.',(13,4):'Liczba mnoga, dosłownie „z krwi” wielu.',(14,7):'Od σκηνή, „namiot”: dosłownie „rozbił namiot”.',(14,17):'UBG: „jednorodzony”, BSB: „one and only”.',(15,6):'Perfectum o znaczeniu teraźniejszym: „woła”.',(15,15):'Z rodzajnikiem ὁ: „ten, który przychodzi”.',(15,20):'Stopień najwyższy użyty jak wyższy, z dopełniaczem: „wcześniejszy ode mnie”.',(16,1):'UBG zaczyna od „A”, bo opiera się na tekście z καί.',(18,6):'UBG ma „Syn”, bo opiera się na tekście z υἱός. BSB oddaje Θεός słowami „Himself God”.',(18,8):'Imiesłów od εἰμί, z rodzajnikiem: „ten, który jest”.'}
PL=open(D+'ubg-powiazania-jan1.txt').read().strip().split('\n')
ubg=open(D+'ubg-jan1.txt').read().strip().split('\n')[:18]
# BSB: ręczne powiązania Biblica/Clear; sąsiednie słowa o tym samym powiązaniu sklejone
rd=lambda f:csv.DictReader(open(D+f,encoding='utf-8'),delimiter='	',quoting=3)
T=[r for r in rd('bsb-jan1.tsv') if r['id'].startswith('43001')]
src=[r for r in rd('sblgnt-jan1.tsv') if r['id'].startswith('n43001')]
A=json.load(open(D+'bsb-powiazania-jan1.json'))
L={}
for r in A:
    for x in r['target']:
        if x.startswith('43001'):L.setdefault(x,set()).update(int(y[9:12]) for y in r['source'])
EN=[]
for v in range(1,19):
    s=[nf(r['lemma']) for r in src if r['id'][1:9]==f'43001{v:03d}'];n=[r[5] for r in V[v]]
    assert len(s)==len(n),v
    if s!=n:print('lematy SBLGNT/Nestle',v,[(a,b) for a,b in zip(s,n) if a!=b])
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
    EN.append('/'.join(a+'='+','.join(map(str,g)) for a,g in sp))
out=[]
for v in range(1,19):
    n=len(V[v]);gr=[]
    for i,r in enumerate(V[v],1):
        l=r[5];gr.append([r[1],'|'.join([('ὁ, ἡ, τό' if l=='ὁ' else l),form(r[2],l),G[l]]+([nf(NOTE[v,i])] if(v,i)in NOTE else []))])
    s=[x.rsplit('=',1) for x in PL[v-1].split('/')];assert ' '.join(a for a,_ in s)==ubg[v-1],v
    for k,X in(('UBG',PL),('BSB',EN)):
        u={int(x) for y in X[v-1].split('/') for x in y.rsplit('=',1)[1].split(',') if x};assert max(u)<=n
        m=[V[v][j-1][1] for j in range(1,n+1) if j not in u and V[v][j-1][5]!='ὁ']
        if m:print(k,v,'bez odpowiednika',m)
    out.append('{gr:'+json.dumps(gr,ensure_ascii=False)+',\npl:'+json.dumps(PL[v-1],ensure_ascii=False)+',\nen:'+json.dumps(EN[v-1],ensure_ascii=False)+'}')
h=(R/'index.html').read_text();a=h.index('const T=[');b=h.index('const KEY=')
(R/'index.html').write_text(h[:a]+'const T=[\n'+',\n'.join(out)+'\n];\n'+h[b:])
print('Zapisano',len(out),'wersetów')
