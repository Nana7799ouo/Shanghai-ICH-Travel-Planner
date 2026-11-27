export function resetAdminFilters(params){Object.assign(params,{keywords:'',district:'',category:'',date_range:[],page:1})}
export function adminQuery(kind,params){
 const base={page:params.page,page_size:params.page_size}
 if(kind==='plans'){const range=params.date_range||[];return {...base,...(range[0]?{start_date:range[0]}:{}),...(range[1]?{end_date:range[1]}:{})}}
 return {...base,keywords:params.keywords||'',...(['hotels','venues'].includes(kind)?{district:params.district||''}:{}),...(kind==='venues'?{category:params.category||''}:{})}
}
export function planCreatedTime(value){
 if(value==null||value==='')return '历史记录未记录'
 if(typeof value!=='string'||!/(?:Z|[+-]\d{2}:\d{2})$/i.test(value))return '时间格式不可用'
 const date=new Date(value);if(Number.isNaN(date.valueOf()))return '时间格式不可用'
 const parts=Object.fromEntries(new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).formatToParts(date).map(p=>[p.type,p.value]))
 return `${parts.year}-${parts.month}-${parts.day} ${parts.hour}:${parts.minute}:${parts.second}`
}
