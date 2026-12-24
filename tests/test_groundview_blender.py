"""Run with Blender -b --factory-startup -P tests/test_groundview_blender.py."""
import bpy,sys,json,tempfile,os
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import formation_fix_rcsa as kit
from formation_fix_rcsa import groundview as gv
kit.register()
s=bpy.context.scene
s.objects["Cube"].name="Drone 1"
s.frame_start,s.frame_end=1,10
s.frame_set(7,subframe=.5)
with tempfile.TemporaryDirectory() as folder:
    path=Path(folder)/"preview.json"
    path.write_text("original")
    steps=gv.export_steps(s,path)
    assert next(steps)[1]==.1
    steps.close()
    assert path.read_text()=="original" and len(list(Path(folder).iterdir()))==1
    assert s.frame_current_final==7.5
    os.environ["GROUNDVIEW_EXE"]=bpy.app.binary_path
    with patch("subprocess.Popen") as launch, patch.object(bpy.app.timers,"register") as timer:
        task=kit.FORMATION_OT_game.preview_steps(s)
        next(task)
        task.close()
        launch.assert_not_called()
        kit.jobs.run_sync(kit.FORMATION_OT_game.preview_steps(s))
        launch.assert_called_once()
        payload=Path(launch.call_args.args[0][-1])
        assert len(json.loads(payload.read_text())["frames"])==10
        assert s.frame_current_final==7.5
        assert launch.call_args.args[0][2]=="-c"
        launch.return_value.poll.return_value=None
        assert timer.call_args.args[0]()==.2 and payload.exists()
        payload.with_suffix(".started").touch()
        assert timer.call_args.args[0]()==5.0 and payload.exists()
        launch.return_value.poll.return_value=0
        timer.call_args.args[0]()
        assert not payload.exists()
print("PASS export, cancel, cleanup, launch and frame restoration")
