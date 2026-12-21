"""Read the locked source/target and independent stress layouts without looking at outcomes."""
from evidence4 import *
from atlas import MAPS4,OLD,HELD,EVAL_MAPS,TRAIN_MAPS,RADIUS,catalog,sites,resources
from field_design import register5,FIELD_FACTORS,fieldkeys
from route_layout import register11,keys11

def maps():
    primary=rows('atlas/maps')
    require_equal(primary,list(catalog()),'all principal coordinates')
    stress=rows('field_index/coords')
    extra=rows('route_index/coords')
    require_equal([len(primary),len(stress),len(extra)],[54,600,600],'full coordinate lists')
    register5();register11()
    result={}
    for group in (primary,stress,extra):
        for (k,),q in grouped(group,['profile']).items():
            require_equal([x['site'] for x in q],list(range(6)),'site order')
            coord=[[x['x'],x['y']] for x in q]
            require_equal(coord,sites(k).tolist(),'rendered coordinates')
            capacity,damage=resources(k)
            require_equal([x['capacity'] for x in q],list(capacity),'rendered resources')
            need(all(x['damage']==damage for x in q),'damage')
            need(all(abs(x)+RADIUS<=15 and abs(y)+RADIUS<=12 for x,y in coord),'visible bounds')
            require_equal([[-x,y] for x,y in coord[:3]],coord[3:],'mirror test')
            kind=('training' if k in TRAIN_MAPS else 'held' if k in HELD else 'range' if group is extra else 'stress')
            need(k not in result,'distinct map ids')
            result[k]=dict(kind=kind,sites=coord,capacity=list(capacity),damage=damage,geometry=q[0]['geometry'])
    need(len(result)==209,'all maps')
    for j in range(25):
        for keys in (fieldkeys,keys11):
            need(len({str(result[k]['sites']) for k in keys(j)})==1,'identical geography in resource comparisons')
    require_equal(len({str(t['sites']) for t in result.values()}),54,'six principal plus two sets of 24 geometries')
    return dict(maps=result,training=TRAIN_MAPS,held=HELD,evaluation=EVAL_MAPS,old=OLD,radius=RADIUS,
          stress=[fieldkeys(g) for g in range(25)],pairs=FIELD_FACTORS,ranges=[keys11(g) for g in range(25)])

if __name__=='__main__':
    q=maps()
    print('PASS',len(q['maps']),'configurations',sum(len(z['sites']) for z in q['maps'].values()),'sites')
