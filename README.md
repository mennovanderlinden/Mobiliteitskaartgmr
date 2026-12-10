# Mobiliteitskaart GMR

Kaart met de bedrijventerreinen, treinstations, OV-fietsbeschikbaarheid en openbare deelauto's in de Groene Metropoolregio Arnhem-Nijmegen.

- `index.html`: de kaart (Leaflet + PDOK-achtergrondkaart).
- `data/terreinen.json`: bedrijventerreinen uit het werkbestand bedrijventerreinen GMR (stand 26 november 2026), met ligging (IBIS 2024) en PVB-gegevens. Handmatig bijwerken als het werkbestand verandert. Bevat ook de fietsafstand (route) naar het dichtstbijzijnde station en de dichtstbijzijnde HOV-halte (8+ busvertrekken per uur), berekend met routing.openstreetmap.de (stand 7 december 2026).
- `data/stations.json`: treinstations in en tot 6 km rond de GMR (Rijden de Treinen, stationslijst).
- `data/ovfiets.json`: OV-fietsmetingen. Wordt bijgewerkt door de GitHub Action `OV-fiets meten`: op dinsdagochtend met een doorlopende run die elk half uur meet tussen 07:00 en 10:00 (telt mee voor het dinsdaggemiddelde) en dagelijks een momentopname.
- `data/bushaltes.json`: bushaltes met vertrekken per uur op dinsdag 07:00-10:00 uit de GTFS-dienstregeling van OVapi. Wordt op de 2e van elke maand bijgewerkt door de Action `Busdienstregeling bijwerken`.
- `data/routes.json`: fietsroutes per terrein naar alle treinstations en P+R-terreinen binnen 7,5 km fietsen (routing.openstreetmap.de, berekend 8 december 2026). Opnieuw berekenen als terreinen, stations of P+R's veranderen.
- `data/han.json`: HAN-locaties (adressen van han.nl) met de fietsroutes tussen de locaties.
- `data/pr.json`: P+R-locaties uit het Nationaal Parkeerregister van de RDW.
- `data/gemeenten.json`: gemeentegrenzen (PDOK).
- Openbare deelauto's (Greenwheels en MyWheels) komen live uit de repository `Deelautogmr`.

Handmatig meten: tab Actions → OV-fiets meten → Run workflow.
