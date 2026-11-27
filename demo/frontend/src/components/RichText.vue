<script setup>
import {computed} from 'vue'
import {createRichTextRenderer} from '../richText'
const props=defineProps({text:{type:String,default:''}})
const render=createRichTextRenderer(window)
const html=computed(()=>render(props.text))
</script>
<template><div class="rich-text" v-html="html"/></template>
<style scoped>.rich-text{line-height:1.9;overflow-wrap:anywhere;min-width:0;max-width:100%;font-size:14px}.rich-text :deep(h1),.rich-text :deep(h2){font-size:21px;line-height:1.5;margin:24px 0 12px}.rich-text :deep(h3),.rich-text :deep(h4){font-size:16px;margin:20px 0 10px}.rich-text :deep(p){margin:10px 0}.rich-text :deep(ul),.rich-text :deep(ol){padding-left:24px}.rich-text :deep(table){display:block;width:max-content;max-width:100%;overflow-x:auto;border-collapse:collapse;margin:16px 0;font-size:13px}.rich-text :deep(th),.rich-text :deep(td){border:1px solid #dfe8df;padding:8px 12px;min-width:100px;max-width:360px}.rich-text :deep(th){background:#edf4ed;text-align:left}.rich-text :deep(pre){max-width:100%;overflow-x:auto;padding:14px;background:#f3f6f0;border-radius:6px}.rich-text :deep(code){font-family:monospace;background:#f3f6f0}.rich-text :deep(blockquote){border-left:3px solid #adc5a9;margin:14px 0;padding:1px 15px;color:#657b69}.rich-text :deep(a){text-decoration:underline;text-underline-offset:3px}</style>
