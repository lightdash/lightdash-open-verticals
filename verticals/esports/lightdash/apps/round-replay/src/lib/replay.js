import { query } from '@lightdash/query-sdk';


export const matchesQuery = query('dim_matches')
    .label('Matches to pick from')
    .dimensions(['map_name', 'match_label', 'match_id', 'rounds_kept', 't_rounds_won', 'ct_rounds_won', 'pose_detail'])
    .limit(500);

const forRound = (explore, label, fields, matchId, roundNumber) =>
    query(explore)
        .label(label)
        .dimensions(fields)
        .filters([
            { field: 'match_id', operator: 'equals', value: matchId },
            { field: 'round_number', operator: 'equals', value: roundNumber },
        ])
        .limit(500);

export const roundsQuery = (matchId) =>
    query('fct_rounds')
        .label('Rounds of the chosen match')
        .dimensions(['round_number', 'winner_side_label', 'end_reason', 'round_seconds', 'bomb_site'])
        .filters([{ field: 'match_id', operator: 'equals', value: matchId }])
        .limit(100);

export const outlineQuery = (mapName) =>
    query('fct_map_cells')
        .label('Map outline from where players stood')
        .dimensions(['x', 'y'])
        .metrics(['total_seconds_spent'])
        .filters([{ field: 'map_name', operator: 'equals', value: mapName }])
        .limit(5000);

export const positionsQuery = (matchId, roundNumber) =>
    query('fct_player_positions')
        .label('Player positions, twice a second')
        .dimensions(['player_number', 'half_second', 'side', 'pos_x', 'pos_y', 'pos_z', 'health', 'money', 'is_alive', 'weapon_name', 'has_bomb', 'yaw'])
        .filters([
            { field: 'match_id', operator: 'equals', value: matchId },
            { field: 'round_number', operator: 'equals', value: roundNumber },
        ])
        .limit(5000);

export const killsQuery = (matchId, roundNumber) =>
    forRound('fct_kills', 'Kills in the round',
        ['seconds_into_round', 'attacker_number', 'attacker_side', 'victim_number', 'victim_side', 'weapon_name', 'headshot',
            'attacker_x', 'attacker_y', 'attacker_z', 'victim_x', 'victim_y', 'victim_z'], matchId, roundNumber);

export const grenadesQuery = (matchId, roundNumber) =>
    forRound('fct_grenades', 'Grenades thrown in the round',
        ['seconds_into_round', 'player_number', 'grenade_type', 'thrower_x', 'thrower_y', 'thrower_z'], matchId, roundNumber);

export const bombQuery = (matchId, roundNumber) =>
    forRound('fct_bomb_events', 'Bomb events in the round', ['seconds_into_round', 'bomb_event', 'site'], matchId, roundNumber);

export {
    SIDE_COLOR, SIDE_NAME, bool, buildTracks, clock, num, plantSpot, sideOf, stateAt,
} from './logic.js';
