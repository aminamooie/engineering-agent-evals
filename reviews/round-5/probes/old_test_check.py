import io,os,subprocess,tarfile
from pathlib import Path
root=Path.cwd();work=root/'.venv/review';export=work/'ed41744-newtests';export.mkdir(exist_ok=True)
tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git','archive','ed41744']))).extractall(export,filter='data')
for f in ['test_report.py','test_harness.py']:
    (export/'tests'/f).write_bytes((root/'tests'/f).read_bytes())
env=dict(os.environ,PYTHONPATH=str(export/'src'),TMPDIR=str(work/'tmp'),MPLCONFIGDIR=str(work/'mpl'),PYTHONDONTWRITEBYTECODE='1')
args=['tests/test_report.py','tests/test_harness.py::test_replay_takes_a_folder_of_paid_runs_and_finds_a_changed_output','tests/test_harness.py::test_replay_refuses_a_path_without_transcripts_and_paths_for_another_command']
p=subprocess.run([str(root/'.venv/bin/python'),'-m','pytest','-o','addopts=','-q',*args],cwd=export,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
(work/'old-tests-output.txt').write_text(p.stdout)
print('exit',p.returncode);print(p.stdout.splitlines()[-1])
