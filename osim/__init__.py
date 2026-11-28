"""OS Resource-Management Simulator (Python + Bash).

Modules
-------
scheduler  : CPU scheduling (FCFS, SJF, SRTF, Priority, Round Robin)
memory     : page replacement (FIFO, LRU, OPT) and contiguous allocation
deadlock   : Banker's algorithm, resource-request handling, deadlock detection
disk       : disk-head scheduling (FCFS, SSTF, SCAN, C-SCAN, LOOK, C-LOOK)
bashbridge : calls the Bash helper scripts in ./scripts
reporting  : plain-text tables / Gantt rendering
charts     : matplotlib figures
analysis   : runs every module on the common datasets and writes tables/charts
"""

__version__ = "1.0.0"
