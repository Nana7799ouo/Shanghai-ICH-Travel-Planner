import categories from './heritageCategories.json' with {type:'json'}
import {locale} from './i18n.js'
export const heritageCategories=categories
export const categoryLabel=category=>locale.value==='en'?category.name_en:category.name
export function uniqueCategoryIds(ids=[]){return [...new Set(ids)].filter(id=>categories.some(c=>c.id===id))}
export function interestParts(day){
 const ids=uniqueCategoryIds(day.interest_category_ids||[]),custom=[]
 const values=day.interest!=null?String(day.interest).split(/[,，、\n]/):Array.isArray(day.interests)?day.interests:[]
 for(const value of values){const text=String(value).trim();if(!text)continue;const category=categories.find(c=>[c.name,c.name_en].some(name=>name.toLowerCase()===text.toLowerCase()));if(category){if(!ids.includes(category.id))ids.push(category.id)}else if(!custom.includes(text))custom.push(text)}
 return {ids,custom}
}
export function combinedInterests(day){const {ids,custom}=interestParts(day);return [...ids.map(id=>categoryLabel(categories.find(c=>c.id===id))),...custom]}
export function restoreInterests(day){const {ids,custom}=interestParts({...day,interest:undefined});return {interest_category_ids:ids,interest:custom.join('、')}}
