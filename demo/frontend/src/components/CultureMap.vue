<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Map as MapLibreMap, NavigationControl, Popup, setWorkerUrl } from 'maplibre-gl'
import maplibreWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import 'maplibre-gl/dist/maplibre-gl.css'
import { sameOriginMapConfig } from '../mapConfig'
import { locale, t } from '../i18n'
import { ensureResourceTexts } from '../resourceI18n.js'
import { createFeaturePopup, emptyMapStyle, installProjectLayers, localProjectUrl, projectLayers, setProjectLayerVisibility } from '../projectToMap'
import { hotelClass, hotelMapPoint } from '../hotelSearch.js'
import { addMetroLabel, addMetroLayers, METRO_STATIONS, updateMetroLayers } from '../metroMap.js'

setWorkerUrl(maplibreWorkerUrl)

const props = defineProps({hotels:{type:Array,required:true},venues:{type:Array,required:true},anchor:Object,focus:Object})
const emit = defineEmits(['hotel','nearby'])
const config = ref(null)
const layers = ref([])
const mapHost = ref(null)
const mapError = ref('')
const basemapError = ref('')
const loading = ref(true)
const localMapReady = ref(false)
const metroVisible = ref(true)
const metroStatus = ref('loading')
const metroAsOf = ref('')
const metroLines = ref([])
const metroSelection = ref('')
let map
let resizeObserver
let projectController
let basemapController
let readinessTimer
let alive = true
let loadSequence = 0
let project
let projectedLayers = []
let activePopup
let activePopupProperties
let activePopupKind
let popupSequence = 0
let projectConnections = []
let metroData

function popupContent(properties) {
  if (activePopupKind === 'metro') {
    const english = locale.value === 'en'
    const content = createFeaturePopup({name:english ? properties.name_en || properties.name : properties.name})
    const lines = document.createElement('div')
    lines.className = 'metro-station-lines'
    lines.textContent = english ? properties.lines_en : properties.lines
    content.append(lines)
    return content
  }
  const content = createFeaturePopup(properties)
  if (activePopupKind === 'hotel') {
    const label = hotelClass(properties)
    if (label) {
      const classification = document.createElement('div')
      classification.textContent = t(label)
      content.append(classification)
    }
  }
  if (activePopupKind === 'venue') {
    const button = document.createElement('button')
    button.type = 'button'
    button.className = 'nearby-hotels'
    button.textContent = t('查看附近酒店')
    button.addEventListener('click', () => emit('nearby', properties.id))
    content.append(button)
  }
  return content
}

async function refreshActivePopup() {
  const popup = activePopup
  const properties = activePopupProperties
  const sequence = ++popupSequence
  if (!popup || !properties) return
  const name = String(properties.name || properties.hotel_name || properties.venue_name || '')
  const address = String(properties.address || '')
  if (locale.value === 'en' && activePopupKind !== 'metro') await ensureResourceTexts([name, address].filter(Boolean))
  if (!alive || popup !== activePopup || sequence !== popupSequence) return
  popup.setDOMContent(popupContent(properties))
}

watch(locale, () => { refreshActivePopup() })

function openMapPopup(activeMap, feature, kind) {
  activePopup?.remove()
  activePopupKind = kind
  activePopupProperties = feature.properties || {}
  const popup = new Popup({closeButton:true,maxWidth:'280px'})
    .setLngLat(feature.geometry.coordinates)
    .setDOMContent(popupContent(activePopupProperties))
    .addTo(activeMap)
  activePopup = popup
  popup.once('close', () => {
    if (activePopup !== popup) return
    activePopup = undefined
    activePopupProperties = undefined
    activePopupKind = undefined
    popupSequence++
  })
  if (kind !== 'metro') refreshActivePopup()
}

function topPointLayer(activeMap, point) {
  const layers = [METRO_STATIONS,...projectedLayers.slice(0,2).map(layer => layer.id)].filter(id => activeMap.getLayer(id))
  return layers.length ? activeMap.queryRenderedFeatures(point,{layers})[0]?.layer.id : undefined
}

