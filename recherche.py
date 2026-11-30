import os, json, re, datetime, urllib.request, urllib.parse
from urllib.parse import urlsplit
RULES = {'cpu': {'4500U': 1, '4650U': 1, '1135G7': 1, '1145G7': 1, '1165G7': 1, '1185G7': 1, '5500U': 2, '5600U': 2, '5650U': 2, '5625U': 2, '5700U': 2, '5800U': 2, '5850U': 2, '5825U': 2, '7430U': 2, '7530U': 2, '7730U': 2, '1235U': 2, '1245U': 2, '1255U': 2, '1265U': 2, '1335U': 2, '1345U': 2, '1355U': 2, '1365U': 2, '6600U': 3, '6650U': 3, '6800U': 3, '6850U': 3, '7535U': 3, '7735U': 3, '7640U': 3, '7840U': 3, '8640U': 3, '8840U': 3, '125H': 3, '135H': 3, '155H': 3, '125U': 3, '135U': 3, '155U': 3, '225U': 3, '225H': 3, '235U': 3, '255H': 3}, 'brands': ['lenovo', 'thinkpad', 'thinkbook', 'ideapad', 'hp', 'elitebook', 'probook', 'pavilion', 'dell', 'latitude', 'inspiron', 'acer', 'aspire', 'swift', 'asus', 'vivobook', 'zenbook', 'msi', 'samsung', 'fujitsu', 'lifebook', 'dynabook', 'toshiba', 'huawei', 'honor', 'microsoft', 'surface'], 'sellers': ['back market', 'backmarket', 'afb', 'trade discount', 'trade-discount', 'laptopservice', 'laptop service', 'refurbed', 'rebuy', 'boulanger', 'darty', 'fnac', 'ldlc', 'materiel.net', 'lenovo', 'dell', 'hp', 'acer', 'asus', 'electro dépôt', 'pccomponentes', 'amazon', 'cdiscount', 'rakuten', 'carrefour', 'auchan', 'rue du commerce', 'easy cash', 'cash express', 'pc portable occasion', 'smaaart'], 'models': {'thinkpad t14 gen 1': 280, 'thinkpad t14 gen 2': 330, 'thinkpad t14 gen 3': 410, 'thinkpad x13 gen 2': 340, 'elitebook 840 g8': 300, 'elitebook 845 g8': 330, 'elitebook 830 g8': 290, 'latitude 5420': 280, 'latitude 5430': 350, 'latitude 5440': 500, 'latitude 5320': 270}}
from pathlib import Path


def classify(o):
    t=o['name']+' '+str(o.get('specs',''))
    bad=[]; missing=[]
    if o.get('manual_rejection'): bad.append(o['manual_rejection'])
    if re.search(r'pixels? morts?|écran fissuré|batterie hs|sans chargeur',t,re.I): missing.append('Défaut matériel signalé')
    if re.search(r'\b(?:qwerty|qwertz)\b',t,re.I): missing.append('Clavier non AZERTY')
    if re.search(r'\bRTX\s*[- ]?4050\b',t,re.I): missing.append('Comparer avec les RTX 4060 de prix voisin, selon état et garantie')
    if re.search(r'\b8\s*(?:go|gb)\s*(?:de\s+)?(?:ram|ddr[45])',t,re.I): missing.append('RAM à augmenter')
    if (o.get('price') or 0)>800: bad.append('Hors budget')
    if not o.get('price'): missing.append('Prix inconnu')
    if not re.search(r'\b(?:portable|laptop|legion|loq|nitro|tuf|rog|omen|katana|victus|predator)\b',t,re.I): bad.append('Portable non identifié')
    if not re.search(r'\bRTX\s*[- ]?(?:3060|3070|3080|4050|4060|4070|4080|4090|5050|5060|5070|5080|5090)\b',t,re.I): bad.append('GPU cible non identifié')
    if re.search(r'pour pièces|hors service|écran cassé|rupture de stock|indisponible',t,re.I): bad.append('État ou stock incompatible')
    if not re.search(r'\b(?:16|24|32|48|64)\s*(?:go|gb)\b',t,re.I): missing.append('RAM à confirmer')
    if not re.search(r'512\s*(?:go|gb)|[12]\s*(?:to|tb)|1024\s*(?:go|gb)',t,re.I): missing.append('SSD à confirmer')
    if o.get('size') and not 15<=o['size']<18: bad.append('Taille hors cible')
    missing.append('TGP, prix livré, stock, garantie et état à vérifier')
    return ('archive' if bad else 'piste' if not o.get('price') else 'prometteuse'),bad+missing

