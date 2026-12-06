export const ATTRIBUTION = 'Source: RTE éCO2mix, via ODRÉ. Licence Ouverte v2.0.';

// What the data does and does not cover, said under the replay.
export const COVERAGE_NOTES = [
    'The last three months are RTE\'s real-time estimates, which RTE checks and revises later.',
    'Border flows are commercial exchanges, the power bought and sold across each border, which can differ from the power that physically crossed it.',
    'Regional CO2 figures are estimates.',
];

// Every complete day since January 2023 is listed, newest first. Lightdash returns at most 5,000 rows, which covers the
// data to 2036. If the list ever fills the limit, the oldest days are missing, and the page says so.
export const DAY_LIMIT = 5000;

export const SOURCE_STYLE = {
    nuclear: { label: 'Nuclear', color: '#8f7cf7' },
    hydro: { label: 'Hydro', color: '#3f8cff' },
    wind: { label: 'Wind', color: '#7fd6f5' },
    solar: { label: 'Solar', color: '#ffc24a' },
    bioenergy: { label: 'Bioenergy', color: '#6fd08c' },
    gas: { label: 'Gas', color: '#ff7a59' },
    coal: { label: 'Coal', color: '#9a8f8a' },
    oil: { label: 'Oil', color: '#c96b4a' },
    thermal: { label: 'Gas, coal and oil', color: '#ff7a59' },
};

// Bottom of the stack first.
export const NATIONAL_SOURCES = ['nuclear', 'hydro', 'wind', 'solar', 'bioenergy', 'gas', 'coal', 'oil'];
export const REGIONAL_SOURCES = ['nuclear', 'hydro', 'wind', 'solar', 'bioenergy', 'thermal'];

export const FLOW_OUT = '#6ff2c2'; // power leaving
export const FLOW_IN = '#9fb4ff'; // power arriving
export const CO2_CLEAN = '#6ff2c2';
export const CO2_DIRTY = '#ff7a59';

// INSEE code -> name and a point to draw the region's ring at (longitude, latitude).
export const REGIONS = {
    11: { name: 'Île-de-France', short: 'Île-de-France', at: [2.55, 48.72] },
    24: { name: 'Centre-Val de Loire', short: 'Centre', at: [1.65, 47.45] },
    27: { name: 'Bourgogne-Franche-Comté', short: 'Bourgogne', at: [4.85, 47.2] },
    28: { name: 'Normandie', short: 'Normandie', at: [0.05, 49.1] },
    32: { name: 'Hauts-de-France', short: 'Hauts-de-France', at: [2.8, 50.0] },
    44: { name: 'Grand Est', short: 'Grand Est', at: [5.65, 48.7] },
    52: { name: 'Pays de la Loire', short: 'Pays de la Loire', at: [-0.85, 47.45] },
    53: { name: 'Bretagne', short: 'Bretagne', at: [-2.9, 48.2] },
    75: { name: 'Nouvelle-Aquitaine', short: 'Nouvelle-Aquitaine', at: [0.15, 45.2] },
    76: { name: 'Occitanie', short: 'Occitanie', at: [2.1, 43.75] },
    84: { name: 'Auvergne-Rhône-Alpes', short: 'Auvergne-Rhône-Alpes', at: [4.6, 45.45] },
    93: { name: "Provence-Alpes-Côte d'Azur", short: 'Provence', at: [6.1, 44.0] },
};

// Each border as a short line from just outside France to just inside (longitude, latitude).
export const BORDERS = [
    { name: 'England', outside: [-0.9, 50.85], inside: [-0.1, 49.85], anchor: 'end' },
    { name: 'Germany and Belgium', outside: [6.9, 50.35], inside: [5.9, 49.55], anchor: 'start' },
    { name: 'Switzerland', outside: [8.1, 46.95], inside: [6.7, 46.75], anchor: 'start' },
    { name: 'Italy', outside: [8.3, 44.85], inside: [6.95, 45.0], anchor: 'start' },
    { name: 'Spain', outside: [0.2, 41.75], inside: [0.9, 42.75], anchor: 'end' },
];

// The frame the map is fitted to: mainland France plus room for the border arrows.
export const MAP_FRAME = {
    type: 'MultiPoint',
    coordinates: [[-5.6, 41.5], [9.2, 41.5], [-5.6, 51.5], [9.2, 51.5]],
};