function refreshMetroLayers() {
  updateMetroLayers(map,{visible:metroVisible.value,selected:metroSelection.value,english:locale.value==='en'})
}

function installMetro(activeMap) {
  if (!metroData) return
  addMetroLayers(activeMap,metroData,projectedLayers[0]?.id)
  refreshMetroLayers()
}

async function loadMetro(activeMap, sequence) {
  try {
    const [stationModule,lineModule] = await Promise.all([
      import('../assets/shanghai-metro-stations.geojson?raw'),
      import('../assets/shanghai-metro-lines.geojson?raw'),
    ])
    if (map !== activeMap || sequence !== loadSequence) return
    const stations = JSON.parse(stationModule.default)
    const routes = JSON.parse(lineModule.default)
    if ([stations,routes].some(data => data.type !== 'FeatureCollection' || !data.features?.length))
      throw new Error('Missing metro features')
    const lines = new Map(routes.features.map(({properties}) => [properties.ref,properties]))
    metroLines.value = [...lines.values()]
    metroData = {stations:{...stations, features:stations.features.filter(({properties}) =>
      properties.line_refs.split('|').some(ref => lines.has(ref)))}, routes}
    metroAsOf.value = stations.as_of
    installMetro(activeMap)
    metroStatus.value = 'ready'
  } catch {
    if (map === activeMap && sequence === loadSequence) metroStatus.value = 'error'
  }
}

function toggleMetro() {
  metroVisible.value = !metroVisible.value
  if (!metroVisible.value && activePopupKind === 'metro') activePopup?.remove()
}

function selectMetroLine(ref) {
  metroSelection.value = metroSelection.value === ref ? '' : ref
  if (activePopupKind === 'metro') activePopup?.remove()
}

watch([metroVisible,metroSelection,locale],refreshMetroLayers)

function pointFeatures(rows) {
  return rows.flatMap(row => {
    const coordinates = hotelMapPoint(row)
    return coordinates ? [{type:'Feature',geometry:{type:'Point',coordinates},
      properties:{id:row.id,name:row.name,address:row.address,precision:row.precision||''}}] : []
  })
}

function syncSearchLayers() {
  if (!projectedLayers.length) return
  const hotelPoints = pointFeatures(props.hotels)
  const venuePoints = pointFeatures(props.venues)
  const hotelIds = new Set(hotelPoints.map(point => point.properties.id))
  const venueIds = new Set(venuePoints.map(point => point.properties.id))
  const connections = projectConnections.filter(({properties}) => hotelIds.has(properties.hotel_id)&&venueIds.has(properties.venue_id))
  const featuresByLayer = [hotelPoints,venuePoints,connections]
  projectedLayers.forEach((layer,index) => {
    const features = featuresByLayer[index]
    layer.data = {type:'FeatureCollection',features}
    layer.count = features.length
    map?.getSource(layer.sourceId)?.setData(layer.data)
  })
}

function fitSearch() {
  if (!map) return
  const focus = hotelMapPoint(props.focus)
  if (focus) {
    map.easeTo({center:focus,zoom:Math.max(15,map.getZoom()),duration:350})
    return
  }
  const anchor = hotelMapPoint(props.anchor)
  const points = (anchor?props.hotels.slice(0,6):props.hotels).map(hotelMapPoint).filter(Boolean)
  if (anchor) points.push(anchor)
  if (!points.length) { resetView(); return }
  const lon = points.map(point => point[0]), lat = points.map(point => point[1])
  map.fitBounds([[Math.min(...lon),Math.min(...lat)],[Math.max(...lon),Math.max(...lat)]],
    {padding:42,maxZoom:15,duration:350})
}

watch([() => props.hotels,() => props.venues],() => {
  activePopup?.remove()
  syncSearchLayers()
})
watch([() => props.hotels,() => props.anchor,() => props.focus],fitSearch)

