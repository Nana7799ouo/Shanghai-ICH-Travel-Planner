<script setup>
import {computed,onBeforeUnmount,onMounted,ref} from 'vue'
import {t} from '../i18n'
import {track} from '../analytics.js'
import LanguageSwitcher from '../components/LanguageSwitcher.vue'
import logoSquare from '../assets/brand/shanghai-heritage-square.png'
const selected=ref(0)
const journeyButton=ref(null)
let buttonObserver
onMounted(()=>{
 const element=journeyButton.value?.$el
 if(!element||!window.IntersectionObserver)return
 buttonObserver=new IntersectionObserver(([entry])=>{
  if(entry.intersectionRatio<0.5)return
  track('landing_cta_exposed','landing')
  buttonObserver.disconnect()
 },{threshold:0.5})
 buttonObserver.observe(element)
})
onBeforeUnmount(()=>buttonObserver?.disconnect())
function startJourney(){
 track('landing_cta_exposed','landing')
 track('landing_cta_clicked','landing',{target:'planner'})
}
function selectTheme(index){
 selected.value=index
 track('landing_theme_selected','landing')
}
const themes=[
 {name:'传统技艺',title:'一件器物背后的手艺',description:'查找传统技艺相关场馆，向文化向导了解工艺背景。'},
 {name:'传统美术',title:'从笔墨里读上海',description:'查找传统美术相关场馆，了解作品与技法的文化背景。'},
 {name:'戏曲故事',title:'听见一座城市的声音',description:'查找戏曲相关场馆，了解剧种与表演传统。'},
]
const theme=computed(()=>themes[selected.value])
const features=[
 {number:'01',title:'发现去处',text:'浏览上海非遗场馆，结合酒店位置，在地图中寻找文化目的地。',icon:'◎'},
 {number:'02',title:'读懂技艺',text:'向文化向导提问，结合有来源的资料了解技艺与故事。',icon:'文'},
 {number:'03',title:'安排旅程',text:'组合兴趣、日期与出行条件，生成方案，再按自己的节奏调整。',icon:'↗'},
]
const steps=[
 {title:'选择酒店与日期',text:'从住宿位置出发，设置入住与活动日期。'},
 {title:'告诉我们你的偏好',text:'选择文化兴趣，设置每天的时间和出行方式。'},
 {title:'查看并调整方案',text:'阅读行程、文化介绍与来源，核对后保存策划书。'},
]
</script>

