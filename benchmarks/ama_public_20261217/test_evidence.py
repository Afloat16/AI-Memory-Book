"""Offline invariants. Uses invented trajectories only."""
import unittest
from prepare import contexts


def turn(i, action, obs):
    return dict(turn_idx=i,action=action,observation=obs)


class EvidenceTests(unittest.TestCase):
    def test_repeat(self):
        rows = [turn(0,'open','red'),turn(1,'wait','red'),turn(2,'close','blue')]
        windows = list(contexts(rows, ['color']*12))
        self.assertEqual(len(windows), 2)
        for window in windows:
            self.assertEqual(window.count('red'),1)
            self.assertIn('identical to observation 0',window)
            self.assertIn('Step 2 action: close',window)

    def test_explicit_step_and_query(self):
        rows = [turn(i,'execute','background '*400) for i in range(100)]
        rows[43]['observation'] = 'x '*300+'uncommonword '+ 'z '*400
        rows[52]['observation'] = 'x '*300+'explicit '+ 'z '*400
        window, = contexts(rows, ['step 52','uncommonword'])
        self.assertIn('uncommonword',window)
        self.assertIn('explicit',window)
        self.assertLess(len(window.encode()), 100000)
        self.assertEqual(window.count(' action: '),100)

    def test_step_order(self):
        with self.assertRaises(ValueError):
            list(contexts([turn(2,'wrong','index')],['check']))

if __name__ == '__main__':
    unittest.main()