function addProjectLayers(activeMap, sequence) {
  if (!alive || map !== activeMap || sequence !== loadSequence) return
  try {
    // style.load means the style definition is ready; base tiles need not be loaded.
    const renderOrder = installProjectLayers(activeMap, projectedLayers)
    localMapReady.value = false
    loading.value = true
    mapError.value = ''
    if (readinessTimer) window.clearTimeout(readinessTimer)
    readinessTimer = window.setTimeout(() => {
      if (alive && map === activeMap && sequence === loadSequence && !localMapReady.value) {
        mapError.value = t('本地地图图层在 15 秒内未能完成加载，请重新加载。')
        loading.value = false
        readinessTimer = undefined
      }
    }, 15000)
    for (const layer of renderOrder) {
      if (layer.mapHandlers) {
        activeMap.off('click', layer.id, layer.mapHandlers.click)
        activeMap.off('mouseenter', layer.id, layer.mapHandlers.enter)
        activeMap.off('mouseleave', layer.id, layer.mapHandlers.leave)
      }
      const handlers = {
        click: event => {
          const feature = event.features?.[0]
          if (!feature || !alive || map !== activeMap || sequence !== loadSequence) return
          if (topPointLayer(activeMap,event.point) !== layer.id) return
          const kind = layer.id === projectedLayers[1].id ? 'venue' : 'hotel'
          openMapPopup(activeMap,feature,kind)
          if (kind === 'hotel') emit('hotel',feature.properties.id)
        },
        enter: () => { if (map === activeMap && alive) activeMap.getCanvas().style.cursor = 'pointer' },
        leave: () => { if (map === activeMap && alive) activeMap.getCanvas().style.cursor = '' },
      }
      layer.mapHandlers = handlers
      if (mapLayerType(layer) === 'circle') {
        activeMap.on('click', layer.id, handlers.click)
        activeMap.on('mouseenter', layer.id, handlers.enter)
        activeMap.on('mouseleave', layer.id, handlers.leave)
      }
    }
    fitSearch()
    checkLocalSources(activeMap, sequence)
  } catch (error) {
    if (alive && map === activeMap && sequence === loadSequence) {
      mapError.value = error.message || t('地图图层渲染失败，请重新加载。')
      loading.value = false
    }
  }
  try {
    installMetro(activeMap)
  } catch {
    if (map === activeMap && sequence === loadSequence) metroStatus.value = 'error'
  }
}

function checkLocalSources(activeMap, sequence) {
  if (!alive || map !== activeMap || sequence !== loadSequence || !projectedLayers.length) return
  try {
    if (projectedLayers.every(layer => activeMap.isSourceLoaded(layer.sourceId))) {
      localMapReady.value = true
      loading.value = false
      mapError.value = ''
      if (readinessTimer) window.clearTimeout(readinessTimer)
      readinessTimer = undefined
    }
  } catch (error) {
    mapError.value = error.message || t('本地地图图层加载失败，请重新加载。')
    loading.value = false
  }
}

function mapLayerType(layer) {
  return layer.geometryTypes.some(type => type.includes('Point')) ? 'circle' : 'line'
}

function toggleLayer(layer) {
  setProjectLayerVisibility(map, layer, !layer.visible)
}

function resetView() {
  if (!map || !project?.mapView) return
  const view = project.mapView
  if (Array.isArray(view.bbox) && view.bbox.length === 4) {
    map.fitBounds([[view.bbox[0], view.bbox[1]], [view.bbox[2], view.bbox[3]]], { padding: 36, duration: 450 })
  } else {
    map.flyTo({ center: view.center, zoom: view.zoom, bearing: view.bearing || 0, pitch: view.pitch || 0 })
  }
}