<template>
<div class="landing">
  <a class="landing-skip" href="#landing-content">{{t('跳到正文')}}</a>
  <header class="landing-header">
    <router-link class="landing-brand" to="/" :aria-label="t('沪上非遗')">
      <span class="landing-logo-frame"><img class="landing-logo" :src="logoSquare" :alt="t('沪上非遗')" width="1080" height="1080"></span>
      <span class="landing-brand-copy">{{t('文化探索与旅行策划')}}<small>{{t('上海 · 非遗 · 城市漫游')}}</small></span>
    </router-link>
    <LanguageSwitcher/>
  </header>
  <main id="landing-content" class="landing-main" tabindex="-1">
    <section class="hero" aria-labelledby="hero-title">
      <div class="hero-copy">
        <p class="overline"><span></span>{{t('上海 · 非遗 · 城市漫游')}}</p>
        <h1 id="hero-title">{{t('从一间酒店出发，')}}<br><em>{{t('遇见上海的非遗。')}}</em></h1>
        <p class="hero-problem">{{t('想体验非遗，却总在找场馆、查资料、拼行程？')}}</p>
        <p class="hero-description">{{t('发现非遗场馆、读懂文化故事，按你的兴趣与时间规划旅程。')}}</p>
        <router-link ref="journeyButton" class="journey-cta" to="/planner" @click="startJourney">{{t('开始规划我的文化之旅')}}<span aria-hidden="true">↗</span></router-link>
        <p class="cta-note">{{t('登录后选择酒店与日期，开始定制。')}}</p>
        <router-link to="/experiences">{{t('上海主题体验')}} →</router-link>
      </div>
      <figure class="hero-art">
        <div class="art-orbit orbit-one" aria-hidden="true"></div><div class="art-orbit orbit-two" aria-hidden="true"></div>
        <div class="art-caption"><span>SHANGHAI / 上海</span><span>31° N · 121° E</span></div>
        <div class="craft-frame"><img src="/category-images/crafts.jpg" :alt="t('茶具意象图')" width="400" height="267" fetchpriority="high"><span class="photo-stamp" aria-hidden="true">寻<br>艺</span></div>
        <div class="art-title"><span>01 / CULTURE IN THE CITY</span><h2>{{t('在城市里，遇见传承。')}}</h2><p>{{t('从一门技艺，看见另一面上海。')}}</p></div>
        <div class="art-ticket" aria-hidden="true"><span>沪</span><i></i><span>文</span><i></i><span>旅</span></div>
        <figcaption>{{t('类别意象图，非场馆实景')}}</figcaption>
      </figure>
    </section>

    <section class="connections" aria-labelledby="connections-title">
      <div class="section-heading"><p class="overline">{{t('一段旅程，三种连接')}}</p><h2 id="connections-title">{{t('文化有出处，旅行有自己的节奏。')}}</h2></div>
      <div class="connection-grid"><article v-for="item in features" :key="item.number"><div class="feature-top"><span>{{item.number}}</span><span class="feature-icon" aria-hidden="true">{{item.icon}}</span></div><h3>{{t(item.title)}}</h3><p>{{t(item.text)}}</p></article></div>
    </section>

    <section class="sample-section" aria-labelledby="sample-title">
      <div class="sample-intro"><p class="overline">{{t('先看看，一段文化旅行怎样开始')}}</p><h2 id="sample-title">{{t('从你的兴趣出发')}}</h2><p>{{t('选一个主题，预览你可以如何使用产品。')}}</p>
        <div class="theme-options" role="group" :aria-label="t('文化兴趣示例')"><button v-for="(item,index) in themes" :key="item.name" type="button" :aria-pressed="selected===index" :class="{selected:selected===index}" @click="selectTheme(index)">{{t(item.name)}}<span aria-hidden="true">↗</span></button></div>
        <small>{{t('实际推荐取决于酒店、偏好与可取得的场馆资料。')}}</small>
      </div>
      <div class="sample-paper" aria-live="polite" aria-atomic="true"><div class="paper-header"><span>{{t('沪上非遗')}}</span><span>TRAVEL NOTES / 01</span></div><p class="sample-label">{{t('交互示例 · 非实时生成的行程')}}</p><h3>{{t(theme.title)}}</h3><ol class="sample-route"><li><span class="route-dot"></span><small>{{t('你的出发点')}}</small><strong>{{t('住宿酒店 · 可用的半天')}}</strong></li><li><span class="route-dot"></span><small>{{t('发现去处')}} / {{t('读懂技艺')}}</small><p>{{t(theme.description)}}</p></li><li><span class="route-dot"></span><small>{{t('安排旅程')}}</small><p>{{t('把感兴趣的场馆纳入计划，结合时间与交通条件调整安排。')}}</p></li></ol><div class="paper-foot"><span aria-hidden="true">↳</span>{{t('查看资料来源，出发前核对开放与预约。')}}</div></div>
    </section>

    <section class="how-section" aria-labelledby="how-title"><p class="overline">HOW IT WORKS</p><h2 id="how-title">{{t('只需三步，把灵感变成计划')}}</h2><ol class="how-steps"><li v-for="(step,index) in steps" :key="step.title"><span class="step-number">0{{index+1}}</span><div><h3>{{t(step.title)}}</h3><p>{{t(step.text)}}</p></div></li></ol></section>

    <section class="about-section" aria-labelledby="about-title"><div><p class="overline">{{t('关于我们')}}</p><h2 id="about-title">{{t('让文化探索，更容易开始。')}}</h2></div><div><p>{{t('我们是一支西交利物浦大学课程项目团队，围绕酒店与文旅场景构建「沪上非遗」。')}}</p><p>{{t('我们将公开场馆资料、文化知识与 AI 策划连接起来，让更多人从日常旅行走近非遗。')}}</p><span class="prototype-label">{{t('课程原型 · 上海试点')}}</span></div></section>
  </main>
  <footer class="landing-footer"><span>{{t('沪上非遗')}} <span aria-hidden="true">/</span> SHANGHAI HERITAGE</span><details><summary>{{t('图片来源与说明')}}</summary><p>{{t('茶具意象图')}}: <a href="https://www.pexels.com/photo/traditional-teapot-and-cups-with-patterns-14872561/" target="_blank" rel="noopener noreferrer">Nguyen Huy / Pexels</a> · <a href="https://www.pexels.com/license/" target="_blank" rel="noopener noreferrer">Pexels License</a></p><p>{{t('图片仅用于表达文化主题，不代表场馆当前提供的服务。')}}</p></details></footer>
</div>
</template>

