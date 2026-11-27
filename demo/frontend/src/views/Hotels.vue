<script setup>
import {computed,defineAsyncComponent,nextTick,reactive,ref,watch} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {date,nextDay,tomorrow} from '../api'
import {beginOperation,elapsed,track} from '../analytics.js'
import {t} from '../i18n'
import {resourceRecordText,useResourceTexts} from '../resourceI18n.js'
import {filterHotelOptions,hotelDistrictOptions,matchesResource,useResourceOptions} from '../resourceOptions.js'
import {HOTEL_CLASS_LABELS,hotelClass,hotelMapPoint,hotelStayError,hotelsByVenue} from '../hotelSearch.js'
import AppIcon from '../components/AppIcon.vue'
import HotelAdultsInput from '../components/HotelAdultsInput.vue'
import HotelSearchCard from '../components/HotelSearchCard.vue'
import PriceDialog from '../components/PriceDialog.vue'
import {useMediaQuery} from '../useMediaQuery.js'

const CultureMap=defineAsyncComponent(()=>import('../components/CultureMap.vue'))
const route=useRoute(),router=useRouter()
const isMobile=useMediaQuery('(max-width:900px)')
const mobileView=ref('list')
const checkIn=tomorrow()
const stay=reactive({check_in:checkIn,check_out:nextDay(checkIn),adults:2})
const today=date(new Date())
const stayError=computed(()=>hotelStayError(stay,today))
const checkoutMin=computed(()=>stay.check_in?nextDay(stay.check_in):undefined)
const disableCheckIn=value=>date(value)<today
const disableCheckOut=value=>date(value)<(checkoutMin.value||today)
function updateCheckIn(){
  if(checkoutMin.value&&(!stay.check_out||stay.check_out<checkoutMin.value))stay.check_out=checkoutMin.value
}

const {rows:hotels,busy,error,load}=useResourceOptions('/hotels')
const {rows:venues,busy:venuesBusy,error:venuesError}=useResourceOptions('/venues')
const mapVenues=computed(()=>venues.value.filter(hotelMapPoint))
const districts=computed(()=>hotelDistrictOptions(hotels.value))
const district=ref(''),keywords=ref(''),appliedKeywords=ref(''),venueQuery=ref('')
const classFilter=ref('')
const venueId=computed(()=>typeof route.query.venue_id==='string'?route.query.venue_id:'')
const venue=computed(()=>mapVenues.value.find(row=>row.id===venueId.value))
const venueLoading=computed(()=>!!venueId.value&&venuesBusy.value)
const visibleVenues=computed(()=>mapVenues.value.filter(row=>matchesResource(row,venueQuery.value,{address:true})||
  Boolean(venueQuery.value.trim()&&row.description?.includes(venueQuery.value.trim()))))
const searchedHotels=computed(()=>filterHotelOptions(hotels.value,district.value,appliedKeywords.value))
const matches=computed(()=>hotelsByVenue(classFilter.value
  ? searchedHotels.value.filter(hotel=>hotelClass(hotel)===classFilter.value)
  : searchedHotels.value,venue.value))
const pageSize=6
const page=ref(1)
const visibleHotels=computed(()=>matches.value.slice((page.value-1)*pageSize,page.value*pageSize))
const selectedId=ref('')
const selected=computed(()=>matches.value.find(row=>row.id===selectedId.value))
const mapFocus=ref(null)
const resultCards=ref(null),mapCard=ref(null)
const quoteHotel=ref(null),priceOpen=ref(false)
const {failed:translationFailed}=useResourceTexts(()=>visibleHotels.value.flatMap(({name,address})=>[name,address]))

