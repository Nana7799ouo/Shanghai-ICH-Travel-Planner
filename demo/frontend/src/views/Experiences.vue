<script setup>
import {computed,ref} from 'vue'
import {useRoute} from 'vue-router'
import {locale,t} from '../i18n'
import {themePlanTemplates,themeStops} from '../themeExperiences'
import {projectScheduleText} from '../visitorInformation.js'
import roastDuckPhoto from '../assets/jin-jiang-tower-roast-duck.jpg'
import butterflyPastriesPhoto from '../assets/park-hotel-butterfly-pastries.jpg'

const route=useRoute()
const qrUnavailable=ref(false)
const themes=[
 {
  id:'jinjiang-table',hotel:themePlanTemplates['jinjiang-table'].hotelId,venueId:'SHV-F7493CCDE0',tone:'table',
  image:{
   src:roastDuckPhoto,alt:['蓝天旋转餐厅的锦江烤鸭二吃','Jin Jiang roast duck served two ways at Blue Heaven'],width:1000,height:666,
   source:'https://www.sohu.com/a/1080740891_421713',credit:['图片来源 · 淘最厨房','Photo · Taozui Kitchen']
  },
  name:themePlanTemplates['jinjiang-table'].name,
  subtitle:['从一桌本帮菜，到汾阳路的海派工艺。','From a Shanghainese lunch to the traditional crafts of Fenyang Road.'],
  hotelName:['上海新锦江大酒店','Jin Jiang Tower, Shanghai'],hotelAddress:['长乐路 161 号','161 Changle Road'],
  description:['新锦江大酒店申报的锦江本帮菜肴传统烹饪技艺已列入黄浦区非遗名录。从酒店餐饮出发，把上海的味觉和手艺放进同一个下午。','The hotel’s Shanghainese cooking techniques are listed as intangible heritage in Huangpu District. Pair a meal at the hotel with an afternoon exploring Shanghai craftsmanship.'],
  stops:themeStops['jinjiang-table'],
  references:[{label:['黄浦区非遗名录','Huangpu heritage register'],url:'https://www.shanghai.gov.cn/cmsres/f9/f93ab44ccfb04af6a4a1e6925ab91df5/597975796a8a1838db2681ba0d13b1d8.pdf'}]
 },
 {
  id:'park-hotel-family',hotel:themePlanTemplates['park-hotel-family'].hotelId,tone:'family',
  image:{
   src:butterflyPastriesPhoto,alt:['国际饭店帆声西饼屋的盘装与袋装蝴蝶酥','Plated and bagged butterfly pastries from Park Hotel Bakery'],width:1200,height:800,
   source:'https://english.shanghai.gov.cn/en-GlobalTasteinShanghai2026-LocalFlavors/20260416/b2c7838bef6944fba895deb8a17e4698.html',
   credit:['图片来源 · 黄浦区供图','Photo · Huangpu District']
  },
  name:themePlanTemplates['park-hotel-family'].name,
  subtitle:['带一份蝴蝶酥，去自然博物馆。','Pick up butterfly pastries and visit the Natural History Museum.'],
  hotelName:['上海国际饭店','Park Hotel Shanghai'],hotelAddress:['南京西路 170 号','170 West Nanjing Road'],
  description:['从上海坐标原点出发，认识国际饭店的点心技艺，再按已订时段前往自然博物馆。两家曾在中国恐龙大展期间开展文创合作。','Start at Shanghai’s historic coordinate origin, discover Park Hotel’s pastry tradition, then head to the museum for your booked time. The two venues previously collaborated during a dinosaur exhibition.'],
  stops:themeStops['park-hotel-family'],
  references:[
   {label:['上海市非遗名录','Shanghai heritage register'],url:'https://www.shanghai.gov.cn/nw26316/20200820/0001-26316_28297.html'},
   {label:['馆店联动记录','Past museum and hotel collaboration'],url:'https://group.sstm.org.cn/article/24334988/32'}
  ]
 }
]
const pick=value=>value[locale.value==='en'?1:0]
const selected=computed(()=>themes.find(item=>item.id===route.query.theme)??themes[0])
const others=computed(()=>themes.filter(item=>item.id!==selected.value.id))
const plannerTarget=computed(()=>({path:'/planner',query:{theme:selected.value.id}}))
const dial=number=>`tel:+86${number.replaceAll('-','').slice(1)}`
</script>

