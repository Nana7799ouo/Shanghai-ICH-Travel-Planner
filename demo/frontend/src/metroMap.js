export const METRO_STATIONS = 'shanghai-metro-stations'
const ROUTES = 'shanghai-metro-lines'
const OUTLINE = 'shanghai-metro-line-outline'
const ROUTE_LABELS = 'shanghai-metro-line-labels'
const STATION_LABELS = 'shanghai-metro-station-labels'
const LAYERS = [OUTLINE, ROUTES, ROUTE_LABELS, METRO_STATIONS, STATION_LABELS]
const LINE_IMAGE = 'metro-ref:'
const STATION_IMAGE = 'metro-stop:'

const zoomSize = (small, medium, large) => ['interpolate', ['linear'], ['zoom'], 8, small, 11, medium, 15, large]
const sharedTrack = ['boolean', ['get', 'shared'], false]
const coloredWidth = zoomSize(['case', sharedTrack, .9, 1.7],
  ['case', sharedTrack, 1.8, 3.5], ['case', sharedTrack, 3.2, 5.8])

export function addMetroLayers(map, {stations, routes}, before) {
  if (!before || !map.getLayer(before) || map.getSource(METRO_STATIONS)) return
  map.addSource(ROUTES, {
    type: 'geojson', data: routes,
    attribution: 'Metro lines: <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">© OpenStreetMap contributors (ODbL)</a>',
  })
  map.addSource(METRO_STATIONS, {
    type: 'geojson', data: stations,
    attribution: '<a href="https://shanghaistorymap.com/data/#shanghai-metro-stations" target="_blank" rel="noopener noreferrer">Station data: Shanghai Story Map / Wikidata (CC0), aligned to OpenStreetMap</a>',
  })
  for (const [id, width, color] of [
    [OUTLINE, zoomSize(2.5, 4.9, 7.5), '#fff'],
    [ROUTES, coloredWidth, ['get', 'color']],
  ]) {
    map.addLayer({
      id, source: ROUTES, type: 'line',
      layout: {'line-join': 'round', 'line-cap': 'round', 'line-sort-key': ['case', sharedTrack, 1, 0]},
      paint: {'line-width': width, 'line-color': color, 'line-opacity': .94},
    }, before)
  }
  map.addLayer({
    id: ROUTE_LABELS, source: ROUTES, type: 'symbol', minzoom: 8,
    layout: {
      'symbol-placement': 'line', 'symbol-spacing': 145,
      'icon-image': ['concat', LINE_IMAGE, ['get', 'ref']],
      'icon-rotation-alignment': 'viewport', 'icon-padding': 5,
    },
  }, before)
  map.addLayer({
    id: METRO_STATIONS, source: METRO_STATIONS, type: 'circle',
    paint: {
      'circle-radius': zoomSize(1.25, 2.6, 4.6),
      'circle-color': '#fff',
      'circle-stroke-width': zoomSize(.65, 1.25, 1.7),
      'circle-stroke-color': ['case', ['boolean', ['get', 'interchange'], false], '#202640', '#4a4862'],
    },
  }, before)
  map.addLayer({
    id: STATION_LABELS, source: METRO_STATIONS, type: 'symbol',
    layout: {
      'icon-image': ['concat', STATION_IMAGE, ['get', 'name']],
      'icon-anchor': 'top', 'icon-offset': [0, 7], 'icon-padding': 3,
      'symbol-sort-key': ['case', ['boolean', ['get', 'interchange'], false], 0, 1],
    },
  })
}

export function updateMetroLayers(map, {visible, selected, english}) {
  if (!map?.getLayer(STATION_LABELS)) return
  for (const layer of LAYERS) map.setLayoutProperty(layer, 'visibility', visible ? 'visible' : 'none')
  const selectedRoute = ['==', ['get', 'ref'], selected]
  const selectedStation = ['in', `|${selected}|`, ['get', 'line_refs']]
  map.setPaintProperty(ROUTES, 'line-opacity', selected ? ['case', selectedRoute, 1, .16] : .94)
  map.setPaintProperty(OUTLINE, 'line-opacity', selected ? ['case', selectedRoute, .95, .14] : .94)
  map.setFilter(ROUTE_LABELS, selected ? selectedRoute : null)
  map.setFilter(METRO_STATIONS, selected ? selectedStation : null)
  map.setFilter(STATION_LABELS, selected ? selectedStation : null)
  map.setLayerZoomRange(STATION_LABELS, selected ? 10.25 : 11.5, 24)
  map.setLayoutProperty(STATION_LABELS, 'icon-image',
    ['concat', STATION_IMAGE, ['get', english ? 'name_en' : 'name']])
}

export function addMetroLabel(map, id, lines) {
  const isLine = id.startsWith(LINE_IMAGE)
  if (!isLine && !id.startsWith(STATION_IMAGE)) return
  const name = id.slice((isLine ? LINE_IMAGE : STATION_IMAGE).length)
  const route = isLine ? lines.find(line => line.ref === name) : null
  if (!name || (isLine && !route)) return

  // Use the device font so station names also work when the basemap glyph service is unreachable.
  const canvas = document.createElement('canvas')
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  const font = '600 11px Inter, "Microsoft YaHei", sans-serif'
  ctx.font = font
  const width = Math.ceil(ctx.measureText(route?.label || name).width + (isLine ? 12 : 6))
  const height = isLine ? 18 : 16
  canvas.width = width * 2
  canvas.height = height * 2
  ctx.scale(2, 2)
  ctx.font = font
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  if (route) {
    ctx.fillStyle = '#fff'
    ctx.fillRect(0, 0, width, height)
    ctx.fillStyle = route.color
    ctx.fillRect(1, 1, width - 2, height - 2)
    ctx.fillStyle = '#fff'
    ctx.fillRect(3, 3, width - 6, height - 6)
  } else {
    ctx.strokeStyle = '#fff'
    ctx.lineWidth = 2.6
    ctx.lineJoin = 'round'
    ctx.strokeText(name, width / 2, height / 2)
  }
  ctx.fillStyle = '#202640'
  ctx.fillText(route?.label || name, width / 2, height / 2)
  map.addImage(id, ctx.getImageData(0, 0, canvas.width, canvas.height), {pixelRatio: 2})
}