function resetResults(){
  page.value=1
  selectedId.value=''
  mapFocus.value=null
}
function search(){
  const operation=beginOperation('catalogue_filtered','hotels')
  appliedKeywords.value=keywords.value.trim()
  resetResults()
  track('catalogue_filter_result','hotels',{outcome:matches.value.length?'results':'no_results',duration_ms:elapsed(operation)},operation)
}
function selectDistrict(value){
  district.value=value
  resetResults()
}
function selectVenue(id){
  venueQuery.value=''
  const query={...route.query}
  if(id)query.venue_id=id
  else delete query.venue_id
  void router.replace({query,hash:route.hash})
}
function showMap(){
  mobileView.value='map'
  track('hotel_map_opened','hotels')
}
function locate(hotel){
  selectedId.value=hotel.id
  mapFocus.value={longitude:hotel.longitude,latitude:hotel.latitude}
  if(isMobile.value)showMap()
}
async function pickHotel(id){
  const index=matches.value.findIndex(row=>row.id===id)
  if(index<0)return
  selectedId.value=id
  page.value=Math.floor(index/pageSize)+1
  await nextTick()
  const target=isMobile.value?mapCard.value:resultCards.value?.querySelector('.is-selected')
  target?.scrollIntoView({block:'nearest',behavior:'smooth'})
}
function pickVenue(id){
  if(!mapVenues.value.some(row=>row.id===id))return
  selectVenue(id)
  if(isMobile.value)mobileView.value='list'
}
function openPrices(hotel){
  if(stayError.value)return
  quoteHotel.value=hotel
  priceOpen.value=true
  track('hotel_price_opened','hotels')
}
watch(venueId,resetResults)
watch(classFilter,resetResults)
watch(matches,rows=>{if(!rows.some(row=>row.id===selectedId.value))selectedId.value=''})
</script>

