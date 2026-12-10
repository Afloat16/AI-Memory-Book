from experiment import *
import ranker
for heading,anchor in [(2,.95),(4,.95),(2,1.1),(4,1.1)]:
 ranker.HEADER=heading;ranker.ANCHOR=anchor
 run(ranker,f'anchor-h{heading}-a{anchor}')
