import sys,re,json,time
sys.path.insert(0,'scripts')
import verificar_cursos as v
from urllib.parse import urlsplit
from urllib.request import Request,urlopen
def get(u,n=6_000_000):
    try:
        with urlopen(Request(u,headers={"User-Agent":v.AGENTE,"Accept":"*/*","Accept-Language":"es"}),timeout=40) as r:
            return r.status,r.geturl(),r.read(n).decode('utf-8','replace')
    except Exception as e: return getattr(e,'code',type(e).__name__),u,''
def rob(u):
    try: return v.permiso_robots(u)
    except Exception as e: return repr(e)
P=[
'https://learn.microsoft.com/api/catalog/?locale=es-es&type=learningPaths',
'https://knowledge.iadb.org/sitemap.xml','https://knowledge.iadb.org/es/catalogo-de-cursos','https://knowledge.iadb.org/es/cursos-autoformativos',
'https://academy.hubspot.com/sitemap.xml','https://academy.hubspot.com/es/courses','https://academy.hubspot.com/es/courses/ai-for-marketers','https://academy.hubspot.com/es/courses/seo-training',
'https://unccelearn.org/courses/?language=es','https://unccelearn.org/course/view.php?id=48&page=overview',
'https://elearning.fao.org/','https://elearning.fao.org/course/index.php?lang=es',
'https://app.santanderopenacademy.com/es/course/google-practical-ai-for-marketing','https://app.santanderopenacademy.com/sitemap.xml','https://www.santanderopenacademy.com/sitemap.xml',
'https://www.learningfornature.org/es/catalogue/','https://www.learningfornature.org/es/courses/ecosystem-restoration-part-1',
'https://skillshop.exceedlms.com/student/catalog','https://skillshop.docebosaas.com/','https://academy.openai.com/','https://www.elementsofai.com/es','https://www.kaggle.com/learn',
'https://es.semrush.com/academy/','https://www.semrush.com/academy/courses/','https://skillsbuild.org/es','https://www.futurelearn.com/robots.txt','https://www.open.edu/openlearn/',
'https://www.edx.org/learn/artificial-intelligence/google-google-ai-for-anyone','https://elearning.unep.org/']
for u in P:
    s,f,t=get(u); print('\n=====',u,'| robots',rob(u),'| http',s,'|',f,'| len',len(t))
    if not t: continue
    if t.lstrip()[:1] in '{[':
        try:
            d=json.loads(t); L=d.get('learningPaths',[]); print(len(L))
            ai=[x for x in L if 'artificial-intelligence' in x.get('subjects',[])]
            print('IA',len(ai))
            for x in ai: print(x['title'],x['levels'],x['roles'],x['duration_in_minutes'],x['url'])
        except Exception as e: print('json',e,t[-200:])
        continue
    if '<urlset' in t or '<sitemapindex' in t:
        L=re.findall(r'<loc>\s*(.*?)\s*</loc>',t); print('locs',len(L)); K=[x for x in L if re.search('/es/|curso|course',x)]; print(len(K),K[:60]); continue
    p=v.Ficha(); 
    try: p.feed(t)
    except Exception as e: print(e)
    print('H1',p.titulos[:3],'| META',{k:x[:160] for k,x in p.meta.items() if k in('description','og:title','og:description')})
    print('LD',json.dumps(p.jsonld,ensure_ascii=False)[:500])
    print('TXT',' | '.join(p.partes)[:900])
    h=sorted(set(re.findall(r'href="([^"#]+)"',t))); h=[x for x in h if re.search('course|curso|learn/|training',x)]; print('LINKS',len(h),h[:25])