def product_price(url):
    # Only public merchant product pages; no login or bypass.
    host=(urlsplit(url).hostname or '').lower()
    allowed=('fnac.com','darty.com','laptopservice.fr','trade-discount.com','afbshop.fr','backmarket.fr','boulanger.com','cdiscount.com','smaaart.fr','bureau-vallee.fr','topbiz.fr','materiel.net','ldlc.com','pccomponentes.fr','rakuten.com','fr.shopping.rakuten.com','leboncoin.fr','easycash.fr','cashconverters.fr')
    if not any(host==d or host.endswith('.'+d) for d in allowed): return 0
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; GamingRadar/1.0)'})
        with urllib.request.urlopen(req,timeout=8) as response:
            html=response.read(1500000).decode('utf-8','replace')
        prices=set()
        def visit(obj):
            if isinstance(obj,list):
                for x in obj: visit(x)
            elif isinstance(obj,dict):
                if obj.get('@type')=='Offer' and obj.get('priceCurrency')=='EUR':
                    if 'OutOfStock' not in str(obj.get('availability','')):
                        try:
                            p=float(str(obj.get('price','')).replace(',','.'))
                            if 0<p<10000: prices.add(p)
                        except ValueError: pass
                for k,v in obj.items():
                    if isinstance(v,(dict,list)): visit(v)
        for block in re.findall(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',html,re.I|re.S):
            try: visit(json.loads(block))
            except (ValueError,TypeError): pass
        return prices.pop() if len(prices)==1 else 0
    except Exception:
        return 0

def main():
    key=os.environ['SERPAPI_KEY']
    now=datetime.datetime.now(datetime.timezone.utc)
    path=Path('gaming-auto.json')
    old=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'offers':[]}
    month=now.strftime('%Y-%m')
    usage=old.get('usage',{})
    count=usage.get('count',0) if usage.get('month')==month else 0
    limit=int(os.getenv('SERPAPI_MONTHLY_LIMIT','240'))
    queries=["PC portable gamer RTX 4060 occasion 500..800 euros","site:leboncoin.fr/ad/ PC portable gamer RTX 4060 500..800 €","PC portable gaming RTX 4050 promotion 500..800 euros","site:leboncoin.fr/ad/ PC portable RTX 3070 4060 450..800 €","PC portable gamer RTX 5060 promotion moins de 800 euros","site:rakuten.com PC portable gamer RTX 4060 500..800 €","PC portable gaming RTX 3060 3070 occasion 400..750 euros","site:easycash.fr PC portable gamer RTX 400..800 €","Lenovo LOQ Legion occasion RTX 500..800 euros","site:backmarket.fr PC portable gamer RTX 500..800 €","Asus TUF Acer Nitro HP Victus occasion RTX 500..800 euros","site:leboncoin.fr/ad/ PC portable gamer RTX 4070 600..800 €"] 
    by_id={(o['name'],o.get('seller','')):o for o in old.get('offers',[])}
    rejected_urls={o.get('url') for o in old.get('offers',[]) if o.get('manual_rejection') and o.get('url')}
    logs=[]; errors=0; success=0
    page_checks=0
    daily_budget=2
    # Six cycles par jour, plafond mensuel conservé.
    for _ in range(min(daily_budget, max(0, limit-count))):
        if count>=limit: break
        engine='google_shopping' if count%2==0 else 'google'
        q=queries[count%len(queries)]
        count+=1
        print(engine,q)
        params=dict(engine=engine,q=q,google_domain='google.fr',gl='fr',hl='fr',api_key=key)
        if engine=='google': params['num']=30
        if engine=='google_shopping': params['tbs']='mr:1,price:1,ppr_max:800'
        try:
            with urllib.request.urlopen('https://serpapi.com/search.json?'+urllib.parse.urlencode(params),timeout=45) as response:
                data=json.load(response)
            field='shopping_results' if engine=='google_shopping' else 'organic_results'
            if data.get('error') or field not in data: raise ValueError('Réponse API indisponible')
        except Exception as exc:
            errors+=1
            logs.append({'engine':engine,'query':q,'error':type(exc).__name__})
            print('Erreur API',type(exc).__name__)
            continue
        success+=1
        for item in data[field]:
            title=item.get('title','')
            url=item.get('link') or item.get('product_link') or ''
            if not title or not url.startswith('https://'): continue
            host=(urlsplit(url).hostname or '').lower()
            if any(host==d or host.endswith('.'+d) for d in ('youtube.com','reddit.com','facebook.com','dealabs.com','lesnumeriques.com','frandroid.com','notebookcheck.net','tomshardware.com','clubic.com')): continue
            if re.search(r'\b(?:test|review|comparatif|guide d.achat|meilleurs pc)\b',title,re.I): continue
            if not re.search(r'\bRTX\s*[- ]?(?:30[6-8]0|40[5-9]0|50[5-9]0)\b',title+' '+str(item.get('snippet','')),re.I): continue
            t=title+' '+str(item.get('snippet',''))+' '+str(item.get('rich_snippet',{}))+' '+str(item.get('extensions',[]))
            price=item.get('extracted_price',0)
            if not isinstance(price,(int,float)) or price<0: price=0
            if item.get('price') and '€' not in str(item['price']): price=0
            if engine=='google' and not price:
                matches=re.findall(r'(?<![\d.,])(\d{2,4})(?:[,.](\d{2}))?\s*€(?:\s*(\d{2})(?!\d))?',t)
                values={int(a)+int(b or c or '0')/100 for a,b,c in matches}
                if len(values)==1 and not re.search(r'à partir de|dès |par mois|mensualité',t,re.I):
                    price=values.pop()
            if price and price>800: continue
            if engine=='google' and re.search(r'/categorie/|/categories/|/search[/?]|/recherche[/?]',url,re.I): continue
            if re.search(r'/blog/|/support/|/manuals/|/liste/|/ck/|/test[s-]?/|\bavis\s*:',url+' '+title,re.I): continue
            if not price and page_checks<12 and re.search(r'\b(?:16|24|32)\s*(?:go|gb)\b',t,re.I) and re.search(r'512\s*(?:go|gb)|[12]\s*(?:to|tb)',t,re.I):
                page_checks+=1
                price=product_price(url)
            seller=item.get('source') or urlsplit(url).hostname or ''
            if not any(x in seller.lower() for x in RULES['sellers']):
                seller=next((x for x in RULES['sellers'] if x.replace(' ','').replace('-','') in (urlsplit(url).hostname or '').replace('-','')),seller)
            size=re.search(r'\b(1[0-9](?:[.,]\d+)?)\s*(?:pouces?|inches?|["″])',t,re.I)
            identity=(title,seller)
            previous=by_id.get(identity,{})
            history=list(previous.get('history',[]))
            if price and (not history or history[-1]['price']!=price or history[-1]['date'][:10]!=now.date().isoformat()):
                history.append({'date':now.isoformat(timespec='minutes'),'price':price})
            o=dict(name=title,seller=seller,price=price or None,size=float(size.group(1).replace(',','.')) if size else 0,condition='Reconditionné' if re.search(r'reconditionn|refurbished',t,re.I) else 'Neuf' if re.search(r'\bneuf\b',t,re.I) else 'À confirmer',specs=t,verified=False,url=url,history=history[-50:],seen=now.isoformat(),first_seen=previous.get('first_seen',now.isoformat()),image=item.get('thumbnail') or previous.get('image',''),origin=engine,note='Prix livré, stock, garantie et état à vérifier chez le vendeur.')
            if previous.get('manual_rejection') or url in rejected_urls: o['manual_rejection']=previous.get('manual_rejection') or 'Annonce déjà écartée manuellement'
            category,reasons=classify(o)
            o.update(category=category,reasons=reasons)
            logs.append({'name':title,'category':category,'reasons':reasons})
            print(category,title,'; '.join(reasons))
            by_id[identity]=o
    for o in by_id.values():
        if not o.get('price') and page_checks<12 and not o.get('manual_rejection') and o.get('category')=='piste':
            page_checks+=1
            p=product_price(o.get('url',''))
            if p:
                o['price']=p
                o.setdefault('history',[]).append({'date':now.isoformat(),'price':p})
        category,reasons=classify(o)
        try:
            if now-datetime.datetime.fromisoformat(o['seen'])>datetime.timedelta(days=3):
                category='archive'; reasons.append('Relevé ancien')
        except (KeyError,ValueError,TypeError):
            category='archive'; reasons.append('Date inconnue')
        o.update(category=category,reasons=reasons)
    old.update(offers=list(by_id.values()),usage={'month':month,'count':count},last_attempt=now.isoformat(),diagnostics=logs,status='partiel' if errors and success else 'erreur' if errors else 'ok' if success else 'quota')
    if success: old['updated']=now.isoformat(timespec='minutes')
    path.write_text(json.dumps(old,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Requêtes réussies',success,'erreurs',errors,'compteur local',count)
    return int(bool(errors))

if __name__=='__main__':
    raise SystemExit(main())
