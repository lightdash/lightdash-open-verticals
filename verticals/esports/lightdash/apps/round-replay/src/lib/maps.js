// The game's own overhead map images ("radars"), with where each sits in game coordinates. `x` and `y` are the
// game position of the image's top-left corner and `scale` is game units per pixel; every image is 1024 pixels
// square. Images and numbers are from Counter-Strike 2's files, as packaged by the awpy project's data release
// 2000951. They are Valve's property.
import ancient from '@/assets/radars/de_ancient.png';
import anubis from '@/assets/radars/de_anubis.png';
import cache from '@/assets/radars/de_cache.png';
import dust2 from '@/assets/radars/de_dust2.png';
import inferno from '@/assets/radars/de_inferno.png';
import mirage from '@/assets/radars/de_mirage.png';
import nuke from '@/assets/radars/de_nuke.png';
import nukeLower from '@/assets/radars/de_nuke_lower.png';
import overpass from '@/assets/radars/de_overpass.png';

const PIXELS = 1024;

export const RADARS = {
    Ancient: { key: 'de_ancient', src: ancient, x: -2953, y: 2164, scale: 5 },
    Anubis: { key: 'de_anubis', src: anubis, x: -2796, y: 3328, scale: 5.22 },
    Cache: { key: 'de_cache', src: cache, x: -2000, y: 3250, scale: 5.5 },
    'Dust II': { key: 'de_dust2', src: dust2, x: -2476, y: 3239, scale: 4.4 },
    Inferno: { key: 'de_inferno', src: inferno, x: -2087, y: 3870, scale: 4.9 },
    Mirage: { key: 'de_mirage', src: mirage, x: -3230, y: 1713, scale: 5 },
    // Nuke has two floors, one over the other. Below `split` (a height, from the game's own map settings) a
    // player is on the lower floor, which has its own image.
    Nuke: { key: 'de_nuke', src: nuke, x: -3453, y: 2887, scale: 7, floors: { split: -495, lowerSrc: nukeLower, upper: 'Upper floor (A site)', lower: 'Lower floor (B site)' } },
    Overpass: { key: 'de_overpass', src: overpass, x: -4831, y: 1781, scale: 5.2 },
};

/** The square of game space a map's image covers, or null for a map with no image. */
export function radarBox(mapName) {
    const radar = RADARS[mapName];
    if (!radar) return null;
    const size = PIXELS * radar.scale;
    return { key: radar.key, src: radar.src, minX: radar.x, maxY: radar.y, size, floors: radar.floors || null };
}

/** How far sideways the lower floor is drawn from the upper one, so the two sit side by side. */
export const FLOOR_GAP = 1.04;

/** True when a height is on the lower floor of a map that has two. */
export function isLower(floors, z) {
    return Boolean(floors) && z !== null && z !== undefined && z < floors.split;
}
