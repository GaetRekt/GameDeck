"""Tell where a verified runtime died: an X server trace is condensed, never cut down to its tail."""
import re

FRAME=re.compile(r'\(EE\) \d+: (\S+) \(([^)]*)\)')
CAUSE=re.compile(r'\(EE\) (Segmentation fault at address 0x[0-9a-f]+|Caught signal \d+ \([^)]*\)|Received signal \d+)')

def summary(text,tail=300,frames=14):
 text=str(text or '');found=FRAME.findall(text)
 if not found:return text[-tail:]
 steps=[]
 for path,symbol in found[:frames]:
  symbol=symbol.split('+')[0];name=path.rsplit('/',1)[-1]
  label=name if symbol in ('','?') else name+' ('+symbol+')'
  if not steps or steps[-1]!=label:steps.append(label)
 cause=CAUSE.search(text)
 said=[line.strip() for line in text[text.rfind('(EE)'):].splitlines()[1:] if line.strip()]
 return ' · '.join(filter(None,[cause.group(1) if cause else '','pile : '+' ← '.join(steps),said[-1][-160:] if said else '']))
