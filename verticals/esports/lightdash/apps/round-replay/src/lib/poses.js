// Body poses: every joint of a player's skeleton, a few times a second. Only a few matches have them.
import { query } from '@lightdash/query-sdk';

/** Poses for half of the players in a round (1 to 5, or 6 to 10), to keep each answer under the row limit. */
export const posesQuery = (matchId, roundNumber, firstHalf) =>
    query('fct_player_poses')
        .label(firstHalf ? 'Body poses, players 1 to 5' : 'Body poses, players 6 to 10')
        .dimensions(['player_number', 'seconds_into_round', 'root_x', 'root_y', 'root_z', 'joints_text'])
        .filters([
            { field: 'match_id', operator: 'equals', value: matchId },
            { field: 'round_number', operator: 'equals', value: roundNumber },
            { field: 'player_number', operator: firstHalf ? 'lessThanOrEqual' : 'greaterThan', value: 5 },
        ])
        .limit(5000);

export { boneLinks, buildPoses, poseAt } from './logic.js';
