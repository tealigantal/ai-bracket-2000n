"""Local queue. Only locked, completed answers. Neither sends nor modifies API calls."""
import time,subprocess,sys
from pathlib import Path
from bench import OFFICIAL
from submissions import locked,verify_protocol
verify_protocol()
todo=[(n,case) for case in ('coarse','proof1','rise','proof2') for n in OFFICIAL]
while todo:
 for n,case in todo:
  try:locked(n)
  except (OSError,ValueError,KeyError):continue
  print(time.strftime('%T'),n,case,flush=True)
  status=subprocess.call([sys.executable,'-B','-m','fracture.force_ramp','--profiles',case,'--names',n,'--duty','1'])
  if status: print('failed',n,case,flush=True)
  todo.remove((n,case))
  break
 else:time.sleep(6)
