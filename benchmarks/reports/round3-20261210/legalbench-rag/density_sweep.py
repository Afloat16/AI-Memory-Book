from experiment import *
import ranker
for density in [.05,.15,.4]:
 ranker.DENSITY=density
 run(ranker,f'density-{density}')