function disposeMap() {
  popupSequence++
  activePopup?.remove()
  activePopup = undefined
  activePopupProperties = undefined
  activePopupKind = undefined
  if (readinessTimer) window.clearTimeout(readinessTimer)
  readinessTimer = undefined
  resizeObserver?.disconnect()
  resizeObserver = undefined
  basemapController?.abort()
  basemapController = undefined
  map?.remove()
  map = undefined
}

async function loadMap() {
  const sequence = ++loadSequence
  projectController?.abort()
  basemapController?.abort()
  disposeMap()
  loading.value = true
  mapError.value = ''
  basemapError.value = ''
  localMapReady.value = false
  metroStatus.value = 'loading'
  metroData = undefined
  layers.value = []
  config.value = sameOriginMapConfig({}, window.location.origin)
  const controller = new AbortController()
  projectController = controller
  try {
    // Project JSON is always fetched from this page's own origin and fixed path.
    const response = await fetch(localProjectUrl(window.location.origin), { signal: controller.signal, cache: 'no-cache' })
    if (!response.ok) throw new Error(t('地图数据加载失败（HTTP {status}）',{status:response.status}))
    const data = await response.json()
    if (!alive || sequence !== loadSequence) return
    project = data
    layers.value = projectLayers(data,{hideConnections:true})
    projectedLayers = layers.value
    projectConnections = projectedLayers[2].data.features
    syncSearchLayers()
    const view = data.mapView || {}
    const center = Array.isArray(view.center) ? view.center : [121.4, 31.25]
    map = new MapLibreMap({
      container: mapHost.value,
      style: emptyMapStyle(),
      center,
      zoom: Number.isFinite(view.zoom) ? view.zoom : 8,
      bearing: Number.isFinite(view.bearing) ? view.bearing : 0,
      pitch: Number.isFinite(view.pitch) ? view.pitch : 0,
      attributionControl: true,
    })
    map.addControl(new NavigationControl({ showCompass: true }), 'top-right')
    const activeMap = map
    map.on('style.load', () => addProjectLayers(activeMap, sequence))
    map.on('sourcedata', () => checkLocalSources(activeMap, sequence))
    map.on('styleimagemissing', event => addMetroLabel(activeMap,event.id,metroLines.value))
    map.on('click', METRO_STATIONS, event => {
      if (event.features?.[0] && topPointLayer(activeMap,event.point) === METRO_STATIONS)
        openMapPopup(activeMap,event.features[0],'metro')
    })
    map.on('mouseenter', METRO_STATIONS, () => {activeMap.getCanvas().style.cursor = 'pointer'})
    map.on('mouseleave', METRO_STATIONS, () => {activeMap.getCanvas().style.cursor = ''})
    void loadMetro(activeMap,sequence)
    let basemapRequested = false
    map.on('error', event => {
      if (!alive || sequence !== loadSequence || !event.error) return
      if ([METRO_STATIONS,'shanghai-metro-lines'].includes(event.sourceId)) {
        metroStatus.value = 'error'
      } else if (projectedLayers.some(layer => layer.sourceId === event.sourceId)) {
        mapError.value = t('本地地图图层加载失败，请重新加载。')
        loading.value = false
      } else if (basemapRequested) {
        basemapError.value = t('公开底图资源加载失败或受网络限制；本地酒店、场馆和连线仍可查看。')
      }
    })
    resizeObserver = new ResizeObserver(() => map?.resize())
    resizeObserver.observe(mapHost.value)
    // Load the public style after the local features are already visible. Any failure leaves the local layers intact.
    if (data.basemapVisible !== false && typeof data.basemapStyleUrl === 'string' && data.basemapStyleUrl.startsWith('https://')) {
      basemapController = new AbortController()
      try {
        const styleResponse = await fetch(data.basemapStyleUrl, { signal: basemapController.signal, cache: 'default' })
        if (!styleResponse.ok) throw new Error(`HTTP ${styleResponse.status}`)
        const style = await styleResponse.json()
        if (!alive || sequence !== loadSequence) return
        basemapRequested = true
        // A full style replacement triggers style.load, where local layers are reinstalled.
        map?.setStyle(style, { diff: false })
      } catch (error) {
        if (error.name !== 'AbortError' && alive && sequence === loadSequence) {
          basemapError.value = t('公开底图加载失败；本地酒店、场馆和连线仍可查看。')
        }
      }
    } else {
      basemapError.value = t('工程没有启用公开底图；本地酒店、场馆和连线仍可查看。')
    }
  } catch (error) {
    if (error.name !== 'AbortError' && alive && sequence === loadSequence) {
      mapError.value = error.message || t('地图加载失败，请重试。')
      loading.value = false
    }
  }
}

