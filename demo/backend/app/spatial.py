"""Accepted map algorithm: Haversine, bidirectional nearest union, ID tie order.
Derived from the original spatial-final script; does not geocode or alter inputs.
"""
import math
METHOD='haversine_spherical_great_circle'
def distance_m(h,v):
    lon1,lat1=h['geometry']['coordinates'];lon2,lat2=v['geometry']['coordinates']
    p1,p2=math.radians(lat1),math.radians(lat2)
    dp,dl=p2-p1,math.radians(lon2-lon1)
    a=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*6371008.8*math.asin(math.sqrt(min(1.,max(0.,a))))
def nearest_links(hotels,venues):
    if not hotels or not venues:return []
    matrix=[[distance_m(h,v) for v in venues] for h in hotels]
    by_hotel=[sorted(range(len(venues)),key=lambda j:(matrix[i][j],venues[j]['properties']['id'])) for i in range(len(hotels))]
    by_venue=[sorted(range(len(hotels)),key=lambda i:(matrix[i][j],hotels[i]['properties']['id'])) for j in range(len(venues))]
    venue_ranks=[{j:r for r,j in enumerate(order,1)} for order in by_hotel]
    hotel_ranks=[{i:r for r,i in enumerate(order,1)} for order in by_venue]
    pairs={(i,order[0]) for i,order in enumerate(by_hotel)}|{(order[0],j) for j,order in enumerate(by_venue)}
    links=[]
    for i,j in sorted(pairs,key=lambda pair:(hotels[pair[0]]['properties']['id'],venues[pair[1]]['properties']['id'])):
        meters=matrix[i][j]
        if meters==0:continue
        h,v=hotels[i]['properties'],venues[j]['properties']
        props={f'hotel_{k}':h[k] for k in ('id','name','district','precision')}
        props.update({f'venue_{k}':v[k] for k in ('id','name','district','precision')})
        props.update(distance_m=round(meters,1),distance_km=round(meters/1000,4),venue_rank_for_hotel=venue_ranks[i][j],hotel_rank_for_venue=hotel_ranks[j][i],within_3km=meters<=3000,within_5km=meters<=5000,within_10km=meters<=10000,coincident_coordinates=False,distance_method=METHOD,nearest_for_hotel=by_hotel[i][0]==j,nearest_for_venue=by_venue[j][0]==i)
        links.append({'type':'Feature','geometry':{'type':'LineString','coordinates':[hotels[i]['geometry']['coordinates'],venues[j]['geometry']['coordinates']]},'properties':props})
    return links
