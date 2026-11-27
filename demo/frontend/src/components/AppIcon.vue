<script setup>
defineProps({ name: String })
const paths = {
  experiences: 'M3 7h18v3a2 2 0 0 0 0 4v3H3v-3a2 2 0 0 0 0-4V7Zm12 0v2m0 2v2m0 2v2',
  quick: 'M12 7v5l3 2m6-2a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z',
  venues: 'M3 21h18M5 21V9l7-5 7 5v12M9 21v-7h6v7M9 10h.01M15 10h.01',
  hotels: 'M3 18V6m0 8h18v4M3 10h6v4m0-6h10a2 2 0 0 1 2 2v4M3 18v3m18-3v3',
  guide: 'M4 4h6a3 3 0 0 1 3 3v14a4 4 0 0 0-4-2H4V4Zm9 3a3 3 0 0 1 3-3h5v15h-4a4 4 0 0 0-4 2',
  planner: 'm4 20 4-1L20 7a2.8 2.8 0 0 0-4-4L4 15l-1 6 1-1ZM14 5l5 5',
  plans: 'M7 3h10a2 2 0 0 1 2 2v16H5V5a2 2 0 0 1 2-2Zm2 5h6M9 12h6M9 16h4',
  menu: 'M4 6h16M4 12h16M4 18h16',
  map: 'm3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3V6Zm6-3v15m6-12v15',
  pin: 'M20 9c0 6-8 12-8 12S4 15 4 9a8 8 0 0 1 16 0Zm-5 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',
  list: 'M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01',
}
</script>
<template><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="paths[name] || paths.menu"/></svg></template>
