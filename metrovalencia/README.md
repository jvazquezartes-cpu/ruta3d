# Metrovalencia · trenes en el mapa (estimado por horario)

Mapa Leaflet con la posición **estimada** de los trenes de Metrovalencia, calculada a partir del GTFS estático de FGV.
**No es GPS real**: no refleja retrasos ni incidencias. Un tren aparece donde el horario teórico dice que debería estar.

## Usar
```
cd metrovalencia && python3 -m http.server 8000   # abrir http://localhost:8000
```
(no se puede abrir con `file://` porque carga `data.json` por `fetch`).

## Datos
- Fuente: GTFS Metro Valencia (FGV), Mobility Database `mdb-2830`: https://files.mobilitydatabase.org/mdb-2830/latest.zip
- Calendario incluido en `data.json`: 26/11/2026 – 27/06/2027.
- Regenerar: descomprimir el ZIP en una carpeta y ejecutar
  `python3 -I tools/build_data.py <carpeta_gtfs> data.json`

## Método
Para cada viaje activo se interpola la distancia recorrida entre paradas (con tiempos de parada) y se proyecta sobre el trazado (`shapes.txt`). Los viajes tras medianoche se resuelven con el servicio del día anterior.

## Feed real
Si se dispone de un feed GTFS-Realtime (VehiclePositions), sustituir `trainsAt()` en `index.html` por posiciones reales.