<style scoped>
.landing{--ink:#234d40;--rust:#a65037;--paper:#f7f5ee;background:var(--paper);color:var(--ink);font-family:Inter,"Microsoft YaHei",sans-serif;overflow-wrap:anywhere}.landing-header,.landing-main,.landing-footer{max-width:1440px;margin:auto}.landing-header{min-height:126px;padding:10px 6%;display:flex;align-items:center;justify-content:space-between;gap:24px;border-bottom:1px solid #284b3a1c}.landing-brand{display:flex;align-items:center;gap:16px;min-width:0;color:var(--ink)}.landing-logo-frame{position:relative;display:block;flex:0 0 88px;height:100px}.landing-logo{position:absolute;display:block;width:176px;height:176px;max-width:none;left:-44px;top:-39px;object-fit:contain}.landing-brand-copy{max-width:320px;font-weight:500;font-size:18px;line-height:1.45}.landing-brand small{display:block;font-size:9px;letter-spacing:1.5px;margin-top:8px;font-weight:500;line-height:1.6}.landing-header :deep(.language-switcher){flex-shrink:0}.landing-main{padding:0 6%}.landing-skip{position:fixed;top:-100px;left:15px;z-index:1000;background:#fff;padding:12px}.landing-skip:focus{top:10px}.hero{display:grid;grid-template-columns:1.05fr 1fr;gap:6%;align-items:center;min-height:710px;padding:65px 0 80px}.overline{font-size:11px;letter-spacing:2px;line-height:1.7;font-weight:600;margin:0 0 24px}.hero-copy .overline{display:flex;align-items:center;gap:10px}.overline>span{width:6px;height:6px;border-radius:50%;background:var(--rust)}.hero h1{font-family:Georgia,"Noto Serif SC","Songti SC",SimSun,serif;font-size:clamp(38px,3.7vw,62px);line-height:1.35;font-weight:500;letter-spacing:-1.5px;margin:0 0 28px}.hero h1 em{font-style:normal;color:var(--rust)}.hero-problem{font-size:15px;line-height:1.9;margin:0 0 8px;max-width:440px}.hero-description{font-size:14px;line-height:1.9;color:#69796d;max-width:425px;margin:0 0 30px}.journey-cta{display:inline-flex;align-items:center;justify-content:space-between;gap:32px;background:var(--ink);color:#fffaf0;padding:18px 24px;border-radius:3px;min-height:58px;font-size:14px;line-height:1.5;box-shadow:0 6px 18px #234d4012;transition:background .2s,transform .2s}.journey-cta:hover{background:#326750;transform:translateY(-2px)}.journey-cta>span{font-size:23px}.cta-note{font-size:11px;color:#738175;margin:13px 0 0;line-height:1.8}.hero-art{margin:0;min-height:530px;position:relative;background:#dce3d3;border:1px solid #33513e24;padding:25px 32px 26px;overflow:hidden;border-radius:220px 220px 6px 6px}.art-caption{display:flex;justify-content:space-between;font-size:9px;letter-spacing:1.3px;color:#516447;margin:57px 0 22px;position:relative;z-index:1}.craft-frame{position:relative;z-index:1;transform:rotate(-5deg);padding:10px;background:#fdfbf3;width:88%;margin:0 auto 35px;box-shadow:0 14px 28px #1b362e26}.craft-frame img{display:block;width:100%;height:auto;aspect-ratio:1.5;object-fit:cover}.photo-stamp{position:absolute;right:-18px;bottom:-18px;background:var(--rust);color:#faf3dc;border:3px solid #eddfc4;outline:1px solid var(--rust);font-family:serif;font-size:22px;padding:6px 9px;line-height:1.1;transform:rotate(9deg)}.art-title{position:relative;z-index:1}.art-title>span{font-size:8px;letter-spacing:2px;color:#68755d}.art-title h2{font-family:Georgia,SimSun,serif;font-size:26px;font-weight:500;margin:14px 0 8px}.art-title p{font-size:12px;margin:0;color:#65745d;line-height:1.7}.art-ticket{display:flex;align-items:center;gap:14px;margin-top:22px;position:relative}.art-ticket span{display:grid;place-items:center;border:1px solid #5d735454;width:30px;height:30px;border-radius:50%;font-family:serif;font-size:13px}.art-ticket i{height:1px;width:34px;background:#5d735454}.hero-art figcaption{font-size:9px;color:#5d7056;text-align:right;margin-top:18px}.art-orbit{position:absolute;width:500px;height:500px;border:1px solid #5d735422;border-radius:50%;pointer-events:none}.orbit-one{top:40px;left:-170px}.orbit-two{top:-220px;right:-150px}.connections{border-top:1px solid #284b3a30;padding:55px 0 70px}.section-heading{display:flex;justify-content:space-between;gap:28px;align-items:baseline;margin-bottom:35px}.section-heading h2{font-family:Georgia,SimSun,serif;font-weight:500;font-size:25px;line-height:1.5;margin:0}.section-heading .overline{margin:0}.connection-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:40px}.connection-grid article{border-top:1px solid #284b3a30;padding-top:20px}.feature-top{display:flex;justify-content:space-between;align-items:center;font-size:11px;color:#80917b}.feature-icon{font-family:serif;font-size:28px;color:var(--rust)}.connection-grid h3{font-family:Georgia,SimSun,serif;font-size:24px;font-weight:500;margin:16px 0 12px}.connection-grid p{font-size:13px;color:#68796c;line-height:1.9;margin:0;max-width:320px}.sample-section{background:#e9eddf;border-radius:5px;padding:55px 5%;display:grid;grid-template-columns:1fr 1fr;gap:9%;align-items:center}.sample-intro h2,.how-section>h2,.about-section h2{font-family:Georgia,SimSun,serif;font-size:34px;font-weight:500;line-height:1.4;margin:0 0 18px}.sample-intro>p:not(.overline){font-size:13px;line-height:1.9;color:#68796c}.theme-options{display:flex;flex-direction:column;margin:30px 0 22px;gap:8px}.theme-options button{background:transparent;border:1px solid #8b9b823f;padding:14px 18px;color:var(--ink);font:inherit;font-size:13px;display:flex;align-items:center;justify-content:space-between;text-align:left;cursor:pointer;min-height:48px;border-radius:3px;transition:background .2s}.theme-options .selected{background:#234d40;color:#fffaf0;border-color:#234d40}.sample-intro>small{font-size:10px;line-height:1.9;color:#78846f;display:block}.sample-paper{background:#fffdf7;box-shadow:0 12px 35px #234d4010;border:1px solid #d9dfcd;padding:28px;transform:rotate(2deg);min-height:460px}.paper-header{display:flex;justify-content:space-between;gap:10px;font-size:10px;border-bottom:1px solid #d5decc;padding-bottom:18px}.paper-header>span:last-child{font-size:8px;letter-spacing:1px}.sample-label{font-size:9px;color:var(--rust);margin:22px 0 10px;line-height:1.7}.sample-paper h3{font-family:Georgia,SimSun,serif;font-size:25px;font-weight:500;line-height:1.4;margin:0 0 26px}.sample-route{list-style:none;margin:0;padding:0 0 0 19px}.sample-route li{position:relative;border-left:1px solid #cad3bd;padding:0 0 22px 22px}.sample-route li:last-child{border:0;padding-bottom:0}.route-dot{position:absolute;background:#fdfbf3;border:1px solid #6d8b66;border-radius:50%;width:9px;height:9px;top:4px;left:-5px}.sample-route li:first-child .route-dot{background:var(--rust);border-color:var(--rust)}.sample-route small{font-size:10px;color:#77856d;display:block;margin-bottom:7px}.sample-route strong{font-size:13px;font-weight:500;line-height:1.7}.sample-route p{font-size:12px;line-height:1.8;margin:0}.paper-foot{border-top:1px dashed #ccd6be;padding-top:16px;margin-top:26px;display:flex;gap:9px;font-size:10px;color:#7a826e;line-height:1.7}.how-section{padding:85px 0 70px}.how-section>.overline{color:var(--rust)}.how-steps{display:grid;grid-template-columns:repeat(3,1fr);gap:35px;list-style:none;margin:35px 0 0;padding:0}.how-steps li{display:flex;align-items:flex-start;gap:18px;padding-top:22px;border-top:1px solid #284b3a30}.step-number{flex-shrink:0;white-space:nowrap;width:40px;font-family:Georgia,serif;font-size:33px;color:#9ba68a;line-height:1}.how-steps h3{font-size:15px;font-weight:500;margin:0 0 12px;line-height:1.5}.how-steps p{font-size:12px;color:#6e7c70;line-height:1.9;margin:0}.about-section{display:grid;grid-template-columns:1fr 1fr;gap:9%;padding:50px 0 65px;border-top:1px solid #284b3a30}.about-section h2{font-size:27px}.about-section p:not(.overline){font-size:13px;color:#68796c;line-height:1.9;margin:0 0 12px}.prototype-label{display:inline-block;padding:6px 11px;border:1px solid #9aaa8b60;border-radius:2px;font-size:10px;margin-top:10px;color:#6b7b5e}.landing-footer{padding:25px 6% 32px;display:flex;align-items:flex-start;justify-content:space-between;gap:28px;font-size:10px;line-height:1.8;border-top:1px solid #284b3a24;color:#7c8974}.landing-footer>span{letter-spacing:1px}.landing-footer summary{cursor:pointer;text-align:right}.landing-footer details{max-width:470px}.landing-footer a{text-decoration:underline}.landing-footer p{font-size:10px}.landing :is(a,button,summary):focus-visible{outline:2px solid var(--rust);outline-offset:5px}.landing-main:focus{outline:none}
@media(min-width:901px){.landing{zoom:1.25}}
@media(max-width:1000px){.hero{gap:5%;min-height:620px;padding:50px 0 65px}.hero h1{font-size:41px}.hero-art{min-height:470px;padding:22px}.art-caption{margin-top:50px;font-size:8px}.art-title h2{font-size:23px}.connection-grid{gap:24px}.sample-section{gap:6%;padding:42px 4%}.sample-paper{padding:23px}.sample-intro h2,.how-section>h2{font-size:29px}}
@media(max-width:700px){.landing-header{min-height:110px;padding:12px 6%;gap:12px}.landing-brand{flex:1;gap:8px}.landing-logo-frame{flex-basis:58px;height:76px}.landing-logo{width:132px;height:132px;left:-37px;top:-30px}.landing-brand-copy{font-size:12px;line-height:1.45;text-wrap:balance}.landing-brand small{font-size:8px;letter-spacing:.4px;line-height:1.5;margin-top:5px}.landing-main{padding:0 6%}.hero{grid-template-columns:1fr;gap:35px;min-height:0;padding:40px 0 45px}.hero h1{font-size:clamp(34px,8.8vw,48px);line-height:1.4;margin-bottom:22px;letter-spacing:-1px}.overline{font-size:10px;margin-bottom:20px}.hero-problem{font-size:14px}.hero-description{font-size:13px;margin-bottom:24px}.journey-cta{width:100%;padding:16px 22px;min-height:57px;font-size:14px}.cta-note{text-align:center;font-size:10px}.hero-art{min-height:0;max-width:460px;width:100%;justify-self:center;padding:22px 28px;border-radius:180px 180px 5px 5px}.art-caption{margin-top:40px;margin-bottom:18px}.craft-frame{width:82%;margin-bottom:25px}.art-title h2{font-size:25px}.art-title p{font-size:11px}.art-ticket{margin-top:16px}.hero-art figcaption{font-size:8px}.connections{padding:35px 0 40px}.section-heading{display:block;margin-bottom:24px}.section-heading .overline{margin-bottom:12px}.section-heading h2{font-size:23px}.connection-grid{grid-template-columns:1fr;gap:22px}.connection-grid article{display:grid;grid-template-columns:52px 1fr;gap:0 12px;padding-top:20px}.feature-top{grid-row:1 / 3;flex-direction:column;justify-content:flex-start;gap:8px;align-items:flex-start}.feature-icon{font-size:26px}.connection-grid h3{font-size:22px;margin:0 0 8px}.connection-grid p{max-width:100%;font-size:12px}.sample-section{grid-template-columns:1fr;padding:30px 21px;gap:30px}.sample-intro h2{font-size:29px}.sample-intro>.overline{letter-spacing:1px}.theme-options{margin:22px 0 16px;gap:7px}.theme-options button{padding:12px 15px}.sample-paper{padding:22px 20px;min-height:0;transform:rotate(1deg)}.sample-paper h3{font-size:24px}.paper-header{font-size:9px}.paper-header>span:last-child{font-size:7px}.how-section{padding:45px 0}.how-section>h2{font-size:28px}.how-steps{grid-template-columns:1fr;gap:22px;margin-top:26px}.how-steps li{gap:20px;padding-top:20px}.how-steps h3{margin-bottom:7px}.how-steps p{font-size:12px}.about-section{grid-template-columns:1fr;gap:12px;padding:35px 0 40px}.about-section h2{font-size:27px}.about-section .overline{margin-bottom:15px}.about-section p:not(.overline){font-size:12px}.landing-footer{flex-direction:column;gap:14px;padding-bottom:calc(28px + env(safe-area-inset-bottom))}.landing-footer summary{text-align:left}}
@media(prefers-reduced-motion:reduce){.journey-cta,.theme-options button{transition:none}.journey-cta:hover{transform:none}}
</style>