<template>
 <section class="experience-page">
  <header class="experience-header">
   <h1>{{t('上海主题体验')}}</h1>
   <nav :aria-label="t('上海主题体验')">
    <router-link v-for="theme in themes" :key="theme.id" :to="{path:'/experiences',query:{theme:theme.id}}"
      :aria-current="selected.id===theme.id?'page':undefined">{{pick(theme.name)}}</router-link>
   </nav>
  </header>
  <article class="experience-hero" :class="selected.tone">
   <div class="hero-copy">
    <p class="hero-hotel">{{pick(selected.hotelName)}} · {{pick(selected.hotelAddress)}}</p>
    <h2>{{pick(selected.name)}}</h2>
    <p class="hero-subtitle">{{pick(selected.subtitle)}}</p>
    <p>{{pick(selected.description)}}</p>
    <div class="experience-actions">
     <router-link class="experience-cta" :to="plannerTarget">{{pick(['一键导入详细策划','Import into detailed planner'])}} →</router-link>
     <a class="experience-secondary" href="#theme-itinerary">{{t('查看主题路线')}} ↓</a>
    </div>
   </div>
   <img :src="selected.image.src" :alt="pick(selected.image.alt)" :width="selected.image.width" :height="selected.image.height" decoding="async"/>
  </article>

  <section id="theme-itinerary" class="panel experience-itinerary">
   <h2>{{t('主题路线')}}</h2>
   <p class="experience-note">{{t('这是路线样例。餐饮、门票及预约以各自服务方公布的信息为准。')}}</p>
   <ol class="experience-stops">
    <li v-for="stop in selected.stops" :key="stop.id">
     <div class="stop-time">{{pick(stop.when)}}</div>
     <div class="stop-content">
      <h3>{{pick(stop.name)}}</h3>
      <p v-if="stop.detail">{{pick(stop.detail)}}</p>
      <p v-if="stop.admission">{{pick(stop.admission)}}</p>
      <dl v-if="stop.address" class="stop-facts">
       <div><dt>{{pick(['地址','Address'])}}</dt><dd>{{pick(stop.address)}}</dd></div>
       <div><dt>{{pick(['开放时间','Hours'])}}</dt><dd>{{pick(stop.hours)}}</dd></div>
       <div v-if="stop.specialties"><dt>{{pick(['招牌推荐','Specialties'])}}</dt><dd>{{pick(stop.specialties)}}</dd></div>
       <div v-for="phone in stop.phones" :key="phone.number">
        <dt>{{pick(phone.label)}}</dt><dd><a :href="dial(phone.number)">{{phone.number}}</a></dd>
       </div>
      </dl>
      <div v-if="stop.prices" class="stop-pricing">
       <dl>
        <div v-for="price in stop.prices" :key="price[0]">
         <dt>{{pick(price)}}</dt><dd>{{pick(price.slice(2))}}</dd>
        </div>
       </dl>
       <p v-if="stop.priceNote">{{pick(stop.priceNote)}}</p>
      </div>
      <div class="stop-links">
       <a v-for="link in stop.links" :key="link.url" :href="link.url" target="_blank" rel="noopener noreferrer">{{pick(link.label)}} ↗</a>
      </div>
      <div v-if="stop.wechat" class="stop-wechat">
       <a v-if="stop.wechat.image&&!qrUnavailable" :href="stop.wechat.source" target="_blank" rel="noopener noreferrer">
        <img :src="stop.wechat.image" :alt="pick(stop.wechat.label)" width="112" loading="lazy" @error="qrUnavailable=true">
       </a>
       <div>
        <strong>{{pick(stop.wechat.label)}}</strong>
        <p>{{pick(['在微信搜索','Search in WeChat for'])}}「<span lang="zh-CN">{{stop.wechat.name}}</span>」</p>
        <a :href="stop.wechat.source" target="_blank" rel="noopener noreferrer">{{pick(stop.wechat.sourceLabel||['打开馆方页面查看购票码','View the code on the museum website'])}} ↗</a>
       </div>
      </div>
      <div v-if="stop.projects" class="stop-projects">
       <section v-if="stop.bookingRules?.length" class="stop-project">
        <h4>{{pick(['馆内免费展项预约须知','Booking free activities after entry'])}}</h4>
        <p v-for="rule in stop.bookingRules" :key="rule[0]">{{pick(rule)}}</p>
       </section>
       <section v-for="project in stop.projects" :key="project.name[0]" class="stop-project">
        <h4>{{pick(project.name)}}</h4>
        <p>{{pick(project.detail)}}</p>
        <p v-if="project.priceNote" class="project-price">{{pick(project.priceNote)}}</p>
        <p v-if="project.scheduleExample">{{projectScheduleText(project.scheduleExample,locale)}}</p>
        <div class="stop-links">
         <a v-for="phone in project.phones" :key="phone.number" :href="dial(phone.number)">{{pick(phone.label)}} {{phone.number}}</a>
         <a v-for="link in project.links" :key="link.url" :href="link.url" target="_blank" rel="noopener noreferrer">{{pick(link.label)}} ↗</a>
        </div>
       </section>
      </div>
     </div>
    </li>
   </ol>
   <div class="experience-actions">
    <router-link class="experience-cta" :to="plannerTarget">{{pick(['一键导入详细策划','Import into detailed planner'])}} →</router-link>
    <router-link class="experience-secondary" :to="{path:'/quick-trip',query:{hotel_id:selected.hotel,...(selected.venueId?{venue_id:selected.venueId}:{})}}">{{t(selected.venueId?'为主题场馆找时段':'查看这家酒店周边活动')}} →</router-link>
   </div>
   <div class="experience-sources"><a v-for="source in selected.references" :key="source.url" :href="source.url" target="_blank" rel="noopener noreferrer">{{pick(source.label)}} ↗</a><a :href="selected.image.source" target="_blank" rel="noopener noreferrer">{{pick(selected.image.credit)}} ↗</a></div>
  </section>

  <router-link v-for="theme in others" :key="theme.id" class="experience-next panel" :to="{path:'/experiences',query:{theme:theme.id}}">
   <div><strong>{{pick(theme.name)}}</strong><p>{{pick(theme.subtitle)}}</p></div><span aria-hidden="true">→</span>
  </router-link>
 </section>
