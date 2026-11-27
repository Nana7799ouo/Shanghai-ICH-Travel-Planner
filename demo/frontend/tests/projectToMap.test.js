import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { JSDOM } from 'jsdom'
import { createFeaturePopup, installProjectLayers, localProjectUrl, mapLayerPaint, projectLayers, setProjectLayerVisibility } from '../src/projectToMap.js'

const projectPath = new URL('../../data/map/shanghai.geolibre.json', import.meta.url)
const project = JSON.parse(await readFile(fileURLToPath(projectPath), 'utf8'))
const layers = projectLayers(project)

assert.deepEqual(layers.map(layer => layer.count), [234, 125, 283])
assert.ok(!project.layers.some(layer => layer.geojson.features.some(feature => feature.properties.id === 'SHV-2A8DB07516' || feature.properties.venue_id === 'SHV-2A8DB07516')))
assert.deepEqual(layers.map(layer => layer.geometryTypes), [['Point'], ['Point'], ['LineString']])
assert.deepEqual(layers.map(layer => layer.visible), [true, true, true])
assert.deepEqual(projectLayers(project,{hideConnections:true}).map(layer=>layer.visible),[true,true,false])
assert.equal(layers[0].style.fillColor, '#3b82f6')
assert.equal(layers[0].style.strokeColor, '#204887')
assert.equal(layers[1].style.fillColor, '#ef4444')
assert.equal(layers[2].style.strokeColor, '#6366f1')

const hotelPaint = mapLayerPaint(layers[0])
assert.equal(hotelPaint.type, 'circle')
assert.equal(hotelPaint.paint['circle-radius'], 5)
assert.equal(hotelPaint.paint['circle-opacity'], 0.9)
const linePaint = mapLayerPaint(layers[2])
assert.equal(linePaint.type, 'line')
assert.equal(linePaint.paint['line-opacity'], 1, 'line fillOpacity=0 must not hide the line')
assert.equal(linePaint.paint['line-color'], '#6366f1')
assert.equal(linePaint.paint['line-width'], 2)

// Exercise the exact installer used on every MapLibre style.load event without WebGL.
const mockMap = {
  sources: new Map(),
  mapLayers: new Map(),
  getLayer(id) { return this.mapLayers.get(id) },
  getSource(id) { return this.sources.get(id) },
  removeLayer(id) { this.mapLayers.delete(id) },
  removeSource(id) { this.sources.delete(id) },
  addSource(id, source) { this.sources.set(id, source) },
  addLayer(layer) { this.mapLayers.set(layer.id, layer) },
  setLayoutProperty(id, key, value) { this.mapLayers.get(id).layout[key] = value },
}
const ordered = installProjectLayers(mockMap, layers)
assert.deepEqual(ordered.map(layer => layer.geometryTypes[0]), ['LineString', 'Point', 'Point'])
assert.deepEqual([...mockMap.mapLayers.keys()], ordered.map(layer => layer.id))
setProjectLayerVisibility(mockMap, layers[0], false)
assert.equal(mockMap.getLayer(layers[0].id).layout.visibility, 'none')
// MapLibre clears custom layers when setStyle replaces the basemap; style.load reinstalls them.
mockMap.mapLayers.clear()
mockMap.sources.clear()
const reinstalled = installProjectLayers(mockMap, layers)
assert.deepEqual([...mockMap.mapLayers.keys()], reinstalled.map(layer => layer.id))
assert.equal(mockMap.getLayer(layers[0].id).layout.visibility, 'none')
assert.equal(mockMap.getLayer(layers[2].id).layout.visibility, 'visible')

assert.equal(localProjectUrl('http://127.0.0.1:5174'), 'http://127.0.0.1:5174/map/shanghai.geolibre.json')
assert.equal(localProjectUrl('https://demo.example'), 'https://demo.example/map/shanghai.geolibre.json')
assert.throws(() => localProjectUrl('file:///tmp/map.html'), /HTTP\(S\)/)

const dom = new JSDOM('<!doctype html><html></html>')
const popup = createFeaturePopup({ name: '<img src=x onerror=alert(1)>', address: '<script>alert(1)</script>' }, dom.window.document)
assert.equal(popup.querySelector('img,script'), null)
assert.equal(popup.querySelector('strong').textContent, '<img src=x onerror=alert(1)>')
assert.equal(popup.children[1].textContent, '<script>alert(1)</script>')

console.log('Local GeoLibre project conversion passed: feature counts, geometry, styling, visibility, same-origin URL, and safe popup text.')