function reload() {
  loadMap()
}

onMounted(() => {
  alive = true
  loadMap()
})

onBeforeUnmount(() => {
  alive = false
  loadSequence += 1
  projectController?.abort()
  disposeMap()
})
</script>

<template>
  <section class="panel map-panel">
    <h2>{{ t('上海文化地图') }}</h2>
    <p class="muted">{{ t('点击酒店查看卡片，或选场馆查找附近酒店。') }}</p>
    <div v-if="layers.length" class="map-toolbar"  :aria-label="t('地图控制')">
      <button v-for="layer in layers" :key="layer.id" type="button" class="layer-toggle" :aria-pressed="layer.visible" @click="toggleLayer(layer)">
        <span class="layer-dot" :class="{ line: layer.geometryTypes.some(type => type.includes('Line')) }" :style="{ '--layer-color': layer.style.fillColor || layer.style.strokeColor || '#6366f1' }" />
        {{ t(layer.name.replace(/\s*[（(]\d+[）)]\s*$/u, '')) }} <span class="layer-count">{{ layer.count }}</span>
      </button>
      <button type="button" class="layer-toggle" :aria-pressed="metroVisible" :disabled="metroStatus!=='ready'" @click="toggleMetro">
        <span class="layer-dot metro-dot" aria-hidden="true" /> {{ t('上海地铁线网') }}
      </button>
      <button type="button" class="reset-view" @click="resetView">{{ t('重置视图') }}</button>
    </div>
    <p v-if="metroStatus==='error'" class="muted metro-status" role="status">{{ t('地铁线网暂时无法加载。') }}</p>
    <div v-if="metroStatus==='ready'&&metroVisible" class="metro-legend" role="group" :aria-label="t('选择地铁线路')">
      <button type="button" :aria-pressed="!metroSelection" @click="selectMetroLine('')">{{ t('全部线路') }}</button>
      <button v-for="line in metroLines" :key="line.ref" type="button" :aria-pressed="metroSelection===line.ref"
        :aria-label="locale==='en' ? line.name_en : line.name" :style="{'--metro-color':line.color}" @click="selectMetroLine(line.ref)">
        <span class="metro-swatch" aria-hidden="true" />
        {{ locale==='en'&&line.ref!==line.label ? line.name_en : line.label }}
      </button>
    </div>
    <el-alert v-if="mapError" :title="t(mapError)" type="error" :closable="false" show-icon />
    <el-alert v-if="basemapError" :title="t(basemapError)" type="warning" :closable="false" show-icon />
    <div class="map-frame">
      <div ref="mapHost" class="map-host"  :aria-label="t('上海酒店与非遗场馆地图')" />
      <div v-if="loading" class="map-state">{{ localMapReady ? t('正在载入公开底图…') : t('正在加载本地地图数据…') }}</div>
      <div v-if="mapError" class="map-state map-state-error">
        <span>{{ t(mapError) }}</span><button type="button" @click="reload">{{ t('重新加载') }}</button>
      </div>
    </div>
    <slot/>
    <a v-if="config" :href="config.embed_url" target="_blank" rel="noopener noreferrer" class="map-link">{{ t('在 GeoLibre 中独立打开地图') }} ↗</a>
    <p v-if="metroStatus==='ready'&&metroVisible" class="muted metro-status">{{ t('选择线路可单独查看各站。放大显示站名，点击站点查看换乘。站点数据截至 {date}',{date:metroAsOf}) }}</p>
    <p v-if="layers.length" class="muted map-counts">{{ layers.filter(layer => layer.geometryTypes.some(type => type.includes('Point')))[0]?.count || 0 }} {{ t('家酒店') }} · {{ layers.filter(layer => layer.geometryTypes.some(type => type.includes('Point')))[1]?.count || 0 }} {{ t('个场馆') }} · {{ layers.find(layer => layer.geometryTypes.some(type => type.includes('Line')))?.count || 0 }} {{ t('条连线') }}</p>
  </section>
