import sys,re,json
sys.path.insert(0,'scripts')
import verificar_cursos as v
import proponer_cursos as p
xml=p.bajar('https://www.edx.org/sitemap.xml')
L=sorted(set(re.findall(r'<loc>\s*(.*?)\s*</loc>',xml)))
K=r'(?:^|-)(marketing|mercadotecnia|social-media|redes-sociales|branding|brands?|marca|seo|advertising|publicidad|consumidor|consumer|storytelling|sostenib\w*|sustentab\w*|sustainab\w*|circular|climate|cambio-climatico|climatico|esg|inteligencia-artificial|generative|generativa|chatgpt|ecommerce|e-commerce|comercio-electronico|transformacion-digital|digital-transformation|ai-for|ai-in|ai-strategy)(?:-|$)'
C=[u for u in L if re.search(r'\.org/learn/[^/]+/[^/]+$',u) and re.search(K,u.split('/')[-1]) and not re.search('/codesignal|certificate',u)]
print('##EDX cand',len(C))
ES=re.compile(r'\b(el|los|las|una|para|con|del|curso|aprende|como)\b'); 
for u in C[:560]:
    f,fi,e=p.pagina(u,'edx.org')
    if e: print('ERR',e,u); continue
    c=[d for d in v.objetos(f.jsonld) if v.es_curso(d) and 'isAccessibleForFree' in d]
    if not c: print('SIN',u); continue
    c=c[0]; t=v.texto(' '.join(f.partes[:220]))
    if not c['isAccessibleForFree'] or v.hay(t,v.ARCHIVADO) or v.hay(t,v.CERRADO): print('X',u); continue
    d=v.texto(v.limpiar(re.sub('<.*?>',' ',c.get('description') or '')))
    es=len(ES.findall(d))>=3
    print('E|','ES' if es else 'EN','|',p.tema_de(c['name'],d,p.TEMAS),'|',c.get('educationalLevel'),'|',c.get('timeRequired'),'|',[o.get('price') for o in c.get('offers',[]) if o.get('price')],'|',v.nombre(c.get('provider')),'|',c.get('name'),'|',c.get('totalHistoricalEnrollment'))
