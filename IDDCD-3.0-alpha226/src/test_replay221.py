"""Regression check for the separate simulator and verifier input layouts."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import replay221 as replay
from data219 import save_rows
from physical221 import manifest
from statistics221 import aslight


class WholeWorldReplay(TestCase):
    def test_contracts_agree_for_all_tasks(self):
        lock=replay.frozen()
        for stage in replay.STUDY:
            for job,audit in zip(replay.tasks(stage),manifest(stage),strict=True):
                seed,name,stream,ticks,arms=job
                self.assertEqual(audit,(seed,stream,name,ticks,list(arms),lock))

    def test_real_two_arm_replay_and_bad_stream(self):
        # Use an approved development fixture instead of requiring large logs.
        base=(32100055,"wide48",72501,3600,("adaptive220","adaptive221"))
        seed,scene,rand,n,arms=base
        version=replay.frozen()
        audit=(seed,rand,scene,n,list(arms),version)
        trial=replay.simulate(base)
        stored=aslight(dict(deepcopy(trial),build=version),audit)
        with TemporaryDirectory() as folder, patch.object(replay,"tasks",return_value=[base]):
            path=Path(folder)
            save_rows(path/"matrix_seeds221.jsonl.gz",[stored])
            arg=(path,"matrix",seed,scene,None)
            with patch.object(replay,"manifest",return_value=iter([audit])):
                found=replay.check_one(arg)
            self.assertEqual((found["seed"],found["case"],found["policies"],found["actions"]),
                             (seed,scene,len(arms),n*len(arms)))
            with patch.object(replay,"manifest",return_value=iter([(seed,rand+1,*audit[2:])])):
                with self.assertRaisesRegex(AssertionError,"independent manifest"):
                    replay.check_one(arg)