</template>

<style scoped>
.map-panel{position:sticky;top:20px;align-self:start;min-width:0;padding:22px}.map-panel h2{margin:0}.map-frame{height:660px;position:relative;overflow:hidden;border-radius:7px;background:#edf1e7}.map-host{position:absolute;inset:0}.map-toolbar{display:flex;flex-wrap:wrap;gap:7px;margin:14px 0}.layer-toggle,.reset-view,.map-state button{font:inherit;font-size:12px;border:1px solid #d6dce4;border-radius:6px;background:white;color:#344054;padding:6px 8px;cursor:pointer}.layer-toggle[aria-pressed="false"]{opacity:.55}.layer-dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--layer-color);margin-right:3px}.layer-dot.line{height:3px;border-radius:0;vertical-align:middle}.layer-count{font-variant-numeric:tabular-nums;color:#667085}.reset-view{margin-left:auto}.map-state{position:absolute;z-index:2;inset:0;display:flex;align-items:center;justify-content:center;gap:12px;background:#edf1e7dd;color:#344054}.map-state-error{background:#fff8f0dd}.map-link{display:block;font-size:12px;margin-top:15px}.map-counts{margin-bottom:0}:deep(.map-feature-popup){font-size:13px;line-height:1.5}:deep(.map-feature-popup strong){display:block;margin-bottom:4px}@media(max-width:900px){.map-panel{position:static}.map-frame{height:480px}}
@media(max-width:900px){.map-panel{padding:18px}.map-frame{height:55svh;min-height:340px;max-height:600px}.map-toolbar{gap:6px}.layer-toggle,.reset-view{min-height:42px;line-height:1.5;padding:8px 10px;text-align:left}.map-link{min-height:44px;display:flex;align-items:center}.map-state{padding:20px;text-align:center;flex-wrap:wrap}.map-panel :deep(.maplibregl-ctrl-group button){width:40px;height:40px}.map-panel :deep(.maplibregl-popup-close-button){width:36px;height:36px;font-size:22px}} </style>
<style scoped>
:deep(.nearby-hotels){display:block;margin-top:8px;padding:0;border:0;background:none;color:var(--el-color-primary);font:inherit;font-weight:500;cursor:pointer}
:deep(.nearby-hotels:hover){color:var(--el-color-primary-light-3)}
.metro-dot{border:2px solid #4a4862;background:#fff}
.metro-status,:deep(.metro-station-lines){font-size:12px}
.metro-legend{display:flex;flex-wrap:wrap;gap:5px;margin:0 0 10px}
.metro-legend button{display:inline-flex;align-items:center;gap:5px;border:1px solid #d6dce4;border-radius:6px;background:#fff;font:inherit;font-size:12px;color:#243c36;min-height:28px;padding:3px 7px;cursor:pointer}
.metro-legend button[aria-pressed=true]{border-color:var(--el-color-primary);background:#edf5f1;font-weight:600}
.metro-swatch{width:11px;height:3px;background:var(--metro-color);border-radius:2px}
@media(max-width:900px){.metro-legend{flex-wrap:nowrap;overflow-x:auto;padding:2px 2px 7px}.metro-legend button{flex:none;min-height:42px}}
</style>
