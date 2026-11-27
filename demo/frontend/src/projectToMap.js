import {t} from './i18n.js'
import {resourceText} from './resourceI18n.js'
export const MAP_PROJECT_PATH = '/map/shanghai.geolibre.json'

const EMPTY_STYLE = { version: 8, sources: {}, layers: [] }

export function emptyMapStyle() {
  return structuredClone(EMPTY_STYLE)
}

export function projectLayers(project, {hideConnections=false}={}) {
  if (!project || !Array.isArray(project.layers)) throw new Error('地图工程缺少图层')
  return project.layers.map((layer, index) => {
    if (layer.type !== 'geojson' || layer.geojson?.type !== 'FeatureCollection' || !Array.isArray(layer.geojson.features)) {
      throw new Error(`图层“${layer.name || index + 1}”不是有效的 GeoJSON 图层`)
    }
    return {
      id: `local-project-${index}`,
      sourceId: `local-project-source-${index}`,
      name: layer.name || `图层 ${index + 1}`,
      data: layer.geojson,
      count: layer.geojson.features.length,
      visible: layer.visible !== false && !(hideConnections&&layer.geojson.features.some(feature=>feature.geometry?.type?.includes('Line'))),
      opacity: numeric(layer.opacity, 1),
      style: layer.style || {},
      geometryTypes: [...new Set(layer.geojson.features.map(feature => feature.geometry?.type).filter(Boolean))],
    }
  })
}

export function installProjectLayers(map, layers) {
  for (const layer of layers) {
    if (map.getLayer(layer.id)) map.removeLayer(layer.id)
    if (map.getSource(layer.sourceId)) map.removeSource(layer.sourceId)
  }
  const ordered = [...layers].sort((a, b) => {
    const aLine = a.geometryTypes.some(type => type.includes('Line'))
    const bLine = b.geometryTypes.some(type => type.includes('Line'))
    return Number(bLine) - Number(aLine)
  })
  for (const layer of ordered) {
    const paint = mapLayerPaint(layer)
    map.addSource(layer.sourceId, { type: 'geojson', data: layer.data })
    map.addLayer({
      id: layer.id,
      type: paint.type,
      source: layer.sourceId,
      layout: { visibility: layer.visible ? 'visible' : 'none' },
      paint: paint.paint,
    })
  }
  return ordered
}

export function setProjectLayerVisibility(map, layer, visible) {
  layer.visible = Boolean(visible)
  if (map?.getLayer(layer.id)) map.setLayoutProperty(layer.id, 'visibility', layer.visible ? 'visible' : 'none')
}

function numeric(value, fallback) {
  const number = Number(value)
  return Number.isFinite(number) ? number : fallback
}

export function mapLayerPaint(layer) {
  const style = layer.style || {}
  const line = layer.geometryTypes.some(type => type.includes('Line'))
  const point = layer.geometryTypes.some(type => type.includes('Point'))
  if (line) return {
    type: 'line',
    paint: {
      'line-color': style.strokeColor || '#6366f1',
      'line-width': Math.max(0.5, numeric(style.strokeWidth, 2)),
      'line-opacity': layer.opacity,
    },
  }
  if (point) return {
    type: 'circle',
    paint: {
      'circle-color': style.fillColor || '#3b82f6',
      'circle-radius': Math.max(1, numeric(style.circleRadius, 5)),
      'circle-opacity': Math.max(0, Math.min(1, numeric(style.fillOpacity, 1) * layer.opacity)),
      'circle-stroke-color': style.strokeColor || '#ffffff',
      'circle-stroke-width': Math.max(0, numeric(style.strokeWidth, 1)),
      'circle-stroke-opacity': layer.opacity,
    },
  }
  throw new Error(`图层“${layer.name}”包含不支持的几何类型`)
}

export function localProjectUrl(origin) {
  const page = new URL(origin)
  if (!['http:', 'https:'].includes(page.protocol)) throw new Error('地图页面地址必须为 HTTP(S)')
  return new URL(MAP_PROJECT_PATH, page.origin).href
}

export function createFeaturePopup(properties = {}, documentRef = document) {
  const root = documentRef.createElement('div')
  root.className = 'map-feature-popup'
  const title = documentRef.createElement('strong')
  title.textContent = resourceText(String(properties.name || properties.hotel_name || properties.venue_name || t('地图要素')))
  root.append(title)
  const address = properties.address
  if (address) {
    const line = documentRef.createElement('div')
    line.textContent = resourceText(String(address))
    root.append(line)
  }
  return root
}
