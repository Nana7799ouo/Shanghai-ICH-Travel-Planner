import {ref,onBeforeUnmount} from 'vue'
import {api,query} from './api.js'
export function filterQuery(params,selected=''){return {...params,...(selected?{category:selected}:{})}}
export function usePagedResources(path){
 const rows=ref([]),total=ref(0),busy=ref(false),error=ref('');let sequence=0,alive=true
 async function load(params){
  const current=++sequence
  busy.value=true;error.value=''
  try{
   const data=await api(path+query(params))
   if(alive&&current===sequence){
    rows.value=data.list;total.value=data.total
    return data.total>0?'results':'no_results'
   }
  }catch(e){
   if(alive&&current===sequence){rows.value=[];total.value=0;error.value=e.message;return 'error'}
  }finally{if(alive&&current===sequence)busy.value=false}
 }
 onBeforeUnmount(()=>{alive=false;sequence++})
 return {rows,total,busy,error,load}
}