<template>
  <header class="hotel-heading">
    <h1>{{t('选择旅途中的落脚点')}}</h1>
    <p class="intro">{{t('按区域寻找酒店，在地图中连接住宿与文化场馆。')}}</p>
  </header>
  <section class="panel hotel-filters">
    <el-form label-position="top" @submit.prevent="search">
      <div class="hotel-search">
        <el-form-item :label="t('目的地')" class="city"><span class="city-name"><AppIcon name="pin"/>{{t('上海')}}</span></el-form-item>
        <el-form-item :label="t('入住日期')">
          <el-date-picker v-model="stay.check_in" value-format="YYYY-MM-DD" :clearable="false"
            :disabled-date="disableCheckIn" @change="updateCheckIn"/>
        </el-form-item>
        <el-form-item :label="t('退房日期')">
          <el-date-picker v-model="stay.check_out" value-format="YYYY-MM-DD" :clearable="false"
            :disabled-date="disableCheckOut"/>
        </el-form-item>
        <el-form-item :label="t('同行成人总人数')" class="guest-field">
          <HotelAdultsInput v-model="stay.adults"/>
        </el-form-item>
        <el-form-item :label="t('酒店或地址')" class="keyword-field">
          <el-input v-model="keywords" clearable :placeholder="t('搜索酒店名称或地址')" @clear="search"/>
        </el-form-item>
        <el-button native-type="submit" type="primary" class="hotel-search-button">{{t('搜索酒店')}}</el-button>
      </div>
      <el-form-item :label="t('按非遗场馆找酒店')" class="hotel-refine">
        <el-select :model-value="venue?.id||''" filterable clearable :loading="venuesBusy" :filter-method="value=>venueQuery=value"
          :aria-label="t('按非遗场馆找酒店')" :placeholder="t('搜索或从地图选择场馆')"
          @visible-change="value=>{if(!value)venueQuery=''}" @change="selectVenue">
          <el-option v-for="row in visibleVenues" :key="row.id" :label="resourceRecordText(row,'name')" :value="row.id"/>
        </el-select>
      </el-form-item>
    </el-form>
    <span class="district-label" id="hotel-district-label">{{t('区域')}}</span>
    <div class="districts" role="group" aria-labelledby="hotel-district-label">
      <button type="button" :aria-pressed="!district" @click="selectDistrict('')">{{t('全部区域')}}</button>
      <button v-for="item in districts" :key="item.id" type="button" :aria-pressed="district===item.id" @click="selectDistrict(item.id)">
        {{t(item.id)}} <span>{{item.count}}</span>
      </button>
    </div>
    <div class="hotel-classes">
      <span id="hotel-class-label">{{t('星级（锦江分类）')}}</span>
      <div class="districts" role="group" aria-labelledby="hotel-class-label">
        <button type="button" :aria-pressed="!classFilter" @click="classFilter=''">{{t('全部星级')}}</button>
        <button v-for="label in HOTEL_CLASS_LABELS" :key="label" type="button"
          :aria-pressed="classFilter===label" @click="classFilter=label">{{t(label)}}</button>
      </div>
    </div>
    <p v-if="stayError" role="alert" class="filter-message">{{t(stayError)}}</p>
    <p v-if="venuesError" role="status" class="filter-message">{{t('场馆列表暂不可用')}} · {{t(venuesError)}}</p>
    <p v-else-if="venueId&&!venueLoading&&!venue" role="status" class="filter-message">{{t('所选场馆的位置暂不可用，可重新选择场馆。')}}</p>
  </section>

  <div class="hotel-view-switch" role="group" :aria-label="t('切换酒店视图')">
    <button type="button" :aria-pressed="mobileView==='list'" @click="mobileView='list'"><AppIcon name="list"/>{{t('列表视图')}}</button>
    <button type="button" :aria-pressed="mobileView==='map'" @click="showMap"><AppIcon name="map"/>{{t('地图视图')}}</button>
  </div>

  <div class="hotel-grid" :class="{'map-view':mobileView==='map'}">
    <section class="panel hotel-list">
      <div class="result-heading"><h2>{{t(district||'全部区域')}}</h2><span class="muted">{{t('共')}} {{matches.length}} {{t('家酒店')}}</span></div>
      <p class="muted venue-sort">{{t('日期和人数用于查询所选酒店的房型与报价。')}}</p>
      <p v-if="venue" class="muted venue-sort">{{t('按距「{venue}」的直线距离排序',{venue:resourceRecordText(venue,'name')})}}</p>
      <el-alert v-if="translationFailed" :title="t('资源翻译暂不可用，已保留原文。')" type="warning" :closable="false"/>
      <el-alert v-if="error" :title="t(error)" type="error" :closable="false"/>
      <el-button v-if="error" @click="load(true)">{{t('重新加载')}}</el-button>
      <div ref="resultCards" v-loading="busy||venueLoading" class="result-cards">
        <HotelSearchCard v-for="hotel in visibleHotels" :key="hotel.id" :hotel="hotel" :stay="stay" :invalid="!!stayError"
          :selected="hotel.id===selectedId" show-map-action @location="locate(hotel)" @prices="openPrices(hotel)"/>
        <el-empty v-if="!busy&&!matches.length&&!error" :description="t('没有找到符合条件的酒店')"/>
      </div>
      <el-pagination v-if="matches.length>pageSize" v-model:current-page="page" :page-size="pageSize" :total="matches.length"
        layout="prev, pager, next" :pager-count="5"/>
    </section>

    <CultureMap v-if="!isMobile||mobileView==='map'" :hotels="matches" :venues="mapVenues" :anchor="venue" :focus="mapFocus"
      @hotel="pickHotel" @nearby="pickVenue">
      <div v-if="selected&&isMobile" ref="mapCard" class="mobile-map-card">
        <HotelSearchCard :hotel="selected" :stay="stay" :invalid="!!stayError" selected @prices="openPrices(selected)"/>
      </div>
    </CultureMap>
  </div>
  <PriceDialog v-model="priceOpen" :hotel="quoteHotel" :stay="stay"/>
</template>

