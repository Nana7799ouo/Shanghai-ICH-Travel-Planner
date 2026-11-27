<script setup>
import { locale, setLocale } from '../i18n'
</script>
<template>
  <nav class="language-switcher" aria-label="Language / 语言">
    <button type="button" :class="{active:locale==='zh'}" :aria-pressed="locale==='zh'" @click="setLocale('zh')">中文</button>
    <span aria-hidden="true">|</span>
    <button type="button" :class="{active:locale==='en'}" :aria-pressed="locale==='en'" @click="setLocale('en')">English</button>
  </nav>
</template>
<style scoped>.language-switcher{display:inline-flex;align-items:center;gap:4px;white-space:nowrap;min-width:0!important;font-size:12px;line-height:1}.language-switcher button{border:0;background:transparent;padding:9px 3px;min-height:36px;font:inherit;color:#819087;cursor:pointer}.language-switcher .active{color:#21684e;font-weight:650}.language-switcher>span{color:#bdc9c0;font-size:11px}.language-switcher button:focus-visible{outline:2px solid #26745f;outline-offset:1px;border-radius:3px}</style>
