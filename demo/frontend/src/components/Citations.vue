<script setup>
import {safeUrl} from '../api'
import {t} from '../i18n'
import {sourceExcerpt} from '../guidePresentation'
import {citationSourceLabel} from '../citationPresentation'
defineProps({items:{type:Array,default:()=>[]},compact:{type:Boolean,default:false}})
</script><template><div v-if="items.length" class="sources"><strong class="muted">{{t('资料来源')}}</strong><template v-for="(s,i) in items" :key="s.id||i"><a v-if="safeUrl(s.url||s.source_url)" :href="safeUrl(s.url||s.source_url)" target="_blank" rel="noopener noreferrer">[{{i+1}}] {{s.title||s.url||s.source_url}}</a><p v-else class="muted">[{{i+1}}] {{s.title||s.id||t('本地资料')}}</p><span v-if="citationSourceLabel(s,compact)" class="muted">{{citationSourceLabel(s,compact)}}</span><template v-if="s.text"><details v-if="compact&&Array.from(s.text).length>150" class="excerpt"><summary>{{sourceExcerpt(s.text)}} <span>{{t('展开资料摘录')}}</span></summary><p class="muted">{{s.text}}</p></details><p v-else class="muted">{{s.text}}</p></template></template></div></template>

<style scoped>.excerpt{font-size:12px;color:#7b8b82;margin:10px 0;line-height:1.8}.excerpt summary{cursor:pointer;overflow-wrap:anywhere}.excerpt summary span{color:#26745f}.excerpt p{white-space:pre-wrap;overflow-wrap:anywhere}</style>
