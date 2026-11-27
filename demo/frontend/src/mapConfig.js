export function sameOriginMapConfig(config,origin){
 const page=new URL(origin)
 if(!['http:','https:'].includes(page.protocol))throw new Error('地图页面地址必须为 HTTP(S)')
 const projectUrl=new URL('/map/shanghai.geolibre.json',page.origin).href
 return {...config,project_url:projectUrl,embed_url:'https://web.geolibre.app/?url='+encodeURIComponent(projectUrl)+'&layout=viewer'}
}
