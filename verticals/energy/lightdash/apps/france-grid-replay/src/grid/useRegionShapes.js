import regionShapes from './regionShapes.json';

// The outlines of the 12 mainland regions, bundled with the app so the map does not depend on
// an external connection (the public demo refuses the external-fetch route).
// Source: gregoiredavid/france-geojson (IGN Admin Express COG 2018, INSEE codes), Licence Ouverte;
// coordinates rounded to 3 decimals.
const SHAPES = { features: regionShapes.features, simplified: false };

export function useRegionShapes() {
    return SHAPES;
}
