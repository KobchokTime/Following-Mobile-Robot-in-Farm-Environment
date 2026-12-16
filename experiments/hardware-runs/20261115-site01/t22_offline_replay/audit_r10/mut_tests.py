import sys, unittest, pathlib
sys.path.insert(0, 'C:/Users/Time/.codex/worktrees/t22-edge-track/tests')
import test_target_gate
test_target_gate.NODE = pathlib.Path(sys.argv[1])
suite = unittest.defaultTestLoader.discover('C:/Users/Time/.codex/worktrees/t22-edge-track/tests')
r = unittest.TextTestRunner(verbosity=0, stream=open('nul', 'w')).run(suite)
print('run', r.testsRun, 'fail', len(r.failures), 'err', len(r.errors))
for t, _ in r.failures + r.errors: print('  ', t.id())
