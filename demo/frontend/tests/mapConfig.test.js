import assert from 'node:assert/strict'
import {sameOriginMapConfig} from '../src/mapConfig.js'
const input={project_url:'http://127.0.0.1:18780/arbitrary',embed_url:'https://untrusted.example/map',layers:['酒店原始点','场馆原始点','酒店—场馆最近邻连线'],counts:{hotels:234,venues:130,links:287}}
for(const origin of ['http://127.0.0.1:5174','https://shared-demo.trycloudflare.com']){
 const result=sameOriginMapConfig(input,origin)
 assert.equal(result.project_url,origin+'/map/shanghai.geolibre.json')
 const embed=new URL(result.embed_url)
 assert.equal(embed.origin,'https://web.geolibre.app')
 assert.equal(embed.searchParams.get('url'),result.project_url)
 assert.equal(embed.searchParams.get('layout'),'viewer')
 assert.deepEqual(result.layers,input.layers)
 assert.deepEqual(result.counts,input.counts)
 if(origin.startsWith('https:')){assert(!result.embed_url.includes('127.0.0.1'));assert(!result.embed_url.includes('localhost'))}
}
assert.throws(()=>sameOriginMapConfig(input,'file:///tmp/example'))
assert.equal(input.project_url,'http://127.0.0.1:18780/arbitrary')
console.log('Same-origin map checks passed: localhost proxy, public HTTPS origin, trusted fixed path and GeoLibre viewer.')