<style scoped>
.hotel-filters{padding:20px 24px;margin-bottom:22px}
.hotel-search{display:grid;grid-template-columns:minmax(66px,.6fr) repeat(2,minmax(128px,1fr)) minmax(128px,.95fr) minmax(155px,1.4fr) auto;align-items:end;gap:12px}
.hotel-search>.el-form-item{min-width:0;margin-bottom:0}
.hotel-search :deep(.el-input-number),.hotel-refine :deep(.el-select){width:100%}
.hotel-filters :deep(input),.hotel-filters :deep(button),.hotel-list :deep(.el-pagination button){font-family:inherit}
.city-name{display:flex;align-items:center;gap:6px;font-weight:600}
.city-name svg{width:16px;height:16px;color:var(--el-color-primary);flex:none}
.hotel-refine{max-width:330px;margin:16px 0}
.districts{display:flex;flex-wrap:wrap;gap:8px}
.districts button{font:inherit;font-size:12px;border:1px solid transparent;border-radius:20px;background:#f3f6f1;color:#64776a;padding:7px 13px;cursor:pointer}
.districts button[aria-pressed=true]{color:#226a51;background:#e6f0e6;border-color:#aac7ad;font-weight:600}
.districts button:focus-visible{outline:2px solid var(--el-color-primary);outline-offset:2px}
.districts span{font-size:10px;opacity:.7}
.district-label{display:none}
.hotel-classes{display:flex;align-items:center;flex-wrap:wrap;gap:8px 14px;margin-top:14px}
.hotel-classes>span{font-size:13px;font-weight:500;color:#445c50}
.filter-message{margin:10px 0 0;font-size:13px;color:var(--el-color-warning-dark-2)}
.hotel-grid{display:grid;grid-template-columns:minmax(0,40fr) minmax(0,60fr);gap:22px}
.hotel-list{padding:22px;min-width:0}
.result-heading{display:flex;align-items:center;justify-content:space-between;gap:10px}
.result-heading h2{margin:0;font-size:16px}
.venue-sort{margin:8px 0 0;font-size:13px}
.result-cards{min-height:220px;margin:0 0 12px}
.mobile-map-card{margin:12px 0 0}
.hotel-view-switch{display:none}
@media(max-width:1100px){.hotel-search{grid-template-columns:repeat(3,minmax(0,1fr))}.hotel-search-button{justify-self:start}}
@media(max-width:900px){
  .hotel-heading{margin-bottom:16px}
  .hotel-heading h1{margin:0;font-size:24px;line-height:1.3}
  .hotel-heading .intro{margin:7px 0 0;line-height:1.6}
  .hotel-grid{grid-template-columns:minmax(0,1fr)}
  .hotel-filters{padding:16px;margin-bottom:14px}
  .hotel-search{gap:12px}
  .hotel-filters :deep(.el-form-item__label){margin-bottom:6px!important;line-height:1.4!important;color:#445c50}
  .hotel-search :deep(.el-input__wrapper),.hotel-refine :deep(.el-select__wrapper){min-height:46px;border-radius:8px}
  .hotel-search :deep(.el-date-editor.el-input){height:46px}
  .hotel-search :deep(.el-date-editor .el-input__wrapper){padding-inline:8px}
  .hotel-search :deep(.el-date-editor .el-input__prefix-inner > :last-child){margin-right:4px}
  .city-name{width:100%;min-height:46px;padding:0 10px;background:#f6f8f4;border:1px solid #e2e9e0;border-radius:8px}
  .hotel-refine{max-width:none;margin:14px 0;padding-bottom:14px;border-bottom:1px solid #e8eee6}
  .hotel-list{padding:16px}
  .venue-sort{margin-top:5px;line-height:1.6}
  .hotel-view-switch{display:flex;gap:4px;padding:4px;margin-bottom:14px;border:1px solid #dfe6dc;background:#eaf0e7;border-radius:12px}
  .hotel-view-switch button{display:flex;align-items:center;justify-content:center;gap:8px;flex:1;min-height:44px;border:0;border-radius:8px;background:transparent;color:#6a7e70;font:inherit;font-size:13px;cursor:pointer}
  .hotel-view-switch button[aria-pressed=true]{background:#fffefb;color:#24644e;box-shadow:0 2px 8px #264a3c12}
  .hotel-grid.map-view .hotel-list{display:none}
  .district-label{display:block;margin-bottom:3px;font-size:13px;font-weight:500;color:#445c50}
  .districts{flex-wrap:nowrap;overflow-x:auto;max-width:100%;padding:3px 2px;scrollbar-width:none}
  .districts::-webkit-scrollbar{display:none}
  .districts button{flex:none;min-height:42px;padding:8px 12px}
  .hotel-classes{display:grid;gap:3px;margin-top:9px}
}
@media(max-width:560px){
  .hotel-search{grid-template-columns:repeat(2,minmax(0,1fr))}
  .city{grid-row:1;grid-column:1}
  .guest-field{grid-row:1;grid-column:2}
  .keyword-field{grid-column:1/-1}
  .hotel-search-button{min-height:46px;justify-self:stretch;grid-column:1/-1}
}
</style>