</template>

<style scoped>
.experience-header{display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:8px 18px;margin-bottom:18px}
.experience-header h1{margin:0}.experience-header nav{display:flex;flex-wrap:wrap;column-gap:16px;row-gap:3px}.experience-header nav a{font-size:13px;padding:7px 0;border-bottom:2px solid transparent}.experience-header nav a[aria-current]{font-weight:600;border-color:#417c65}
.experience-hero{background:#ecede1;color:#243c36;border:1px solid #dae4d6;border-radius:16px;padding:clamp(20px,4vw,45px);display:grid;grid-template-columns:minmax(0,1fr) minmax(230px,.9fr);align-items:center;gap:25px}.experience-hero.family{background:#e8efea}
.experience-hero.family img{object-position:center bottom}
.hero-copy{max-width:640px}.experience-hero img{display:block;width:100%;height:auto;aspect-ratio:16/10;object-fit:cover;border-radius:10px}.hero-copy h2{font-family:Inter,"Microsoft YaHei",sans-serif;font-size:clamp(26px,4.2vw,46px);font-weight:600;line-height:1.2;margin:8px 0}.hero-copy p{font-size:14px;line-height:1.7;margin:8px 0 14px}.hero-copy .hero-hotel{color:#4f675c;font-size:13px;margin:0}.hero-copy .hero-subtitle{font-size:clamp(16px,2vw,22px);color:#285441;font-weight:500}
.experience-actions{display:flex;align-items:center;flex-wrap:wrap;gap:4px 16px}
.experience-secondary{display:inline-flex;align-items:center;min-height:44px;font-size:14px;color:#285441}
.experience-cta{display:inline-flex;align-items:center;padding:8px 14px;background:#26745f;color:white;border-radius:8px;min-height:44px;font-size:14px}
.experience-itinerary{margin-top:19px;scroll-margin-top:90px}
.experience-itinerary>h2{margin:0 0 7px}
.experience-note{font-size:13px;color:#586f62;line-height:1.6}
.experience-stops{list-style:none;padding:0;margin:16px 0}
.experience-stops>li{display:grid;grid-template-columns:100px minmax(0,1fr);gap:8px 16px;border-top:1px solid #e5eae3;padding:18px 0}
.stop-time{font-size:13px;color:#406956;font-weight:600;padding-top:4px}
.stop-content{min-width:0;overflow-wrap:anywhere}
.stop-content h3{margin:0 0 5px;font-size:17px}
.stop-content p{font-size:14px;color:#586f62;line-height:1.65;margin:0 0 6px}
.stop-content a,.experience-sources{font-size:13px}
.stop-facts{display:grid;gap:6px;margin:12px 0;font-size:14px;line-height:1.55}
.stop-facts>div{display:grid;grid-template-columns:minmax(86px,1fr) 3fr;gap:8px}
.stop-facts dt{color:#586f62}
.stop-content dd{margin:0}
.stop-pricing{border:1px solid #e1eae1;background:#f5f8f3;border-radius:8px;padding:10px 12px;margin:12px 0}
.stop-pricing dl{margin:0;display:grid;gap:7px;font-size:14px}
.stop-pricing dl>div{display:flex;justify-content:space-between;gap:8px 18px}
.stop-pricing dd{color:#285441;font-weight:600;text-align:right;white-space:nowrap}
.stop-pricing p{margin:8px 0 0;font-size:13px}
.stop-links{display:flex;flex-wrap:wrap;gap:2px 16px;align-items:center}
.stop-links a{display:inline-flex;align-items:center;min-height:34px}
.stop-wechat{display:flex;flex-wrap:wrap;align-items:center;gap:12px;margin-top:10px;font-size:14px}
.stop-wechat img{display:block;width:112px;height:auto;max-width:100%}
.stop-wechat p{margin:3px 0;font-size:13px}
.stop-projects{display:grid;gap:8px;margin-top:12px}
.stop-project{border-left:2px solid #c6d9cb;padding:8px 12px;background:#f7f9f5;border-radius:0 8px 8px 0}
.stop-project h4{margin:0 0 4px;font-size:14px}
.stop-project p{font-size:13px}
.stop-project .project-price{color:#285441;font-weight:600}
.experience-sources{display:flex;flex-wrap:wrap;gap:6px 15px;margin-top:13px}
.experience-next{margin-top:16px;display:flex;align-items:center;justify-content:space-between;gap:12px}.experience-next p{color:#647a6c;margin:6px 0 0;font-size:13px}.experience-next span{font-size:22px}
@media(max-width:690px){.experience-hero{grid-template-columns:1fr;gap:14px}.experience-hero img{aspect-ratio:16/9;max-height:280px}.experience-stops>li{grid-template-columns:1fr;gap:4px}.experience-header nav a,.stop-links a{min-height:42px;display:inline-flex;align-items:center}}
</style>
