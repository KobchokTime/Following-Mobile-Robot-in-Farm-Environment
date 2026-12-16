"""Run the fa63212 test_walk_up tests against an older node file. Usage: old_nodes.py NODE_PATH"""
import sys, unittest, pathlib
sys.path.insert(0, 'C:/Users/Time/.codex/worktrees/t22-edge-track/tests')
import test_target_gate
test_target_gate.NODE = pathlib.Path(sys.argv[1])
import test_walk_up
names = ['test_removed_walk_parameters_are_absent_and_last_fix_guard_is_listed',
         'test_unconfirmed_newest_box_does_not_demote_robot_day_conflict',
         'test_nonfinite_lidar_range_returns_older_ranged_contradiction',
         'test_same_frame_give_way_excludes_only_handled_box',
         'test_last_fix_guard_blocks_nonassisted_drift_once_and_can_be_disabled',
         'test_last_fix_guard_allows_outward_edge_exit',
         'test_last_fix_guard_still_blocks_opposite_side_and_inward_clusters',
         'test_last_fix_guard_boundary_uses_edge_band',
         'test_latest_assist_fix_allows_following_cluster',
         'test_unconfirmed_newest_box_does_not_demote_older_usable_conflict']
for n in names:
    r = unittest.TestResult()
    test_walk_up.WalkUpTest(n).run(r)
    kind = 'PASS'
    if r.failures: kind = 'FAIL(assert)'
    if r.errors: kind = 'ERROR ' + r.errors[0][1].strip().splitlines()[-1][:90]
    print(f'{kind:14s} {n}')
